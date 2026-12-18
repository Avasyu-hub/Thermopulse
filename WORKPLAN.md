# THERMOPULSE — Work plan (who builds what, in what order)

> Written Friday 18 Dec 2026, 23:45 IST. **Deadline: Sunday 20 Dec, midnight IST. Our target: submit by Sunday 18:00.**
> Read sections 0–3 first (everyone), then your own section. Each task has its files, interfaces, exact numbers and a **"Done when"** check.
> If you use another AI agent (ChatGPT, Gemini, Cursor, Copilot…): give it this file, `README.md`, `docs/CONTRACT.md`, `docs/ENGINE_SPEC.md` (M1), `docs/EXTERNAL.md` and your folder's `README.md`. Each folder README ends with a ready-to-paste prompt.

---

## Team

| Code | Member | Role | Folder |
|---|---|---|---|
| **M1** | **Avasyu Roy** (team lead) | Engine lead | `engine/` |
| **M2** | **Dhruba** | Cloud / backend (AWS) | `backend/`, `infra/` |
| **M3** | **Aheli Jana** | Front end | `web/` |
| **M4** | **Sejal** | Data, sensor, AI text, submission | `sensor/`, `data/`, `explainer/`, `docs/` |

Hour-by-hour personal plans: `docs/TEAM.md`. Codes (M1–M4) are used below.

---

## 0. Rules for everyone (read first)

1. **Every number shown anywhere comes from the engine's `Decision`.** Never type a temperature, cost or time into HTML/JS, alert templates or the demo script. If not computed, show `—`.
2. **Git:**
   - Branch per member: `m1-engine`, `m2-cloud`, `m3-web`, `m4-data`. `git pull origin main` before you start and before every PR.
   - PR into `main`; one teammate glances at it. Small PRs, often.
   - **Commit from the first hour.** The rules disqualify a repo whose history does not match the event dates. No copying old projects.
   - Never edit another member's folder without telling them (owners in §3).
3. **One source of truth:** contract → `docs/CONTRACT.md`; math → `docs/ENGINE_SPEC.md`; engine code → `engine/` (others import it, never copy it).
4. **Contract freeze: Saturday 10:00 IST.** After that: add optional fields only, after telling everyone.
5. **Secrets never in git:** AWS keys, `TP_TOKEN`, email addresses → `.env` / Lambda env vars.
6. **Labels that must stay visible:** "Model estimate" beside every predicted temperature, the range, "Simulated data" on simulated homes, "Team estimate, not measured" on assumed fix effects, "Cannot detect carbon monoxide" in the About panel.
7. **AI tools:** keep a line in `docs/AI_USE.md` with the tool(s) you used and for what. The writeup must list them.

---

## 1. Timeline and checkpoints

| When (IST) | Milestone | Everyone must have |
|---|---|---|
| **Fri 23:45 → 02:00** | Tier A: foundations | M4 sensors logging · M1 engine skeleton on mock data · M2 AWS account + SAM hello-world · M3 Vite app showing mock Decision |
| **Sat 10:00** | **Checkpoint 1 + CONTRACT FREEZE** (15-min call, Avasyu runs it) | M1 fit + validate passing tests · M2 DynamoDB + API deployed with `/health`, `/homes`, `/readings` · M3 room cards + charts on mock data · M4 real CSV uploaded |
| **Sat 16:00** | **Checkpoint 2: end to end** | Real readings → `POST /run` → Decision in UI · nightly schedule + SNS email received once |
| **Sat 22:00** | Checkpoint 3: polish | Strands text · "Why?" trace · 3 demo homes · all 5 states reachable |
| **Sun 12:00** | **HARD FEATURE FREEZE** | Bug fixes and text only from here |
| **Sun 12:00 → 16:00** | Record video, write writeup, README | M4 leads, everyone reviews |
| **Sun 18:00** | **Submit** | Form submitted; video plays signed-out; repo public |
| Sun 23:59 | Official deadline | (buffer) |

### Dependency graph

```
A  M4 sensors logging (NOW) ───────────────────────────────┐
   M1 engine skeleton + simulate() + fit() on mock         │
   M2 AWS + SAM hello-world + DynamoDB tables              │
   M3 Vite app + room card on data-mock/decision_*.json    │
                                                           ▼
B  M1 validate + checks + safety + night + fixes  ◄── M4 real CSV (Sat 08:00)
   M2 /readings, /homes, Open-Meteo client, /run calling engine
   M3 charts (tonight, validation), setup form, Why? drawer
   M4 explainer (template first, then Strands), upload script
                                                           ▼
C  M2 nightly Lambda + EventBridge + SNS  ◄── M4 explainer
   M3 wire to real API (VITE_API_URL), Amplify deploy
                                                           ▼
D  Demo homes seeded (real, inconsistent-sensor, angithi, vent-unknown)
   Video, writeup, README
```

---

## 2. Decisions everyone builds on

### 2.1 Stack

| Part | Choice |
|---|---|
| Engine | Python 3.12, numpy only, pytest |
| Backend | AWS Lambda (Python 3.12) via AWS SAM, API Gateway HTTP API, DynamoDB, EventBridge Scheduler, SNS |
| AI text | Strands Agents on Amazon Bedrock, template fallback |
| Front end | React + Vite + TypeScript, Recharts, plain CSS; hosted on AWS Amplify |
| Sensor | ESP32 + DHT22, Arduino; CSV fallback |
| Region | ap-south-1 (Mumbai) |

### 2.2 Demo homes (seeded by M4 + M2, Sat evening)

| `home_id` | Data | Expected state | Purpose in video |
|---|---|---|---|
| `home_demo_real` | **Our real overnight log** (2 rooms), Kolkata coordinates | `planning_permitted` | Validation chart on real data; move-room fix |
| `home_demo_delhi` | Same learned rooms, **Delhi forecast** for tonight, labelled "room model from our real room, Delhi forecast" | `planning_permitted`, alert fires | The 3 AM cold-night story |
| `home_demo_sensor` | Simulated: sensor next to heater (jumps) | `inconsistent_readings` | Honesty |
| `home_demo_angithi` | Simulated: charcoal heater in bedroom | `planning_refused`, safety alert | Safety refusal |
| `home_demo_vent` | Simulated: gas heater, venting unknown | `blocked` | Asks before planning |

The Delhi home is honest only if labelled exactly as above on screen.

### 2.3 Where configuration lives

| Setting | Where |
|---|---|
| Engine thresholds | `engine/thermopulse_engine/config.py` |
| API URL | `web/.env.local` → `VITE_API_URL` (Amplify env var in production) |
| Secrets | Lambda env vars from SAM parameters: `TP_TOKEN`, `TP_BEDROCK_MODEL_ID`, `TP_BEDROCK_REGION`, `TP_AMPLIFY_URL`, `TP_SNS_TOPIC_ARN` |

---

## 3. Ownership

| Path | Owner | Others may |
|---|---|---|
| `engine/` | M1 | import only |
| `docs/ENGINE_SPEC.md` | M1 | comment |
| `backend/`, `infra/` | M2 | — |
| `docs/CONTRACT.md` | M1 + M2 jointly | propose changes before freeze |
| `web/` | M3 | — |
| `sensor/`, `data/`, `explainer/`, `docs/DEMO_SCRIPT.md`, `docs/WRITEUP.md`, `docs/AI_USE.md` | M4 | add their AI-use line |
| `README.md`, `WORKPLAN.md`, `docs/TEAM.md` | Avasyu (team lead) | PR small fixes |

---

## 4. M1 — Avasyu — Engine lead (`engine/`)

Full math: `docs/ENGINE_SPEC.md`. Brief + agent prompt: `engine/README.md`.

| ID | Task | Files | Done when |
|---|---|---|---|
| M1.1 | Package skeleton: `pyproject.toml`, `config.py` with all §1 defaults, `run()` returning a valid empty Decision | `engine/` | `pip install -e engine` works; `run()` on `data-mock/request_home_demo_real.json` returns JSON with all top-level keys |
| M1.2 | `simulate()` exact step, vectorised over k, g | `model.py` | `test_simulate_exact` passes |
| M1.3 | `fit()` grid search + `k_range` + rejection rules | `model.py` | `test_fit_recovers_k` and `_g` pass on `data-mock/` |
| M1.4 | Data checks C1–C5 | `checks.py` | `test_checks` passes; `request_home_demo_sensor.json` → `inconsistent_readings` |
| M1.5 | Validation 70/30 + RMSE + outlier check + validation series | `validate.py` | real CSV → RMSE printed; random walk → `model_unavailable` |
| M1.6 | Safety S1–S8 with fixed warning texts | `safety.py` | `test_safety_*` and `test_s6_no_sealing` pass |
| M1.7 | Tonight simulation + range + `below_alert_from` | `night.py` | Delhi request → `min_c`, `min_ts`, band arrays same length as `ts` |
| M1.8 | Fix catalogue + ranking (move room uses other room's model) | `fixes.py` | `test_move_room` passes |
| M1.9 | Alert + trace assembly | `__init__.py`, `trace.py` | every mock request → Decision validates against `docs/decision.schema.json` |
| M1.10 | Run on real data (M4's CSV, Sat ~08:00) and on SML2010 backup; tune thresholds only if justified; write results in `engine/RESULTS.md` | `engine/RESULTS.md` | real-room RMSE and k reported with plot PNG in `docs/img/` |
| M1.11 | Hand-off: tag `engine-v0.1.0`; tell M2 | — | M2's Lambda imports it and `/run` works |

**Priority if short on time:** M1.1–M1.3, M1.5, M1.6, M1.7 are P0. M1.8 (fixes) P0 but can start with only `move_to` + `heavy_curtain`. Outlier check P1.

---

## 5. M2 — Dhruba — Cloud / backend (`backend/`, `infra/`)

Brief + agent prompt: `backend/README.md`.

| ID | Task | Files | Done when |
|---|---|---|---|
| M2.1 | AWS account, IAM users for team, budget alarm, region ap-south-1 (`docs/EXTERNAL.md` §1) | — | teammates can log in |
| M2.2 | SAM template: 3 DynamoDB tables, `api` Lambda, HTTP API with CORS, `GET /health` | `infra/template.yaml`, `backend/api/handler.py` | `curl $API/health` → `{"ok": true}` from AWS |
| M2.3 | DynamoDB helpers (Decimal ↔ float), `POST/GET /homes`, `POST /readings` (batch write, ≤ 2,000), `GET /homes/{id}/readings` | `backend/common/ddb.py`, `api/handler.py` | `sensor/upload_csv.py` stores M4's CSV; GET returns it |
| M2.4 | Open-Meteo client (`past_days=2`, `forecast_days=2`, add `+05:30`), with a 1-retry and clear error | `backend/common/openmeteo.py` | unit test with a saved response in `backend/tests/fixtures/` |
| M2.5 | `POST /homes/{id}/run`: build `EngineRequest` (48 h readings, night 19:00→08:00 local), call `engine.run`, store in `tp_results`, return Decision (+ `message` if `explain`) | `api/handler.py` | real home → valid Decision in < 10 s |
| M2.6 | `GET /homes/{id}/latest` | `api/handler.py` | M3 reads it |
| M2.7 | SNS topic + email subscription with filter policy; `nightly` Lambda; EventBridge Scheduler 19:00 Asia/Kolkata + one-off test schedule | `infra/template.yaml`, `backend/nightly/handler.py` | email arrives from a scheduled run with engine numbers |
| M2.8 | Package explainer (M4) in both Lambdas; IAM `bedrock:InvokeModel` | template | `/run` with `explain: true` returns `generated_by: "strands"` |
| M2.9 | Seed demo homes (§2.2) with M4 | `scripts/seed_demo.py` | all 5 homes return their expected state |
| M2.10 | CloudWatch log lines that look good on video (`run home=… state=… min_c=…`) | handlers | readable in the video |

**Priority:** M2.2–M2.5 P0 by Sat 14:00; M2.7 P0 by Sat 18:00.

---

## 6. M3 — Aheli — Front end (`web/`)

Brief + agent prompt: `web/README.md`.

| ID | Task | Done when |
|---|---|---|
| M3.1 | Vite + React + TS app; `src/api.ts` that reads **either** `data-mock/*.json` (env `VITE_USE_MOCK=1`) or the real API | runs on `localhost:5173` with mock |
| M3.2 | Home switcher (dropdown of `/homes`) + data label badge ("Real data" / "Simulated") | all 5 demo homes listed |
| M3.3 | **Room card** per room, by state (5 variants, wording in `web/README.md`) | each mock Decision renders the right variant |
| M3.4 | Tonight chart: predicted line + band, alert level line, 18 °C line, min point labelled | matches mock numbers exactly |
| M3.5 | Validation chart: measured vs predicted on held-out readings, RMSE in the title | shows on real-data home |
| M3.6 | Fixes list on the card: label, cost ₹, predicted min, gain, "measured/estimated" tag | sorted as received (do not re-sort) |
| M3.7 | "Why?" drawer: trace (readings used, thresholds, rules fired, fixes rejected, limitations), safety warnings verbatim | opens from every card |
| M3.8 | Setup form → `POST /homes` (rooms, heater type, vented, sleeper, budget, alert level, email) | creates a home in DynamoDB |
| M3.9 | "Run now" button → `POST /run` with `explain: true`; show message preview | works on deployed API |
| M3.10 | About panel: what it does, limits, "Cannot detect carbon monoxide", data sources, AI use | present |
| M3.11 | Amplify Hosting from GitHub (app root `web/`, env `VITE_API_URL`) | public URL opens logged-out on a phone |

**Priority:** M3.1–M3.5, M3.7, M3.11 P0. Setup form can be minimal.

---

## 7. M4 — Sejal — Data, sensor, AI text, submission (`sensor/`, `data/`, `explainer/`, `docs/`)

Brief + agent prompt: `sensor/README.md`, `explainer/README.md`.

| ID | Task | Done when |
|---|---|---|
| M4.1 | **TONIGHT:** start logging ≥ 2 rooms every 5 min (ESP32 sketch or manual), calibration protocol (`docs/EXTERNAL.md` §6) | data until ~08:00 Sat |
| M4.2 | Convert to contract CSV, write `data/README.md` (location, dates, sensor, placement, heater on/off times) | `data/real/home_demo_real.csv` committed Sat 09:00 |
| M4.3 | `sensor/upload_csv.py` → `POST /readings` | M2's GET returns the rows |
| M4.4 | Run `scripts/make_mock_data.py`; check simulated homes cover all states | M1 tests use them |
| M4.5 | Explainer: template first (`explain()` returns subject/body from `alert.facts` only), then Strands + number post-check | `explainer/tests` pass; template works without AWS |
| M4.6 | Sources: Indian cold-wave figure, CO/charcoal guidance, any source for fix percentages | links in `docs/WRITEUP.md` |
| M4.7 | `docs/DEMO_SCRIPT.md` (3 min, shot list, who records what) | team agrees Sat 22:00 |
| M4.8 | `docs/WRITEUP.md`: problem, who it's for, what we built, where AWS fits, limits, AI tools used | final Sun 15:00 |
| M4.9 | Record + edit video (< 3:00), upload YouTube unlisted, test in signed-out browser | link works |
| M4.10 | Submit the form (one per team) | confirmation received |

---

## 8. Submission checklist (Sejal owns, everyone checks)

- [ ] Repo public; README explains setup + architecture; history starts 17 Dec or later.
- [ ] Every member checked in + student-verified on AWS Builder Center.
- [ ] Video < 3:00, YouTube public/unlisted, plays in a signed-out browser, shows AWS (EventBridge, Lambda logs, DynamoDB, SNS email, Amplify URL).
- [ ] Writeup: problem, build, where AWS fits, limitations, **AI tools used**.
- [ ] No secrets in git (`git log -p | grep -i "aws_secret\|tp_token"` returns nothing).
- [ ] Simulated data labelled on screen.
- [ ] Submitted before Sun 18:00.

---

## 9. If things go wrong

| Problem | Fallback |
|---|---|
| Real log failed overnight | Log Saturday daytime 6 h in two rooms (still real); use SML2010 for the validation chart, labelled |
| numpy won't build for Lambda | `sam build --use-container`, or use the AWS-managed pandas/numpy layer for Python 3.12 in ap-south-1 |
| Bedrock access not granted | template text only (already built) — say so in writeup |
| SNS email not arriving | check spam + subscription confirmed; worst case show `/run` message preview in UI |
| Amplify build fails | `npm run build` locally and upload `dist/` to Amplify manual deploy |
| Engine RMSE > 1 °C on real data | that is a valid result: show `model_unavailable` honestly, then show the second room or a daytime log |
