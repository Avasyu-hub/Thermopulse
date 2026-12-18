# sensor/ — M4 · Sejal (Data + sensor; Avasyu backs up the ESP32)

Collect the **real overnight log** (tonight!) and upload it in the contract format (`../docs/CONTRACT.md` §1). Hardware, placement and the calibration protocol: `../docs/EXTERNAL.md` §6.

## Option A — ESP32 + DHT22 (preferred)

`esp32_logger/esp32_logger.ino` should:

1. Read the DHT22 on GPIO 4 every 5 minutes (average of 3 reads, skip NaN).
2. Get time from NTP (`configTime(19800, 0, "pool.ntp.org")` → IST).
3. Print one CSV line to Serial: `ts,room_id,temp_c,rh_pct,heater_on` (heater_on = 0; you add heater times later by hand).
4. **Also** (once M2's API exists) POST JSON to `{API}/readings` with header `x-tp-token`. Keep Serial logging as the backup.
5. Set `ROOM_ID` at the top (`"bedroom"` / `"inner_room"`), one board per room.

To save the Serial log on a laptop overnight: Arduino IDE Serial Monitor won't save to file — use `python -m serial.tools.miniterm COM5 115200 > bedroom.csv` (pip install pyserial) or PuTTY logging. Laptop must not sleep (power settings).

## Option B — manual

Digital thermometer, one reading every 15 minutes for ≥ 6 hours per room, typed into the same CSV columns, `source=manual`.

## Upload (`upload_csv.py`)

```bash
python sensor/upload_csv.py --api $API --token $TP_TOKEN --home home_demo_real --file data/real/home_demo_real.csv
```

Reads the CSV, groups by `room_id`, POSTs batches of ≤ 2,000 to `/readings` (`source: "csv_upload"`), prints counts.

## Before committing a log

- Put the file in `data/real/`, fill `data/README.md` (city, dates, sensor model, room descriptions, placement, heater on/off times, anything unusual).
- Add `heater_on=1` rows for the electric-heater period you noted.
- Never commit personal addresses; city level is enough.

---

## Prompt for your AI agent (copy everything below)

```
I am building the sensor part of THERMOPULSE (hackathon, deadline Sunday 20 Dec 2026). I am attaching docs/CONTRACT.md, docs/EXTERNAL.md and sensor/README.md.
1. Write an Arduino sketch for an ESP32 DevKit with a DHT22 module on GPIO 4 (Adafruit DHT library): every 5 minutes, average 3 readings, get IST time from NTP (UTC+5:30), print a CSV line "ts,room_id,temp_c,rh_pct,heater_on" with ts in ISO 8601 +05:30, ROOM_ID constant at the top. Optionally POST JSON to an API URL /readings with header x-tp-token (format in CONTRACT §1b); Wi-Fi SSID/password/API/token as constants in a separate secrets.h that is git-ignored. Keep Serial output even if Wi-Fi fails.
2. Write sensor/upload_csv.py (Python 3.12, requests): args --api --token --home --file; read the CSV, validate columns and timestamps, group by room_id, POST batches of up to 2000 readings to /readings as in CONTRACT §1b with source "csv_upload", print stored counts and any errors.
3. Write a short script to merge two Serial logs (one per room) into one CSV and to set heater_on=1 between two given times.
```
