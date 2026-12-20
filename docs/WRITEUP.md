# THERMOPULSE: cold-night alerts for caregivers

> *"At 3 AM tonight, Dadi's bedroom will fall to about 8 °C."*
> Every evening THERMOPULSE tells a caregiver which room will get dangerously cold tonight, at what hour, and the cheapest thing that helps. It refuses to advise when the data or the heating setup is unsafe to plan around.

**Winter Hacks** (WeMakeDevs × AWS Builder Center, Bharat Builds Tour), 17–20 December 2026
**Team:** Avasyu Roy (team lead) · Dhruba Roy · Aheli Jana · Sejal Panigrahi
**Repo:** https://github.com/Avasyu-hub/Thermopulse

---

## 1. The problem

Older people in poorly heated homes are at risk on very cold nights, and the family member who cares for them often lives in another city. The caregiver usually does not know which room gets coldest, when it crosses a dangerous level, or which cheap change would help.

- WHO's *Housing and Health Guidelines* (2018) propose about **18 °C** as a safe and well-balanced indoor temperature in cold seasons for the general population; older and vulnerable people may need it warmer. [1]
- A Press Information Bureau release (23 October 2025, NHRC, NCRB figures) reported **3,639 deaths attributed to cold-wave exposure in India in 2019–2023**. This covers the general population, not only older people. [2]
- The common low-cost answer in many homes, a charcoal *angithi* or an unvented fuel heater in a closed room, can cause **carbon monoxide** poisoning, which has no smell. [3]

## 2. Who it is for

- Sons and daughters looking after an elderly parent from far away.
- Caregivers and NGO or community volunteers during a cold wave.

## 3. What we built

THERMOPULSE learns how fast each room loses heat from one night of readings from a cheap temperature sensor, combines that with tonight's hourly weather forecast, simulates the night, and ranks fixes by degrees gained per rupee. It checks its own accuracy on readings it did not learn from, and refuses to give advice when it should not.

### 3.1 The engine (Python, numpy only)
- **Room model:** one-zone cooling, `dT/dt = −k·(T − T_out) + g·heater_on`. `k` (heat loss per hour) and `g` (electric heater warming) are fitted per room by grid search.
- **Validation before prediction:** fit on the first 70 % of readings, predict the last 30 %. If the error (RMSE) is above 1.0 °C or the fit is not physical, the room shows **"Prediction unavailable"** and no number.
- **Data checks:** too few readings, impossible values, sudden jumps (a sensor next to a heater or in sunlight) and outliers are caught first, and the caregiver is told what to fix.
- **Safety rules are code, not text:** an indoor charcoal heater, or an unvented fuel-burning heater, ends the request with a fixed warning and no operating instructions (`planning_refused`). If venting is unknown, it asks before planning. Any fuel heater triggers a carbon-monoxide-alarm recommendation.
- **Tonight:** steps the model through the forecast from the latest reading and gives a range, the minimum and its time, and when the room drops below the caregiver's alert level and below 18 °C.
- **Fixes:** re-simulates each permitted fix (sleep in another room using *that room's own learned model*, run the electric heater an hour longer, plastic sheet on the window, curtains, door draft strip) and ranks them by °C gained per ₹100. Each fix is labelled **Measured** (from the room's own data) or **Team estimate** (an assumed effect).
- **Tests:** 56 automated tests (model recovery, checks, safety rules, contract shape, determinism).

### 3.2 Cloud backend on AWS (region ap-south-1, Mumbai)
- **API Gateway (HTTP API) + Lambda** (`api`): 8 routes: health, list and create homes, home details, upload readings, list readings, run now, latest result.
- **DynamoDB:** `tp_homes`, `tp_readings`, `tp_results`.
- **EventBridge Scheduler → Lambda** (`nightly`): every day at **19:00 IST** it loads each home's last 48 h of readings, fetches the Open-Meteo forecast, runs the engine, stores the Decision and, if the alert fires, sends the message.
- **Amazon SNS:** email alert to the caregiver, with a link to the dashboard.
- **AWS Amplify Hosting:** the dashboard.
- Defined as code in **AWS SAM** (`infra/template.yaml`). 9 backend tests.
- The team confirmed the scheduled 19:00 IST run working end to end once: scheduler → Lambda → engine → explainer → SNS email.

### 3.3 Alert text (explainer)
Turns the engine's result into a short caregiver message ("Bedroom may fall to about 8.2 °C by 06:30 tonight…"). It may only use numbers that are in the engine's output, and a number check rejects any text that disagrees. The deployed version uses fixed templates; a Strands Agents / Amazon Bedrock version is written but **not enabled** on the deployed stack. 12 tests.

### 3.4 The dashboard (React + TypeScript)
- An illustrated **cutaway of the home** (day and night versions of the same scene). Each room carries a card with tonight's minimum, its time, the range and when it drops below the alert level; fixes are pinned to the object they change (window, door, the "sleep here tonight" arrow).
- Right panel: tonight's forecast chart with the alert level and the 18 °C line, the accuracy chart on held-out readings, and the ranked fixes table.
- **Why?** drawer: the engine's full trace (readings used, learned k and g, thresholds, rules fired, fixes rejected, limitations).
- Sensor panel with the stored readings and a CSV upload; Run now with an alert-text preview; Add a home.
- Every number on screen comes from the engine. Labels kept visible: *Model estimate*, the range, *Simulated data*, *Team estimate*, *Cannot detect carbon monoxide*.

### 3.5 Data tools
`sensor/merge_logs.py` and `sensor/upload_csv.py` (validate, merge and upload sensor CSVs, with a dry-run mode), `scripts/seed_demos.py` (seed the demo homes into the API) and `scripts/local_api.py` (run the backend locally).

## 4. Demo homes and what they show

| Home | Data | What THERMOPULSE does |
|---|---|---|
| Dadi's home, Delhi | Simulated room readings with a Delhi-like cold night (labelled on screen) | Plans the night. On the demo data the engine predicts the bedroom at about **8.2 °C by 06:30**; best fix "sleep in the inner room" (+0.9 °C, measured from that room's model) |
| Our room, Kolkata | Simulated until a real log is uploaded (labelled "mock until real log arrives") | Plans the night, accuracy chart |
| Charcoal heater indoors | Simulated | **Refuses** to plan; carbon-monoxide warning |
| Gas heater, venting unknown | Simulated | **Asks** whether the heater is vented before giving any advice |
| Sensor next to heater | Simulated | **"Check the sensor"**: readings jump in a way a room cannot |

## 5. Team and contributions

| Member | Role | Built |
|---|---|---|
| **Avasyu Roy** | Team lead, engine | Architecture, work plan and data contract; the engine (checks, safety rules, model, validation, night simulation, fixes, trace) and its tests; the first room-view dashboard wired to all 8 API routes; end-to-end testing |
| **Dhruba Roy** | Cloud / backend | AWS SAM stack, Lambda handlers, DynamoDB, Open-Meteo client, nightly EventBridge run, SNS alerts, Amplify hosting, demo seeding, deployment |
| **Aheli Jana** | Front end | The illustrated cutaway dashboard (day/night scenes, room cards, fix tags, charts) and the local backend runner |
| **Sejal Panigrahi** | Data, AI text, docs | Sensor CSV utilities, external dataset preparation, the explainer with number checks and tests, sources, demo script and writeup |

## 6. Testing

- **77 automated tests pass:** engine 56, explainer 12, backend 9.
- The dashboard was tested against the real backend code (API handler + engine + explainer, seeded with `scripts/seed_demos.py`): all 8 routes, all 5 demo homes, Run now, upload and Add a home.
- Passing tests show the software behaves as designed. They do **not** show how accurate predictions are in a real room.

## 7. Limitations (honest)

- **No real sensor log from our own rooms yet.** The demo homes use simulated readings, labelled on screen. Real-world prediction accuracy has not been measured, so we report no real-world RMSE.
- An external historical dataset (Sonurli, Yavatmal, Maharashtra: 144 bedroom readings, 10 May 2016) was added for format and ingestion testing only. It is not live data and is not used for the demo predictions.
- One-zone model: ignores sun, cooking and body heat; the range covers model-fit uncertainty, not forecast error.
- Fix effects marked *Team estimate* are assumptions, not measurements.
- **Cannot detect carbon monoxide.** Temperature readings say nothing about air safety; a certified CO alarm is needed with any fuel-burning heater.
- Alert text is template-based; Strands Agents / Bedrock is not enabled.
- A decision-support tool for caregivers, not medical or safety advice.

## 8. AI tools used

Listed per member in `docs/AI_USE.md`: Claude, Claude Code and Gemini (engine, backend, explainer, dashboard, docs), and Antigravity with Gemini (illustrated dashboard); the illustrated room artwork was generated with Gemini. Inside the product, the alert text comes from fixed templates over the engine's numbers, not from a live AI model.

## 9. Sources

1. WHO, *Housing and Health Guidelines* (2018). https://www.ncbi.nlm.nih.gov/books/NBK535294/
2. Press Information Bureau, Government of India, NHRC release, 23 October 2025. https://www.pib.gov.in/PressReleasePage.aspx?PRID=2181841
3. CDC, *Carbon Monoxide Poisoning Basics*. https://www.cdc.gov/carbon-monoxide/about/index.html
