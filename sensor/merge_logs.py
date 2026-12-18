#!/usr/bin/env python3

"""Merge room sensor CSV logs into one THERMOPULSE CSV."""

import argparse
import csv
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))

OUTPUT_COLUMNS = [
    "ts",
    "room_id",
    "temp_c",
    "rh_pct",
    "heater_on",
]


def load_log(file_path, room_id):
    """Read and validate one room's CSV log."""

    readings = []

    with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        required = {"ts", "temp_c"}

        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(
                f"{file_path}: CSV must contain ts and temp_c columns"
            )

        for row_number, row in enumerate(reader, start=2):
            timestamp = row["ts"].strip()

            try:
                parsed_time = datetime.fromisoformat(timestamp)
            except ValueError:
                raise ValueError(
                    f"{file_path}, row {row_number}: Invalid timestamp"
                )

            if parsed_time.utcoffset() != IST.utcoffset(None):
                raise ValueError(
                    f"{file_path}, row {row_number}: Timestamp must use IST"
                )

            try:
                temperature = float(row["temp_c"])
            except (ValueError, TypeError):
                raise ValueError(
                    f"{file_path}, row {row_number}: Invalid temperature"
                )

            if not (-50 <= temperature <= 70):
                raise ValueError(
                    f"{file_path}, row {row_number}: Temperature out of range"
                )

            humidity = (row.get("rh_pct") or "").strip()

            if humidity:
                try:
                    humidity_value = float(humidity)
                except ValueError:
                    raise ValueError(
                        f"{file_path}, row {row_number}: Invalid humidity"
                    )

                if not 0 <= humidity_value <= 100:
                    raise ValueError(
                        f"{file_path}, row {row_number}: Humidity out of range"
                    )
            else:
                humidity_value = ""

            readings.append({
                "ts": timestamp,
                "parsed_time": parsed_time,
                "room_id": room_id,
                "temp_c": temperature,
                "rh_pct": humidity_value,
                "heater_on": 0,
            })

    if not readings:
        raise ValueError(f"{file_path}: No readings found")

    return readings


def apply_heater_timing(readings, room_id, start, end):
    """Mark readings taken during a recorded heater-on period."""

    start_time = datetime.fromisoformat(start)
    end_time = datetime.fromisoformat(end)

    if (
        start_time.utcoffset() != IST.utcoffset(None)
        or end_time.utcoffset() != IST.utcoffset(None)
    ):
        raise ValueError("Heater timings must use IST (+05:30)")

    if end_time <= start_time:
        raise ValueError("Heater end time must be after start time")

    for reading in readings:
        if reading["room_id"] == room_id:
            if start_time <= reading["parsed_time"] <= end_time:
                reading["heater_on"] = 1


def main():
    parser = argparse.ArgumentParser(
        description="Merge THERMOPULSE room sensor CSV logs."
    )

    parser.add_argument(
        "--room",
        action="append",
        nargs=2,
        metavar=("ROOM_ID", "CSV_FILE"),
        required=True,
        help="Room ID and its CSV file. Can be used multiple times.",
    )

    parser.add_argument(
        "--heater",
        action="append",
        nargs=3,
        metavar=("ROOM_ID", "START_IST", "END_IST"),
        default=[],
        help="Recorded heater-on period for a room.",
    )

    parser.add_argument(
        "--output",
        required=True,
        help="Output merged CSV file.",
    )

    args = parser.parse_args()

    try:
        all_readings = []

        for room_id, csv_file in args.room:
            if not room_id.replace("_", "").isalnum():
                raise ValueError(f"Invalid room ID: {room_id}")

            if room_id != room_id.lower():
                raise ValueError("Room IDs must use lowercase letters")

            file_path = Path(csv_file)

            if not file_path.is_file():
                raise ValueError(f"File not found: {file_path}")

            room_readings = load_log(file_path, room_id)
            all_readings.extend(room_readings)

            print(f"Loaded {len(room_readings)} readings for {room_id}")

        for room_id, start, end in args.heater:
            apply_heater_timing(
                all_readings,
                room_id,
                start,
                end,
            )

        all_readings.sort(key=lambda item: item["parsed_time"])

        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=OUTPUT_COLUMNS,
            )

            writer.writeheader()

            for reading in all_readings:
                writer.writerow({
                    column: reading[column]
                    for column in OUTPUT_COLUMNS
                })

        print("\nMerge successful.")
        print(f"Total readings: {len(all_readings)}")
        print(f"Output: {output_path}")

    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
    