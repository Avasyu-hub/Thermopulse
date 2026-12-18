# THERMOPULSE — Demo Video Script

**Target duration:** 2:45–2:55
**Owner:** Sejal
**Review:** Avasyu and team

## Recording principles

- Every numerical result must come from verified application output.
- Predicted values must be labelled "Model estimate".
- Simulated homes and readings must be labelled "Simulated".
- Never present simulated readings as real sensor measurements.
- Do not show an RMSE value without an actual evaluation.
- Only demonstrate cloud services that have been successfully verified.

| Time | Shot | Voice-over | Responsible |
|---|---|---|---|
| 0:00–0:15 | Open THERMOPULSE dashboard and show a simulated home. Show a notification only if working. | "During cold winter nights, elderly people can face dangerous indoor conditions. But family members may be far away. THERMOPULSE aims to help caregivers understand these conditions and make informed decisions." | Sejal, Dhruba |
| 0:15–0:45 | Show sensor-data workflow and temperature readings. Label simulated data clearly. | "THERMOPULSE uses room-specific temperature readings to understand indoor conditions. Our data pipeline validates and organises readings before they reach the system." | Sejal |
| 0:45–1:15 | Show thermal engine validation or model evaluation, if implemented. | "Before relying on a prediction, the system needs to evaluate its model against available readings. This helps identify when its predictions may not be reliable." | Avasyu, Aheli |
| 1:15–1:45 | Show dashboard night-time chart and room information. Label predictions as model estimates. | "The system is designed to estimate how indoor temperatures may change during the night, helping caregivers understand which rooms may need attention." | Aheli |
| 1:45–2:05 | Demonstrate an available recommendation and explanation. | "Instead of showing only a number, THERMOPULSE aims to explain its recommendations and the reasoning behind them." | Aheli, Sejal |
| 2:05–2:20 | Show data-validation warning, if implemented. | "Reliable decisions start with reliable data. Invalid or incomplete readings should be identified rather than silently accepted." | Sejal |
| 2:20–2:35 | Show safety-rule refusal, if implemented and verified. | "Safety is essential. The system is designed to reject unsafe heating recommendations rather than encourage dangerous practices." | Avasyu |
| 2:35–2:55 | Show verified architecture diagram and deployed services. | "THERMOPULSE brings together sensor data, thermal modelling, cloud infrastructure and AI-assisted explanations to support safer cold-night decisions." | Dhruba, Sejal |

## Recording checklist

### Application
- [ ] Dashboard opens successfully.
- [ ] Demonstration data is labelled correctly.
- [ ] Model estimates are labelled.
- [ ] Displayed values come from verified outputs.
- [ ] No unsupported accuracy claims.

### Technical demonstrations
- [ ] CSV validation demonstrated.
- [ ] Thermal engine output verified.
- [ ] Safety checks demonstrated, if implemented.
- [ ] AI explanation demonstrated.
- [ ] Cloud integrations shown only after verification.

### Video
- [ ] Screen recording at 1080p.
- [ ] Clear voice-over.
- [ ] Captions enabled.
- [ ] No unnecessary pauses.
- [ ] Total duration below three minutes.
- [ ] Final video reviewed by the team.

## Important limitations

If a feature is not working by recording time, do not simulate a successful live integration.

Use a clearly labelled architecture diagram or explain the intended functionality instead.

Never invent sensor measurements, RMSE, AWS deployment results, notification delivery results or real-world household outcomes.
