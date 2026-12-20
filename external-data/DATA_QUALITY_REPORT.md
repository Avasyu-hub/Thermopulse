# THERMOPULSE — Historical Dataset Quality Report

## 1. Dataset identification

- Dataset: Yavatmal Indoor Data
- Research source: Indoor heat measurement data from low-income households in rural and urban South Asia
- DOI: https://doi.org/10.6084/m9.figshare.12546368.v1
- Location: Sonurli, Yavatmal, Maharashtra, India
- Selected logger ID: `10900696`
- Sensor location in source metadata: Bedroom
- Prepared file: `yavatmal_sonurli_bedroom_full_historical.csv`

This is an external historical research dataset. It was not collected
by the THERMOPULSE project team.

## 2. Source data and extraction

The original research file is `Yavatmal Indoor Data.csv`.

Relevant source columns:

- `DD/MM/YYYY`: measurement date
- `Time`: measurement time
- `10900696`: selected logger's temperature measurement

The selected logger contains 89,342 available temperature readings.

The prepared CSV uses the following fields:

- `ts`: ISO 8601 timestamp with the India Standard Time offset (+05:30)
- `room_id`: `bedroom`
- `temp_c`: original temperature measurement in degrees Celsius
- `rh_pct`: unavailable for this selected logger
- `heater_on`: unavailable in the selected source records

Original date and time values were combined into timestamps.
The source temperature values were retained without intentional
modification. The source logger location was mapped to `bedroom`.

## 3. Extraction fidelity verification

The original research file was independently compared with the
prepared CSV using Python's standard library.

| Check | Result |
|---|---:|
| Original available readings | 89,342 |
| Prepared CSV readings | 89,342 |
| Same reading order | Yes |
| Same temperature values | Yes |
| First mismatch | None |

The comparison checked every available temperature record in order.
It confirmed that the prepared CSV preserves the original sequence
and temperature values.

## 4. Dataset coverage

- First reading: 10 May 2016
- Last reading: 19 February 2018
- Total prepared readings: 89,342
- Room identifier: `bedroom`

The source file contains 93,685 rows overall. For logger `10900696`,
89,342 temperature measurements were available and 4,343 source
measurements were missing.

Missing measurements were not fabricated or interpolated.

## 5. Temperature summary

Independent inspection of the prepared CSV produced these results:

| Metric | Value |
|---|---:|
| Average temperature | 28.47°C |
| Median temperature | 28.5°C |
| Minimum temperature | 12.0°C |
| Maximum temperature | 44.7°C |
| Readings below 15°C | 239 |
| Readings above 40°C | 2,190 |

The minimum and maximum values were also confirmed in the original
research file.

These are descriptive statistics for this particular logger and
historical measurement period. They should not be interpreted as
current indoor conditions.

## 6. Timestamp and interval quality

The quality inspection identified 23 repeated timestamp values.

Further comparison with the original research CSV confirmed that
these repeated times were already present in the source data.

Four affected dates were inspected:

| Date | Original source rows | Repeated time values |
|---|---:|---:|
| 28 August 2016 | 148 | 4 |
| 1 September 2016 | 150 | 6 |
| 3 September 2016 | 150 | 6 |
| 11 September 2016 | 151 | 7 |
| Total | 599 | 23 |

The repeated timestamps have different temperature values in the
original source. They are therefore retained rather than silently
deleted, averaged, or overwritten.

The interval inspection found that 10-minute intervals are the
dominant pattern, but irregular intervals and longer gaps also exist.

The dataset should not be treated as a perfectly continuous,
uniformly sampled time series.

## 7. Missing fields

For all 89,342 prepared records:

- `rh_pct` is blank.
- `heater_on` is blank.

These fields were not available for the selected logger in the
extracted records.

Blank values must not be interpreted as zero, normal humidity,
or a heater being switched off.

## 8. THERMOPULSE CSV validation

The prepared CSV was checked using the project's CSV uploader
in dry-run mode.

Validation result:

- CSV validation: successful
- Total readings: 89,342
- Bedroom readings: 89,342
- Invalid rows: 0
- Backend upload: not performed

The dry-run confirmed that the prepared CSV satisfies the uploader's
current input validation rules. It does not establish that the data
has been uploaded to a backend or tested against live hardware.

## 9. Limitations and responsible use

1. The readings are historical external research measurements.
2. They are not live THERMOPULSE sensor readings.
3. They were not collected by the THERMOPULSE team.
4. Humidity and heater-state telemetry are unavailable for this logger.
5. The source contains repeated timestamps and irregular intervals.
6. Some source measurements are missing.
7. Temperature extremes should be interpreted in their original
   measurement context.
8. The dataset does not demonstrate physical sensor deployment.
9. It must not be presented as current household monitoring data.

This dataset can support historical-data ingestion, data validation,
exploratory analysis, and demonstration of the project's data pipeline.
It does not independently establish real-time monitoring performance
or validate the system's safety recommendations.

## 10. Attribution

Original research dataset:

Yavatmal Indoor Data, part of the research dataset
"Indoor heat measurement data from low-income households in rural
and urban South Asia".

DOI: https://doi.org/10.6084/m9.figshare.12546368.v1

Refer to the original Figshare record for the applicable licence
and full attribution requirements.
