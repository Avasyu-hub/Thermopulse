# External Historical Temperature Dataset

## Source

- Dataset: Yavatmal Indoor Data
- Research dataset DOI: https://doi.org/10.6084/m9.figshare.12546368.v1
- Location: Sonurli, Yavatmal, Maharashtra, India
- Sensor logger ID: 10900696
- Sensor location in source metadata: Bedroom

## Selected data

- Date: 10 May 2016
- Measurements: 144
- Sampling interval: 10 minutes
- Measurement: Indoor temperature (degrees Celsius)

## CSV preparation

The original temperature measurements were extracted without changing
their recorded values.

The original date and time fields were converted to ISO 8601 timestamps.
The +05:30 timezone offset represents India Standard Time.

The source sensor location was mapped to the CSV room_id `bedroom`.

## Important limitations

- These are historical external research measurements.
- They are not live THERMOPULSE sensor readings.
- They are not measurements collected by the THERMOPULSE team.
- The source does not provide heater-state telemetry for this export.
- This file must not be presented as a live-data demonstration.

## Validation

Validated using the THERMOPULSE CSV uploader in dry-run mode.

Result:
- CSV validation successful
- Total readings: 144
- Bedroom readings: 144
- No data was sent to the backend.
