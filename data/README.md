# data/ — real logs (M4)

Cleaned, contract-format CSVs (`docs/CONTRACT.md` §1a) go in `data/real/`. Raw serial dumps go in `data/raw/` (git-ignored).

## Log sheet — fill this in for every log

| Field | Value |
|---|---|
| File | `data/real/home_demo_real.csv` |
| City | Kolkata (city level only, no address) |
| Dates / times (IST) | from ____ to ____ |
| Sensor model | DHT22 / DS18B20 / BME280 / manual thermometer (model: ____) |
| Interval | 5 min |
| Rooms | `bedroom`: ____ (size, windows, floor) · `inner_room`: ____ |
| Placement | height, wall, distance from heater/window/bed |
| Electric heater on/off times | on ____ off ____ (room ____) → `heater_on = 1` rows |
| Doors/windows | as normal / changes at ____ |
| Anything unusual | ____ |
| Logged by | ____ |

This sheet is what makes the data trustworthy in the writeup and the video.
