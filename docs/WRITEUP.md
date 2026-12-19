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

THERMOPULSE uses a layered architecture that combines indoor temperature data, a thermal decision engine, cloud services, an explanation component, and a web dashboard.

### 4.1 Sensor and Data Layer

The project includes utilities for validating, merging, and uploading temperature-reading CSV files. The intended hardware setup uses an ESP32 with suitable temperature and humidity sensors. During development and demonstration, the team also uses simulated readings.

An external historical indoor-temperature dataset from Sonurli, Yavatmal, Maharashtra, India, was added for data-format and ingestion testing. It contains 144 bedroom readings recorded at 10-minute intervals on 10 May 2016. This is historical research data, not live data collected by the THERMOPULSE team.

### 4.2 Thermal Decision Engine

The thermal engine processes home configuration and indoor readings to evaluate room conditions and produce decisions and recommendations. It includes safety checks, data validation, and room-level analysis. The engine has been tested as part of the project test suite.

### 4.3 Backend and Cloud Layer

The deployed system uses AWS cloud services to receive and process readings, run the thermal engine, store data, and deliver notifications. The scheduled workflow uses Amazon EventBridge Scheduler to trigger the backend Lambda function. The resulting alert is sent through Amazon SNS.

The team confirmed that the scheduled 19:00 IST workflow ran successfully, connecting the scheduler, Lambda, engine, explainer, and email notification.

### 4.4 Explanation Layer

The explanation component converts engine results into understandable messages. The currently deployed version uses validated fixed templates and checks that explanations are consistent with the engine's numerical results.

Strands Agents and Amazon Bedrock are not enabled on the deployed stack. Therefore, current alert messages are template-generated, not Bedrock-generated.

### 4.5 Frontend Dashboard

The project provides a React-based web dashboard hosted on AWS Amplify. The deployed dashboard is connected to the backend and displays the available demo homes and their information. The dashboard link is also included in alert emails.

## 5. M4 Contributions: Data and AI Explanation

My primary responsibilities were the sensor/data utilities, CSV validation, the explanation component, and supporting project documentation and demonstrations.

### 5.1 CSV Data Utilities

Two main utilities were developed:

- `sensor/merge_logs.py` — combines temperature-reading CSV logs.
- `sensor/upload_csv.py` — validates CSV files and supports uploading readings to the backend, including a dry-run mode.

The merge utility was tested using two sample room datasets containing 133 readings each, producing 266 merged readings. The uploader successfully validated all 266 readings in dry-run mode.

A genuine historical indoor-temperature dataset from Sonurli, Yavatmal, Maharashtra, India, was also added under `external-data/`. It contains 144 bedroom readings recorded at 10-minute intervals on 10 May 2016. The original measurements were preserved, and timestamps were converted to ISO 8601 format with the Indian timezone offset (+05:30).

The Yavatmal dataset passed CSV validation in dry-run mode. It is external historical research data and must not be represented as live readings collected by the THERMOPULSE team. Its backend ingestion into a separate test home remains a separate verification task.

### 5.2 Explanation Component

The explanation component converts the thermal engine's decisions into clear messages that users can understand.

Its responsibilities include:

- Generating validated, fixed-template alert messages from engine results.
- Checking that numerical values in explanations agree with the engine output.
- Handling missing or insufficient data.
- Explaining room conditions and relevant recommendations.
- Providing regression tests for explanation behaviour.

The deployed backend currently returns messages with `generated_by: "template"`. Strands Agents and Amazon Bedrock are not enabled on the deployed stack, so the current messages are template-generated rather than generated by a live Bedrock model.

### 5.3 Testing and Validation

The CSV utilities were tested using sample datasets and dry-run validation. The historical Yavatmal dataset was also validated without sending data to the backend.

The latest full project test run reported 77 passing tests. These tests support the reliability of the project's implemented components, although passing software tests do not establish the accuracy of predictions from physical sensors.

### 5.4 Documentation and Demonstration Support

Additional contributions included maintaining the project write-up, documenting data sources and AI usage, updating the demonstration script, and preparing explanations of the system's data flow and notification workflow.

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

The project uses multiple data sources for development, testing, and demonstration.

### Simulated Data

Simulated indoor-temperature readings are used to test the thermal engine, CSV utilities, and application workflows. These datasets help verify data handling and system behaviour but do not represent actual household measurements.

### External Historical Data

A genuine historical indoor-temperature dataset from Sonurli, Yavatmal, Maharashtra, India, was added to the repository. It contains 144 bedroom readings recorded on 10 May 2016 at 10-minute intervals.

The dataset passed CSV validation in dry-run mode. It is retained as external historical research data and is not presented as live sensor data collected by the project team.

### Software Testing

The latest full project test run reported 77 passing tests. These tests verify implemented software behaviour, including the thermal engine and explanation component.

### Validation Limitations

Physical sensor collection and real-world prediction accuracy have not been established through the available test data. No real-world accuracy or RMSE value should be reported without an appropriate evaluation using genuine measured data.

Historical readings must retain their original timestamps and must not be treated as current readings.

## 8. Limitations

- Physical sensor readings have not yet been collected and validated by the team in the M4 development environment.
- Simulated readings do not establish real-world sensor accuracy.
- The external Yavatmal dataset is historical research data, not live THERMOPULSE sensor data.
- Temperature predictions depend on the quality and availability of input data.
- Estimated heating improvements may differ from actual household outcomes.
- Indoor temperature monitoring cannot detect carbon monoxide.
- The deployed explanation component currently uses fixed templates; Strands Agents and Amazon Bedrock are not enabled.
- The system is a decision-support tool and does not replace professional health or safety advice.

## 9. AI Tools and Development Transparency

AI-assisted development tools were used during implementation, testing, debugging, and documentation. Contributions and tool usage across the project are documented in `docs/AI_USE.md`.

The deployed explanation component currently generates validated, fixed-template messages based on the thermal engine's output. Although Strands Agents and Amazon Bedrock integration was explored, it is not enabled on the current deployed stack.

The project distinguishes between AI-assisted software development and AI-generated messages within the deployed application.

## 10. Conclusion

THERMOPULSE explores how indoor temperature data, thermal modelling, cloud services, and understandable explanations can help caregivers identify potentially unsafe cold conditions and make more informed decisions.

The project combines a tested thermal engine, CSV data utilities, a template-based explanation component, and a deployed cloud-connected architecture.

Its scheduled notification workflow has been demonstrated successfully. However, physical sensor validation and real-world prediction accuracy remain areas for future work.
