"""Upload THERMOPULSE CSV readings to the backend."""

import argparse
import csv
import math
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

IST = timezone(timedelta(hours=5, minutes=30))
MAX_BATCH_SIZE = 2000

REQUIRED_COLUMNS = {"ts", "room_id", "temp_c"}


def parse_reading(row, row_number):
    """Validate and convert one CSV row."""

    missing = REQUIRED_COLUMNS - set(row.keys())

    if missing:
        raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")

    timestamp = row["ts"].strip()

    try:
        parsed_time = datetime.fromisoformat(timestamp)
    except ValueError:
        raise ValueError("Invalid ISO timestamp")

    if parsed_time.utcoffset() != IST.utcoffset(None):
        raise ValueError("Timestamp must use IST (+05:30)")

    room_id = row["room_id"].strip()

    if not re.fullmatch(r"[a-z0-9_]+", room_id):
        raise ValueError("Invalid room_id")

    try:
        temperature = float(row["temp_c"])
    except (ValueError, TypeError):
        raise ValueError("Invalid temperature")

    if not math.isfinite(temperature):
        raise ValueError("Temperature must be finite")

    reading = {
        "ts": timestamp,
        "temp_c": temperature,
        "heater_on": 0,
    }

    humidity = (row.get("rh_pct") or "").strip()

    if humidity:
        try:
            humidity_value = float(humidity)
        except ValueError:
            raise ValueError("Invalid humidity")

        if not math.isfinite(humidity_value) or not 0 <= humidity_value <= 100:
            raise ValueError("Humidity must be between 0 and 100")

        reading["rh_pct"] = humidity_value

    heater = (row.get("heater_on") or "0").strip()

    if heater not in {"0", "1"}:
        raise ValueError("heater_on must be 0 or 1")

    reading["heater_on"] = int(heater)

    return room_id, reading


def load_csv(file_path):
    """Read and validate the CSV before uploading anything."""

    grouped = defaultdict(list)
    errors = []

    with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError("CSV file is empty or has no header")

        missing = REQUIRED_COLUMNS - set(reader.fieldnames)

        if missing:
            raise ValueError(
                f"CSV is missing columns: {', '.join(sorted(missing))}"
            )

        for row_number, row in enumerate(reader, start=2):
            try:
                room_id, reading = parse_reading(row, row_number)
                grouped[room_id].append(reading)
            except ValueError as error:
                errors.append(f"Row {row_number}: {error}")

    if errors:
        raise ValueError("\n".join(errors))

    if not grouped:
        raise ValueError("No readings found in CSV")

    return grouped


def upload(args, grouped):
    """Upload readings in batches of at most 2,000."""

    endpoint = args.api.rstrip("/") + "/readings"

    headers = {
        "x-tp-token": args.token,
        "Content-Type": "application/json",
    }

    total_stored = 0

    for room_id, readings in grouped.items():

        batches = [
            readings[i:i + MAX_BATCH_SIZE]
            for i in range(0, len(readings), MAX_BATCH_SIZE)
        ]

        for batch_number, batch in enumerate(batches, start=1):

            payload = {
                "home_id": args.home,
                "room_id": room_id,
                "source": "csv_upload",
                "readings": batch,
            }

            print(
                f"Uploading {room_id}: "
                f"batch {batch_number}/{len(batches)} "
                f"({len(batch)} readings)"
            )

            try:
                response = requests.post(
                    endpoint,
                    json=payload,
                    headers=headers,
                    timeout=30,
                )

                response.raise_for_status()

                result = response.json()
                stored = result.get("stored")

                if not isinstance(stored, int) or stored < 0:
                    raise ValueError("Backend returned an invalid stored count")

                total_stored += stored

                print(f"  Backend stored: {stored}")

            except (requests.RequestException, ValueError) as error:
                print(f"  ERROR: {error}", file=sys.stderr)
                return False

    print(f"\nTotal readings stored: {total_stored}")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Upload THERMOPULSE CSV readings."
    )

    parser.add_argument("--api", help="Backend base URL")
    parser.add_argument("--token", help="Backend shared token")
    parser.add_argument("--home", required=True, help="Home ID")
    parser.add_argument("--file", required=True, help="CSV file path")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and preview without uploading",
    )

    args = parser.parse_args()

    if not args.dry_run and (not args.api or not args.token):
        parser.error("--api and --token are required unless --dry-run is used")

    file_path = Path(args.file)

    if not file_path.is_file():
        print(f"ERROR: File not found: {file_path}", file=sys.stderr)
        return 1

    try:
        grouped = load_csv(file_path)

        total = sum(len(readings) for readings in grouped.values())

        print("\nCSV validation successful.")
        print(f"Total readings: {total}")

        for room_id, readings in grouped.items():
            print(f"  {room_id}: {len(readings)} readings")

        if args.dry_run:
            print("\nDRY RUN: No data was sent to the backend.")
            return 0

        success = upload(args, grouped)
        return 0 if success else 1

    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

