# THERMOPULSE - Demo Video Script

**Target duration:** 2:45-2:55
**Owner:** Sejal
**Review:** Avasyu and team

## Recording Principles

- Every numerical result must come from verified application output.
- Predicted values must be labelled "Model estimate".
- Simulated homes and readings must be labelled "Simulated".
- Never present simulated readings as real sensor measurements.
- Do not show an RMSE value without an actual evaluation.
- Only demonstrate cloud services that have been successfully verified.
- Do not describe template-based explanations as AI-generated.

## Demo Timeline

| Time | Shot | Voice-over | Responsible |
|---|---|---|---|
| 0:00-0:15 | Open the THERMOPULSE dashboard and show a simulated home. Show a notification only if working. | "During cold winter nights, elderly people can face dangerous indoor conditions. But family members may be far away. THERMOPULSE aims to help caregivers understand these conditions and make informed decisions." | Sejal, Dhruba |
| 0:15-0:45 | Show the sensor-data workflow and temperature readings. Label simulated data clearly. | "THERMOPULSE uses room-specific temperature readings to understand indoor conditions. Our data pipeline validates and organises readings before they reach the system." | Sejal |
| 0:45-1:15 | Show the implemented thermal engine processing sample input and producing a decision output. | "The thermal engine validates input data, evaluates room conditions, applies safety rules and generates recommendations. Its automated test suite verifies important engine behaviours." | Avasyu |
| 1:15-1:45 | Show the dashboard night-time chart and room information. Label predictions as model estimates. | "The system estimates how indoor temperatures may change during the night, helping caregivers understand which rooms may need attention." | Avasyu |
| 1:45-2:05 | Demonstrate an available recommendation and its explanation. | "Instead of showing only a number, THERMOPULSE explains its recommendations and the reasoning behind them, making system decisions easier to understand." | Avasyu, Sejal |
| 2:05-2:20 | Demonstrate CSV validation using the uploader's dry-run mode. Show the Yavatmal dataset, clearly labelled as historical external research data, not live sensor readings. | "Reliable decisions start with reliable data. Our CSV utilities validate readings and identify invalid or incomplete data before upload." | Sejal |
| 2:20-2:35 | Show a verified safety-rule refusal from the thermal engine. | "Safety is essential. The system rejects unsafe heating recommendations rather than encouraging dangerous practices." | Avasyu |
| 2:35-2:55 | Show the verified architecture diagram and deployed services, if available. | "THERMOPULSE brings together sensor data, thermal modelling, cloud infrastructure and explainable decision support to help caregivers make informed cold-night decisions." | Dhruba, Sejal |

## Recording Checklist

### Application
- [ ] Dashboard opens successfully.
- [ ] Demonstration data is labelled correctly.
- [ ] Model estimates are labelled.
- [ ] Displayed values come from verified outputs.
- [ ] No unsupported accuracy claims.
- [ ] Recommendations and explanations display correctly.

### Technical Demonstrations
- [ ] CSV validation demonstrated.
- [ ] Thermal engine output verified.
- [ ] Safety checks demonstrated.
- [ ] Explanation component demonstrated.
- [ ] Bedrock generation shown only if successfully enabled and verified.
- [ ] Cloud integrations shown only after verification.

### Video
- [ ] Screen recording at 1080p.
- [ ] Clear voice-over.
- [ ] Captions enabled.
- [ ] No unnecessary pauses.
- [ ] Total duration below three minutes.
- [ ] Final video reviewed by the team.

## Important Limitations

If a feature is not working by recording time, do not simulate a successful live integration.

Use a clearly labelled architecture diagram or explain the intended functionality instead.

Never invent sensor measurements, RMSE values, AWS deployment results, notification delivery results or real-world household outcomes.

Clearly distinguish between simulated data, model estimates and actual measured results.
