# External Historical Temperature Dataset

## Source

- Dataset: Yavatmal Indoor Data
- Research dataset DOI: https://doi.org/10.6084/m9.figshare.12546368.v1
- Location: Sonurli, Yavatmal, Maharashtra, India
- Sensor logger ID: 10900696
- Sensor location in source metadata: Bedroom

## Dataset files

### 1. Original short extract

File: `yavatmal_sonurli_bedroom_2016-05-10.csv`

- Measurements: 144
- Date: 10 May 2016
- Sampling interval: 10 minutes
- Measurement: Indoor temperature (degrees Celsius)

### 2. Expanded historical dataset

File: `yavatmal_sonurli_bedroom_full_historical.csv`

- Measurements: 89,342
- First reading: 10 May 2016
- Last reading: 19 February 2018
- Measurement: Indoor temperature (degrees Celsius)
- Room identifier: bedroom

## CSV preparation

The original temperature measurements were extracted without
intentionally changing their recorded values.

Original date and time fields were converted to ISO 8601 timestamps.
The +05:30 timezone offset represents India Standard Time.

The source sensor location was mapped to the CSV room_id `bedroom`.

## Validation

The expanded dataset was validated using the THERMOPULSE CSV uploader
in dry-run mode.

Results:
- CSV validation successful
- Total readings: 89,342
- Bedroom readings: 89,342
- Invalid rows: 0
- No data was sent to the backend.

An independent Python standard-library inspection reported:
- Minimum temperature: 12.0°C
- Maximum temperature: 44.7°C
- Mean temperature: 28.47°C

## Important limitations

- These are historical external research measurements.
- They are not live THERMOPULSE sensor readings.
- They were not collected by the THERMOPULSE team.
- Humidity values are unavailable for this selected logger.
- Heater-state telemetry is unavailable.
- Missing humidity and heater values must not be treated as zero.
- Historical timestamps must not be changed to current dates.
- Temperature extremes should be checked against source records before
  being used for model evaluation.
- This dataset demonstrates historical data ingestion, not live
  hardware deployment.

## Licence and attribution

Original research data:
https://doi.org/10.6084/m9.figshare.12546368.v1

Refer to the original dataset record for licence and attribution details.

## Original-source completeness check

The original Yavatmal Indoor Data file contains 93,685 rows.

For logger 10900696:
- Valid temperature measurements: 89,342
- Missing source measurements: 4,343
- Valid measurements retained in the extracted CSV: 89,342

The extracted CSV contains the available temperature measurements.
Missing source measurements were not fabricated or interpolated.

The minimum and maximum values in the extracted CSV were also
confirmed in the original research file.
