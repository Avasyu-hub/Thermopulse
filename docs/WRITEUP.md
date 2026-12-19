# THERMOPULSE — Intelligent Cold-Night Safety and Heating Assistant

## 1. Problem Statement

Elderly people living in poorly heated homes can face health risks during extremely cold nights. Family members, caregivers and community volunteers may not know which rooms become dangerously cold, when additional heating is needed, or which affordable improvements could help.

The World Health Organization (WHO) identifies approximately 18°C as a safe and well-balanced indoor temperature for the general population during cold seasons in temperate and colder climates. Older people and other vulnerable groups may require higher minimum temperatures.

In India, a Press Information Bureau release dated 23 October 2025 reported 3,639 deaths attributed to exposure to cold waves between 2019 and 2023, based on NCRB data. This figure covers the general population and should not be interpreted as an elderly-only statistic.

THERMOPULSE aims to help caregivers understand indoor temperature patterns and make more informed decisions about cold-night safety.

## 2. Target Users

- Families caring for elderly parents or relatives.
- Caregivers who monitor indoor conditions remotely.
- Community organisations and NGOs supporting vulnerable households.
- Volunteers assisting people during cold-wave conditions.

## 3. Proposed Solution

THERMOPULSE is designed as an intelligent indoor temperature monitoring and decision-support system.

Its workflow includes:

1. Collecting indoor temperature and humidity readings.
2. Organising readings by room and timestamp.
3. Learning room-specific cooling behaviour from historical readings.
4. Estimating indoor temperature conditions for upcoming nights.
5. Evaluating possible heating and insulation improvements.
6. Applying safety checks before producing recommendations.
7. Presenting results through a web dashboard.
8. Providing understandable explanations for generated decisions.

The system is intended to support caregivers, not replace medical advice or professional safety assessments.

## 4. Technical Architecture

The project is organised into four main components.

### Sensor and Data Layer

- ESP32 and temperature/humidity sensors are intended for physical data collection.
- CSV utilities support merging room-specific logs.
- The uploader validates CSV readings before sending them to the backend.
- Simulated datasets support development and demonstration when physical readings are unavailable.

### Thermal Engine

The M1 thermal engine has been implemented and merged into the main branch.

The implementation includes:

- Data validation.
- Temperature model evaluation.
- Night-time simulation.
- Safety-rule evaluation.
- Heating and improvement recommendations.
- Decision tracing.
- Contract and determinism tests.

The engine is available in the repository under the `engine-v0.1.0` release tag. Its automated test suite contains 49 passing tests.

### Backend and Cloud Layer

The planned cloud architecture uses:

- AWS Lambda for backend execution.
- DynamoDB for storing readings, models and decisions.
- Amazon Bedrock for AI-assisted explanations.
- Strands Agents for explanation workflows.
- Amazon SNS for notifications.
- Amazon EventBridge Scheduler for scheduled execution.

These integrations remain subject to successful deployment and end-to-end verification.

### Frontend Layer

The React-based dashboard is intended to display:

- Homes and rooms.
- Indoor conditions.
- Temperature predictions.
- Heating recommendations.
- Decision explanations.

The frontend currently supports development and demonstration using mock data. Live backend integration must be verified separately.

## 5. M4 Contributions: Data and AI Explanation

The M4 contribution includes sensor-data utilities, an AI explanation component, research and project documentation.

### 5.1 CSV Data Utilities

Two utilities were developed:

**`sensor/merge_logs.py`**

- Merges room-specific CSV logs.
- Assigns room identifiers.
- Sorts readings chronologically.
- Supports heater-state intervals.
- Validates input data.

**`sensor/upload_csv.py`**

- Validates required CSV columns.
- Checks timestamps and room identifiers.
- Validates temperature and humidity values.
- Checks heater-state values.
- Supports dry-run validation.
- Uploads valid readings to the backend API.

Local tests successfully merged two simulated room logs containing 133 readings each, producing 266 merged readings.

The uploader's dry-run successfully validated 266 simulated readings. Actual backend upload integration remains subject to M2 API availability.

### 5.2 AI Explanation Component

The explainer component was developed to generate understandable explanations for system decisions.

Its implementation includes:

- A template-based explanation fallback.
- An optional Strands/Bedrock integration.
- Number-checking logic to reduce unsupported numerical claims.
- Handling for missing improvement recommendations.
- Context-aware cold-temperature explanations.
- Regression tests for safety and explanation behaviour.

All 12 explainer tests passed.

The combined engine and explainer test suite passed all 61 tests.

Actual Bedrock generation and cloud integration have not yet been verified.

## 6. Research and Safety Considerations

### Indoor Temperature

WHO's 2018 Housing and Health Guidelines propose approximately 18°C as a safe and well-balanced indoor temperature for the general population during cold seasons in temperate and colder climates.

This is not a universal medical threshold for every Indian household. Vulnerable people may need warmer conditions.

Reference: WHO, Housing and Health Guidelines (2018).

https://www.ncbi.nlm.nih.gov/books/NBK535294/

### Cold-Wave Exposure in India

A Press Information Bureau release dated 23 October 2025 reported 3,639 deaths attributed to exposure to cold waves in India between 2019 and 2023, based on NCRB figures.

This demonstrates the importance of cold-weather safety awareness, although the statistic is not specific to elderly people.

Reference: Press Information Bureau, Government of India — NHRC release (23 October 2025).

https://www.pib.gov.in/PressReleasePage.aspx?PRID=2181841

### Carbon Monoxide Safety

Carbon monoxide is a colourless and odourless gas that can cause serious harm.

The CDC advises never burning charcoal indoors or using fuel-burning appliances in ways that can expose occupants to carbon monoxide.

THERMOPULSE must not recommend indoor charcoal burning or unsafe unvented fuel heating. Temperature readings alone cannot establish whether indoor air is safe.

Reference: CDC, Carbon Monoxide Poisoning Basics.

https://www.cdc.gov/carbon-monoxide/about/index.html

### Heating and Insulation Improvements

The effectiveness of improvements such as insulation, curtains and room relocation depends on building conditions and actual household circumstances.

Any estimated improvement shown by the system must be clearly labelled as an estimate unless supported by measurements.

## 7. Data and Validation

The project uses simulated readings for development and demonstration.

The CSV utilities were tested locally using simulated two-room readings. These tests verify data handling and validation behaviour, not physical sensor accuracy.

Physical sensor collection and validation must be documented separately when genuine readings become available.

No real-world prediction accuracy or RMSE value should be reported without an actual evaluation using appropriate measured data.

The automated test suite currently reports:

- Thermal engine: 49 passing tests.
- Explainer: 12 passing tests.
- Combined total: 61 passing tests.

These tests verify software behaviour and do not establish physical sensor or real-world prediction accuracy.

## 8. Limitations

- Physical sensor readings are not yet available in the M4 development environment.
- Simulated readings do not establish real-world sensor accuracy.
- Temperature predictions depend on the quality and availability of input data.
- Estimated heating improvements may differ from actual household outcomes.
- Indoor temperature monitoring cannot detect carbon monoxide.
- Cloud integration and Bedrock execution require end-to-end verification.
- The system is a decision-support tool and does not replace professional health or safety advice.

## 9. AI Tools and Development Transparency

AI-assisted development was used during implementation and documentation.

The explainer component includes an optional Strands/Bedrock integration with a template fallback. Its cloud execution must be verified separately.

AI-assisted contributions across the project are documented in `docs/AI_USE.md`.

## 10. Conclusion

THERMOPULSE explores how sensor data, thermal modelling, cloud services and AI-generated explanations can help caregivers understand indoor cold conditions.

Its goal is to make indoor temperature monitoring more understandable and support safer, more informed decisions during cold weather.

The project combines a tested thermal engine, data validation utilities, an explanation component and a cloud-connected architecture into a broader cold-night safety solution.
