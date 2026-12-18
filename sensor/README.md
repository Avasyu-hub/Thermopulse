# sensor/ â€” M4 Â· Sejal (Data + sensor; Avasyu backs up the ESP32)

Collect the **real overnight log** and upload it in the contract format (`../docs/CONTRACT.md` Â§1). Hardware, placement and the calibration protocol: `../docs/EXTERNAL.md` Â§6.

This directory contains sensor data collection instructions and Python utilities for merging room logs and uploading readings to the THERMOPULSE backend.

## Option A â€” ESP32 + DHT22 (preferred)

`esp32_logger/esp32_logger.ino` should:

1. Read the DHT22 on GPIO 4 every 5 minutes (average of 3 reads, skip NaN).
2. Get time from NTP (`configTime(19800, 0, "pool.ntp.org")` â†’ IST).
3. Print one CSV line to Serial: `ts,room_id,temp_c,rh_pct,heater_on` (`heater_on = 0`; heater timings can be added later by hand).
4. **Also** (once M2's API exists) POST JSON to `{API}/readings` with header `x-tp-token`. Keep Serial logging as the backup.
5. Set `ROOM_ID` at the top (`"bedroom"` / `"inner_room"`), one board per room.

To save the Serial log on a laptop overnight: Arduino IDE Serial Monitor won't save to file â€” use:

```powershell
python -m serial.tools.miniterm COM5 115200 > bedroom.csv
```

Install pyserial if needed:

```powershell
py -m pip install pyserial
```

Alternatively, use PuTTY logging. Laptop must not sleep (power settings).

## Option B â€” manual

Digital thermometer, one reading every 15 minutes for â‰¥ 6 hours per room, typed into the same CSV columns, `source=manual`.

## CSV Format

The expected CSV columns are:

| Column | Description |
|---|---|
| `ts` | ISO 8601 timestamp with IST offset (+05:30) |
| `room_id` | Room identifier, such as `bedroom` or `inner_room` |
| `temp_c` | Temperature in Celsius |
| `rh_pct` | Relative humidity percentage; optional |
| `heater_on` | `1` when the electric heater is on, otherwise `0` |

Example format:

```csv
ts,room_id,temp_c,rh_pct,heater_on
2026-12-19T21:00:00+05:30,bedroom,21.5,54.6,0
2026-12-19T21:05:00+05:30,bedroom,21.6,54.2,0
```

Sampling should follow the project contract: 5 minutes preferred, with accepted intervals of 1â€“15 minutes.

## Merge Room Logs (`merge_logs.py`)

`sensor/merge_logs.py` combines separate Serial or manual CSV logs from different rooms into one CSV file.

### Features

- Reads multiple room CSV files.
- Validates timestamps and sensor values.
- Assigns and preserves room identifiers.
- Sorts readings chronologically.
- Applies manually recorded electric-heater timings.
- Exports one merged CSV compatible with `upload_csv.py`.

### Example

```powershell
py .\sensor\merge_logs.py `
  --room bedroom .\data\real\bedroom.csv `
  --room inner_room .\data\real\inner_room.csv `
  --heater bedroom "2026-12-19T21:00:00+05:30" "2026-12-19T23:00:00+05:30" `
  --output .\data\real\merged.csv
```

### Arguments

| Argument | Description |
|---|---|
| `--room` | Room ID and corresponding CSV file. Can be repeated. |
| `--heater` | Room ID, heater start time and heater end time. |
| `--output` | Destination of the merged CSV file. |

Heater timings are inclusive of the start and end timestamps.

Heater timings must be based on recorded observations. The script does not automatically infer heater usage.

If no heater interval is provided, readings default to `heater_on=0`.

## Upload (`upload_csv.py`)

`sensor/upload_csv.py` validates and uploads CSV readings to the THERMOPULSE backend.

### Features

- Reads and validates CSV files.
- Checks required columns and ISO 8601 timestamps.
- Checks that timestamps use IST (+05:30).
- Validates temperature and humidity values.
- Groups readings by `room_id`.
- POSTs batches of up to 2,000 readings to `/readings`.
- Uses `source: "csv_upload"`.
- Prints backend storage counts and errors.

### Validate without uploading (Dry Run)

Use `--dry-run` to validate and preview readings without sending anything to the backend.

```powershell
py .\sensor\upload_csv.py `
  --home home_demo_real `
  --file .\data-mock\readings_home_demo_real.csv `
  --dry-run
```

### Upload to backend

```powershell
py .\sensor\upload_csv.py `
  --api $API `
  --token $TP_TOKEN `
  --home home_demo_real `
  --file .\data\real\merged.csv
```

The uploader:

1. Reads and validates the CSV.
2. Groups readings by room ID.
3. Creates batches of up to 2,000 readings.
4. Sends requests to `POST /readings`.
5. Includes the `x-tp-token` authentication header.
6. Reports the number of readings stored by the backend.

The backend API and authorised shared token must be provided by the backend team.

Never commit shared tokens, passwords or other credentials.

## Before committing a log

- Put the file in `data/real/`.
- Fill `data/README.md` (city, dates, sensor model, room descriptions, placement, heater on/off times, anything unusual).
- Add `heater_on=1` rows for the electric-heater period you noted.
- Never commit personal addresses; city level is enough.

## Testing and Limitations

Both Python utilities have been tested using the project's simulated datasets.

### Tests performed

| Test | Result |
|---|---|
| Python syntax validation | Passed |
| Uploader command-line help | Passed |
| Valid CSV validation | Passed |
| Invalid temperature rejection | Passed |
| Two-room CSV merging | Passed |
| Chronological sorting | Passed |
| Heater timing assignment | Passed |
| Dry-run upload validation | Passed |

The simulated two-room dataset contained:

- Bedroom: 133 readings.
- Inner room: 133 readings.
- Total: 266 readings.

**Important limitations:**

- These tests verify software behaviour, not physical sensor accuracy.
- Physical ESP32/DHT22 collection has not been validated unless actual hardware testing is completed.
- Actual backend uploads depend on M2 providing the API and authorised shared token.
- Simulated readings must never be presented as actual sensor measurements.

---

## Prompt for your AI agent (original project requirements)

```text
I am building the sensor part of THERMOPULSE (hackathon, deadline Sunday 20 Dec 2026). I am attaching docs/CONTRACT.md, docs/EXTERNAL.md and sensor/README.md.

1. Write an Arduino sketch for an ESP32 DevKit with a DHT22 module on GPIO 4 (Adafruit DHT library): every 5 minutes, average 3 readings, get IST time from NTP (UTC+5:30), print a CSV line "ts,room_id,temp_c,rh_pct,heater_on" with ts in ISO 8601 +05:30, ROOM_ID constant at the top. Optionally POST JSON to an API URL /readings with header x-tp-token (format in CONTRACT Â§1b); Wi-Fi SSID/password/API/token as constants in a separate secrets.h that is git-ignored. Keep Serial output even if Wi-Fi fails.

2. Write sensor/upload_csv.py (Python 3.12, requests): args --api --token --home --file; read the CSV, validate columns and timestamps, group by room_id, POST batches of up to 2000 readings to /readings as in CONTRACT Â§1b with source "csv_upload", print stored counts and any errors.

3. Write a short script to merge two Serial logs (one per room) into one CSV and to set heater_on=1 between two given times.
```
