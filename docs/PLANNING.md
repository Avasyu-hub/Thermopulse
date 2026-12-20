> **Note:** this is the original weekend plan. Some planned items (ESP32 firmware, a real overnight sensor log) were not built. The explainer has an optional Strands Agents / Bedrock path in code, but the deployed stack uses the deterministic template. See the main README for what is actually live.

# THERMOPULSE — Architecture

> **"At 3 AM tonight, Dadi's bedroom will fall to about 9 °C."**
> A nightly alert that tells a caregiver how cold an elderly relative's room will get tonight, and the cheapest fix that helps.

**Winter Hacks** (WeMakeDevs × AWS Builder Center, Bharat Builds Tour) · 17–20 December 2026 · fully online
**Deadline: Sunday 20 December 2026, midnight IST.** Submit: public repo + writeup + demo video under 3 minutes.

---

## 1. Team

| # | Member | Track | Owns | Folder |
|---|---|---|---|---|
| M1 | **Avasyu Roy** (team lead) | **Engine lead** (Python, physics) | Data checks, safety policy, thermal model, validation, night simulation, fix ranking | `engine/` |
| M2 | **Dhruba** | **Cloud / backend** (AWS) | SAM template, DynamoDB, API, nightly EventBridge run, SNS alerts, Open-Meteo client | `backend/`, `infra/` |
| M3 | **Aheli Jana** | **Front end** | React dashboard on Amplify: setup form, room cards, charts, "Why?" trace, demo switcher | `web/` |
| M4 | **Sejal** | **Data, sensor, AI text, submission** | Real overnight sensor log, ESP32 firmware, test datasets, Strands Agents explainer, README/writeup/video | `sensor/`, `data/`, `explainer/`, `docs/` |

Roles are a proposal; swap freely, but keep two rules: **the strongest Python person is M1**, because every other part reads the engine's output, and **someone logs real room temperatures tonight** (Sejal leads; Avasyu backs up with an ESP32 if Sejal has no hardware). Each person's hour-by-hour plan is in `docs/TEAM.md`.

Everyone reads, in order: this file → `WORKPLAN.md` → `docs/CONTRACT.md` → your own folder's `README.md`.

---

## 2. What the product answers

The user is a **caregiver**: a son or daughter living away from an elderly parent, or a community/NGO volunteer during a cold wave. THERMOPULSE answers one question every evening:

> *"Which room will get dangerously cold tonight, at what hour, and what is the cheapest thing that helps?"*

It learns each room's heat loss from one night of readings from a cheap temperature sensor, combines that with tonight's hourly weather forecast, simulates the night, and ranks fixes by degrees gained per rupee. It checks its own accuracy on readings it did not train on, and **refuses** to advise when the data or the heating setup is unsuitable.

### Non-negotiable rules

1. **Every number on screen or in an alert comes from the engine** (`engine/`). Nobody types a temperature into HTML, JS, an alert template or the demo script. If a value is not computed, show `—`.
2. **The AI (Strands Agents) only phrases.** It receives the engine's JSON and may not add any number, cause or recommendation that is not in it. If it fails, a fixed template is used.
3. **Safety rules are code, not text.** An indoor charcoal heater, or an unvented fuel-burning heater, ends the request with a warning (`planning_refused`). No operating instructions for such setups. No precise window-opening instructions. No "safe to breathe" claims.
4. **No prediction without validation.** If the model fails validation on held-out readings, the room shows "Prediction unavailable" and no range.
5. **Label honestly.** Modelled numbers are "estimates" with a range. Simulated test data is labelled "simulated". Fix effects that come from assumptions say so.
6. If the official event rules conflict with this document, **the rules win** (`https://www.wemakedevs.org/aws/rules`).

---

## 3. System overview

```mermaid
flowchart LR
    subgraph HOME["In the home"]
        S[Temperature sensor<br/>ESP32 + DHT22<br/>or manual log] -->|CSV / HTTPS POST| API
    end

    subgraph AWS["AWS (region ap-south-1, Mumbai)"]
        API[API Gateway HTTP API] --> LA[Lambda: api<br/>routes]
        LA --> DDB[(DynamoDB<br/>tp_homes · tp_readings · tp_results)]
        EB[EventBridge Scheduler<br/>every day 19:00 IST] --> LN[Lambda: nightly]
        LN --> DDB
        LN --> ENG
        LA --> ENG[engine/ package<br/>checks · safety · model ·<br/>validation · night sim · fixes]
        LN --> EXP[explainer/<br/>Strands Agents on Bedrock]
        LN --> SNS[Amazon SNS<br/>email alert]
    end

    OM[Open-Meteo API<br/>hourly forecast + past days] --> LA
    OM --> LN
    SNS --> CG[Caregiver inbox]
    AMP[AWS Amplify Hosting<br/>React dashboard] --> API
    CG -. opens .-> AMP
```

**Why this split:** the engine (`engine/`) is a pure Python package with no AWS code, so M1 can build and test it on a laptop with mock data while M2 builds the cloud around it and M3 builds the UI on mock JSON. They meet at the fixed JSON contract in `docs/CONTRACT.md`.

### The nightly run (what happens at 19:00 IST)

1. EventBridge Scheduler triggers `nightly` Lambda.
2. For each home: load home config + last 48 h of readings from DynamoDB.
3. Fetch Open-Meteo: outdoor history (`past_days=2`) for the learning window and tonight's hourly forecast.
4. Call `engine.run(EngineRequest) → Decision` (see contract).
5. Save the Decision to `tp_results`.
6. If `decision.alert.send` is true: explainer writes the message text from the Decision (template fallback), SNS publishes to the caregiver's email.
7. The caregiver opens the dashboard: room cards + "Why?" trace read the latest Decision.

---

## 4. The engine (summary — full math in `docs/ENGINE_SPEC.md`)

Room temperature follows a one-zone cooling model:

```
dT/dt = -k · (T - T_out(t)) + g · heater_on(t)
```

- `T`: room temperature (°C), `T_out(t)`: outdoor temperature (°C), `k`: cooling rate (per hour), `g`: heater warming rate (°C per hour, electric heaters only).
- **Fit** `k` (and `g` if heater-on periods exist) by grid search on simulated trajectories (numpy only).
- **Validate**: fit on the first 70 % of readings, predict the last 30 %, RMSE in °C. RMSE > 1.0 °C → `model_unavailable`.
- **Tonight**: step the model through tonight's forecast from the latest reading; range from the plausible `k` interval ± RMSE.
- **Fixes**: re-simulate with each permitted fix (move to another room uses that room's own learned model; curtains/draft strips scale `k` by a stated assumed factor); rank by °C gained per ₹100.

### Engine states (per room)

| State | Trigger | Caregiver sees |
|---|---|---|
| `planning_permitted` | Safe setup, enough data, validation passes | Room card with tonight's minimum, hour and top fixes |
| `insufficient_readings` | < 24 readings or < 2 h span | "Leave the sensor one more night" |
| `inconsistent_readings` | Impossible values, jumps, or > 5 % outliers | "Check the sensor: is it near the heater or a window?" |
| `model_unavailable` | Test RMSE > 1.0 °C or non-physical fit | "Prediction unavailable for this room" (no range) |
| `planning_refused` | Indoor charcoal heater, or unvented fuel-burning heater | Safety warning, no operating instructions |

Thresholds live in `engine/thermopulse_engine/config.py` and are starting values to tune.

---

## 5. Data contract (summary — full schemas in `docs/CONTRACT.md`)

| Object | Where | Owner |
|---|---|---|
| Reading CSV / JSON | sensor → `POST /readings` → `tp_readings` | M4 writes, M2 stores |
| Home config | `POST /homes` → `tp_homes` | M3 form, M2 stores |
| `EngineRequest` | backend → engine | M2 builds, M1 consumes |
| `Decision` | engine → `tp_results` → API → UI / alert | M1 produces, M2/M3/M4 consume |
| Mock data | `data-mock/` | generated by `scripts/make_mock_data.py` |

**Contract freeze:** Saturday 10:00 IST. After that, fields may be added (optional) but never renamed or removed.

---

## 6. Repository structure

```
thermopulse/
├── README.md                  ← this file (architecture)
├── WORKPLAN.md                ← who builds what, in what order, "done when"
├── docs/TEAM.md               ← each member's hour-by-hour plan, setup and hand-offs
├── LICENSE
├── .gitignore
├── docs/
│   ├── CONTRACT.md            ← all JSON schemas, API routes, DynamoDB keys (FROZEN Sat 10:00)
│   ├── ENGINE_SPEC.md         ← math, thresholds, safety rules, fix catalog
│   ├── EXTERNAL.md            ← accounts, services, datasets, hardware, setup steps
│   ├── decision.schema.json   ← JSON Schema for the Decision (contract test)
│   ├── AI_USE.md              ← every member logs the AI tools they used
│   ├── DEMO_SCRIPT.md         ← (M4) 3-minute video script
│   └── WRITEUP.md             ← (M4) submission writeup draft
├── engine/                    ← M1 · pure Python, no AWS imports
│   ├── README.md
│   ├── pyproject.toml
│   ├── thermopulse_engine/
│   │   ├── __init__.py        # run(request: dict) -> dict
│   │   ├── config.py          # thresholds, version
│   │   ├── checks.py          # data checks
│   │   ├── safety.py          # safety policy rules S1–S8
│   │   ├── model.py           # simulate(), fit()
│   │   ├── validate.py        # 70/30 split, RMSE
│   │   ├── night.py           # tonight's simulation + range
│   │   ├── fixes.py           # fix catalog + ranking
│   │   └── trace.py           # decision trace builder
│   └── tests/
├── backend/                   ← M2 · Lambda handlers
│   ├── README.md
│   ├── api/handler.py         # HTTP routes
│   ├── nightly/handler.py     # scheduled run
│   ├── common/ddb.py          # DynamoDB helpers (Decimal ↔ float)
│   ├── common/openmeteo.py    # forecast + past days client
│   └── requirements.txt
├── infra/
│   └── template.yaml          # AWS SAM: tables, functions, API, schedule, SNS
├── explainer/                 ← M4 · Strands Agents text + template fallback
│   ├── README.md
│   └── explainer.py           # explain(decision: dict) -> {"subject","body"}
├── web/                       ← M3 · React + Vite + TypeScript, Amplify Hosting
│   ├── README.md
│   └── src/ …
├── sensor/                    ← M4 · ESP32 firmware + CSV uploader
│   ├── README.md
│   ├── esp32_logger/esp32_logger.ino
│   └── upload_csv.py
├── data/                      ← M4 · real logs (CSV), labelled
│   └── README.md
├── data-mock/                 ← schema-valid fake data for day 1 (generated); see EXPECTED.md
└── scripts/
    └── make_mock_data.py
```

---

## 7. Build order

| Tier | Items | Done when |
|---|---|---|
| **A · Foundations** (Fri night) | Real sensor logging started · repo skeleton · mock data · AWS account + SAM hello-world · Vite app on mock JSON | All four can run their part locally |
| **B · Engine + cloud** (Sat morning) | Engine fit/validate/night/fixes on mock + real data · DynamoDB + API deployed | `POST /homes/{id}/run` returns a valid `Decision` |
| **C · End to end** (Sat afternoon) | Readings upload → run → UI · nightly schedule · SNS email | A real email alert arrives from a scheduled run |
| **D · Polish** (Sat evening) | Strands text · "Why?" trace · 3 demo homes · refusal paths | All 5 states reachable from the demo switcher |
| **E · Ship** (Sunday) | Feature freeze 12:00 · video · writeup · README · submit by 18:00 | Form submitted; video plays signed-out |

**Minimum to submit:** A + B + C with one real-data room.

**Fallback (Saturday 20:00):** if SNS/Strands are not working, the dashboard + `POST /run` + template alert text is enough; say so in the writeup.

---

## 8. Acceptance tests

| Test | Pass condition |
|---|---|
| Engine recovers known k | On mock data generated with k = 0.30 /h, fitted k within ±0.03 |
| Validation | Real-data room: test RMSE printed; ≤ 1.0 °C or state = `model_unavailable` |
| Safety | Angithi home → `planning_refused`, no fixes, warning text present |
| Inconsistent sensor | Sensor-near-heater mock → `inconsistent_readings` |
| Insufficient data | 10 readings → `insufficient_readings` |
| Contract | Every Decision validates against `docs/CONTRACT.md` (JSON Schema test) |
| No invented numbers | Grep: no hard-coded temperatures in `web/src` or `explainer/` templates |
| End to end | Scheduled run at a test time sends an email with the engine's numbers |
| Public | Amplify URL opens logged-out; repo public; video public/unlisted, plays signed-out |

---

## 9. Data sources and credits

| Data / service | Source | Role |
|---|---|---|
| Room temperature | Our own sensor log (ESP32 + DHT22), labelled with location and dates | Learning + validation (real data) |
| Outdoor temperature (history + forecast) | Open-Meteo forecast API (`past_days`, `hourly=temperature_2m`) | Model input + tonight's forecast |
| Backup indoor dataset | UCI SML2010 (indoor/outdoor temperature, 15-min, ~40 days) | Engine testing if our log fails |
| Cold-home threshold | WHO Housing and health guidelines (2018), 18 °C recommendation | "Cold" flag |
| Text generation | Strands Agents (AWS open source) on Amazon Bedrock | Phrasing only |

**AI use:** all AI coding tools used must be listed in the writeup (rule). Each member: note which tool you used.
