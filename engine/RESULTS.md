# THERMOPULSE engine — results

## Future work

- **Learnability check on mean |T − T_out|.** `MIN_INDOOR_OUTDOOR_DIFF_C` currently tests the signed mean(T − T_out). A room that sits 3 °C *below* outdoor (daytime lag) is as informative about k as one 3 °C above, but the signed mean lets the two cancel. Tried while extending the mock readings through the day (2026-12-19): the mean dropped to 0.6–1.4 °C and 3 of 4 rooms became `model_unavailable`. Switching to the mean absolute difference needs a spec change (ENGINE_SPEC §1/§2.1).
- **Evening heater in the mock data.** If mock readings are extended up to `night.start` (so no bridge is needed), also run the bedroom heater in the evening (e.g. 17:00–18:00). Otherwise heater-on readings drop below `HEATER_TERM_MIN_FRACTION` (1 h of 22 h = 4.5 % < 5 %), the heater term is dropped and the fitted bedroom k falls to ≈ 0.18 instead of 0.22. Note: even then, the delhi rooms start at ≈ 15 °C at 19:00, not the 19 °C hard-coded in `decision_home_demo_delhi.json`.
