#!/usr/bin/env python3
"""Seed the demo homes into a deployed THERMOPULSE API, then run each home once.

For every data-mock/home_<id>.json it:
  1. POST /homes                 (the home config)
  2. POST /readings              (readings_<id>.csv, source = simulated, in chunks)
  3. POST /homes/<id>/run        (so GET /homes/<id>/latest works; alerts are NOT emailed unless --send-alert)

Safe to re-run: homes and readings are overwritten by key.

PowerShell:
  $env:TP_TOKEN = "your-secret"
  python scripts\\seed_demos.py --api https://xxxx.execute-api.ap-south-1.amazonaws.com
"""
import argparse
import csv
import glob
import json
import os
import sys
import urllib.error
import urllib.request

CHUNK = 1000  # the API accepts at most 2000 readings per request


def call(api, method, path, token=None, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(api.rstrip("/") + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("x-tp-token", token)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, json.loads(resp.read() or b"null")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, {"error": raw}


def read_csv(path):
    """CONTRACT 1a: ts,room_id,temp_c,rh_pct,heater_on  ->  {room_id: [reading, ...]}"""
    rooms = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            r = {"ts": row["ts"].strip(), "temp_c": float(row["temp_c"]),
                 "heater_on": int(float(row.get("heater_on") or 0))}
            if (row.get("rh_pct") or "").strip():
                r["rh_pct"] = float(row["rh_pct"])
            rooms.setdefault(row["room_id"].strip(), []).append(r)
    return rooms


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", default=os.environ.get("TP_API_URL"), help="API base URL (or env TP_API_URL)")
    ap.add_argument("--token", default=os.environ.get("TP_TOKEN"), help="x-tp-token (prefer env TP_TOKEN)")
    ap.add_argument("--data-dir", default=os.path.join(os.path.dirname(__file__), "..", "data-mock"))
    ap.add_argument("--homes", help="comma-separated home_ids to seed (default: all)")
    ap.add_argument("--source", default="simulated", choices=["simulated", "manual", "csv_upload", "esp32"],
                    help="label stored with the readings (default: simulated)")
    ap.add_argument("--no-run", action="store_true", help="seed only, do not call /run")
    ap.add_argument("--send-alert", action="store_true", help="let the runs send alert emails (default: off)")
    args = ap.parse_args()
    if not args.api or not args.token:
        sys.exit("Need --api and a token (env TP_TOKEN or --token).")

    wanted = set(args.homes.split(",")) if args.homes else None
    files = sorted(glob.glob(os.path.join(args.data_dir, "home_*.json")))
    if not files:
        sys.exit(f"No home_*.json found in {os.path.abspath(args.data_dir)}")

    summary, failed = [], False
    for path in files:
        with open(path, encoding="utf-8") as f:
            home = json.load(f)
        hid = home["home_id"]
        if wanted and hid not in wanted:
            continue
        print(f"\n== {hid}")

        status, body = call(args.api, "POST", "/homes", args.token, home)
        print(f"   home      -> {status} {body}")
        if status != 200:
            failed = True
            summary.append((hid, "HOME FAILED", "-"))
            continue

        csv_path = os.path.join(args.data_dir, f"readings_{hid}.csv")
        if os.path.exists(csv_path):
            for room_id, rows in read_csv(csv_path).items():
                stored = 0
                for i in range(0, len(rows), CHUNK):
                    s, b = call(args.api, "POST", "/readings", args.token,
                                {"home_id": hid, "room_id": room_id, "source": args.source,
                                 "readings": rows[i:i + CHUNK]})
                    if s != 200:
                        failed = True
                        print(f"   readings  -> {s} {b}")
                        break
                    stored += b["stored"]
                print(f"   readings  -> {room_id}: {stored} stored")
        else:
            print(f"   readings  -> no {os.path.basename(csv_path)}, skipped")

        if args.no_run:
            summary.append((hid, "seeded", "-"))
            continue
        status, body = call(args.api, "POST", f"/homes/{hid}/run", args.token,
                            {"explain": True, "send_alert": args.send_alert})
        if status != 200:
            failed = True
            print(f"   run       -> {status} {body}")
            summary.append((hid, "RUN FAILED", str(body.get("error", ""))[:60]))
            continue
        states = ",".join(f"{r['room_id']}={r['state']}" for r in body.get("rooms", []))
        print(f"   run       -> {states}")
        summary.append((hid, states, (body.get("alert") or {}).get("level", "?")))

    print("\n--- summary (compare with data-mock/EXPECTED.md) ---")
    for hid, states, alert in summary:
        print(f"{hid:<22} {states}   alert={alert}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
