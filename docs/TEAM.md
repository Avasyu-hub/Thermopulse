# THERMOPULSE — Team plan (hour by hour)

> Deadline: **Sunday 20 Dec 2026, midnight IST**. Team target: **submit by Sunday 18:00**.
> Detailed tasks with "done when" checks are in `WORKPLAN.md`; this file says **who does what, when, and who hands what to whom**.

| Code | Member | Role | Main folder | Backup for |
|---|---|---|---|---|
| **M1** | **Avasyu Roy** (team lead) | Engine lead: physics model, validation, safety rules, fixes | `engine/` | Sejal's ESP32 logging; final review of everything |
| **M2** | **Dhruba** | Cloud / backend: AWS account, SAM, Lambda, DynamoDB, API, schedule, SNS | `backend/`, `infra/` | Amplify deploy if Aheli is stuck |
| **M3** | **Aheli Jana** | Front end: React dashboard on Amplify | `web/` | Video screen recordings of the app |
| **M4** | **Sejal** | Real data + sensor, Strands explainer, writeup, video, submission | `sensor/`, `data/`, `explainer/`, `docs/` | Demo-home seeding with Dhruba |

---

## 1. Everyone — tonight (before sleeping)

- [ ] Check in to Winter Hacks on WeMakeDevs with your own account.
- [ ] AWS Builder Center: create profile + **student verification** (SheerID, ~2 min). Mandatory for every member.
- [ ] Join Discord `discord.gg/wemakedevs` and our team chat.
- [ ] GitHub: Avasyu adds you as collaborator on `Avasyu-hub/thermopulse`; accept the invite; `git clone`.
- [ ] Create your branch: `m1-engine` (Avasyu), `m2-cloud` (Dhruba), `m3-web` (Aheli), `m4-data` (Sejal).
- [ ] Read `README.md` → `WORKPLAN.md` → `docs/CONTRACT.md` → your folder's `README.md`.
- [ ] If you use an AI agent: give it those files + your folder README, then paste the prompt at the end of your folder README.
- [ ] Add your line to `docs/AI_USE.md` (tool + what for) during the build.
- [ ] Make one small commit tonight so the history clearly starts during the event.

---

## 2. Avasyu (M1, team lead) — Engine

**Setup:** Python 3.12, `pip install -e engine pytest jsonschema numpy`, run `python scripts/make_mock_data.py`.

| When (IST) | Do | Done when |
|---|---|---|
| Fri 23:50–00:15 | Push this kit to `main`; add collaborators; post the team table in chat | everyone can clone |
| Fri 00:15–02:00 | M1.1 skeleton, M1.2 `simulate()`, M1.3 `fit()` on `data-mock/request_home_demo_real.json` | fitted k within ±0.03 of 0.22 |
| Sat 08:00–10:00 | M1.4 checks, M1.5 validation; run on Sejal's real CSV as soon as it lands | real-room RMSE printed |
| **Sat 10:00** | **Run Checkpoint 1 call (15 min)**; freeze the contract | everyone confirms their status |
| Sat 10:00–13:00 | M1.6 safety (S1–S8, exact warning texts), M1.7 tonight simulation | angithi → refused; Delhi → min + hour |
| Sat 13:00–14:00 | M1.8 fixes, M1.9 alert + trace; schema test green; tag `engine-v0.1.0` | **hand-off to Dhruba** |
| Sat 14:00–16:00 | Help Dhruba get the engine running inside Lambda (`/run`) | Decision comes back from AWS |
| **Sat 16:00** | **Checkpoint 2 call** (end to end) | real readings → UI |
| Sat 16:00–20:00 | M1.10 `engine/RESULTS.md` + validation plot PNG for the video; tune thresholds only with a reason | results written |
| Sat 20:00–22:00 | Review Sejal's explainer post-check; review Aheli's wording (no "safe", "model estimate" labels) | reviewed |
| Sun 09:00–12:00 | Bug fixes only; final review of README | **feature freeze 12:00** |
| Sun 12:00–17:00 | Review video cut + writeup; check submission checklist | approved |

**Hands to:** Dhruba → engine package (tag); Aheli/Sejal → real `decision_*.json` replacing mocks.
**Needs from:** Sejal → real CSV by Sat 08:00–09:00; Dhruba → working Lambda to test in.

---

## 3. Dhruba (M2) — Cloud / backend

**Setup:** AWS CLI v2, SAM CLI, Python 3.12, (Docker if `sam build --use-container` is needed). Region **ap-south-1**.

| When (IST) | Do | Done when |
|---|---|---|
| Fri 23:50–00:30 | M2.1 AWS account; IAM users for Avasyu, Aheli, Sejal; budget alarm $20; send each their login privately (never in git/chat history) | teammates can log in |
| Fri 00:30–02:00 | M2.2 SAM template with 3 DynamoDB tables + `api` Lambda + `GET /health`; `sam deploy --guided` | `curl $API/health` works; **post the API URL + `TP_TOKEN` privately to the team** |
| Sat 08:00–11:00 | M2.3 `/homes`, `/readings` (+ Decimal helpers); M2.4 Open-Meteo client with saved test response | Sejal's CSV uploads and reads back |
| Sat 11:00–14:00 | M2.5 `/run` with an engine stub (`data-mock/decision_home_demo_real.json`), M2.6 `/latest` | Aheli's UI reads from AWS |
| Sat 14:00–16:00 | Swap stub for Avasyu's real engine (tag `engine-v0.1.0`) | real Decision from AWS in < 10 s |
| Sat 16:00–19:00 | M2.7 SNS topic + email subscription (team email, confirm it) + `nightly` Lambda + EventBridge Scheduler 19:00 Asia/Kolkata + a one-off test schedule | **an alert email arrives from a scheduled run** |
| Sat 19:00–21:00 | M2.8 package Sejal's explainer + Bedrock permission; M2.9 seed the 5 demo homes with Sejal | all 5 homes return expected states |
| Sat 21:00–22:00 | M2.10 clean CloudWatch log line; give Aheli the CORS fix for the Amplify URL | logs readable on video |
| Sun 09:00–12:00 | Fix bugs; set the demo-day one-off schedule for recording | **feature freeze 12:00** |
| Sun 12:00–15:00 | Record AWS screens for the video (EventBridge, Lambda logs, DynamoDB item, SNS email) | clips handed to Sejal |

**Hands to:** Aheli → API URL + token; Sejal → `/readings` endpoint for upload; everyone → AWS logins.
**Needs from:** Avasyu → engine tag; Sejal → explainer module + real CSV; Aheli → Amplify URL for CORS and alert link.

---

## 4. Aheli (M3) — Front end

**Setup:** Node 20, `npm create vite@latest web -- --template react-ts`, `npm i recharts`. Copy `data-mock/*.json` to `web/public/mock/`. `.env.local`: `VITE_USE_MOCK=1`.

| When (IST) | Do | Done when |
|---|---|---|
| Fri 23:50–02:00 | M3.1 app + `api.ts` mock mode + `types.ts` from the contract; M3.2 home switcher + data label badge | 5 demo homes listed from mock |
| Sat 08:00–10:00 | M3.3 room card, all 5 states with the exact wording in `web/README.md` | each mock home shows the right card |
| **Sat 10:00** | Checkpoint 1 | show the cards on a screen share |
| Sat 10:00–13:00 | M3.4 tonight chart (band, alert line, 18 °C line, min point), M3.5 validation chart, M3.6 fix list | charts match the JSON exactly |
| Sat 13:00–15:00 | M3.7 "Why?" drawer, safety panel (warnings verbatim), CO-alarm banner | opens on every card |
| Sat 15:00–16:00 | Switch to real API (`VITE_USE_MOCK=0`, `VITE_API_URL` from Dhruba) | **Checkpoint 2: real data in the UI** |
| Sat 16:00–19:00 | M3.11 Amplify Hosting from GitHub (app root `web/`); send Dhruba the URL | public URL opens on a phone, logged out |
| Sat 19:00–22:00 | M3.8 setup form (minimal), M3.9 "Run now" + message preview, M3.10 About panel (limits, "Cannot detect carbon monoxide", sources, AI use) | all present |
| Sun 09:00–12:00 | Mobile layout, loading/error states, wording pass with Avasyu | **feature freeze 12:00** |
| Sun 12:00–15:00 | Screen-record the app scenes from `docs/DEMO_SCRIPT.md` at 1080p | clips handed to Sejal |

**Rules:** display only fields from the Decision (1 decimal); never write "safe"; label predictions "model estimate"; show "Simulated" on simulated homes.
**Hands to:** Dhruba → Amplify URL; Sejal → app screen recordings.
**Needs from:** Dhruba → API URL + token; Avasyu → real Decisions.

---

## 5. Sejal (M4) — Data, sensor, AI text, submission

**Setup:** Python 3.12 (`pip install requests pyserial`), Arduino IDE 2 + ESP32 board + Adafruit DHT library (if hardware). If you have no ESP32/DHT22, Avasyu runs the ESP32 log and you run a **manual** log in parallel (thermometer, every 15 min ≥ 6 h).

| When (IST) | Do | Done when |
|---|---|---|
| **Fri 23:50–00:30** | **M4.1 start logging now**: 2 rooms, every 5 min, placement + calibration protocol in `docs/EXTERNAL.md` §6 (electric heater only, note on/off times). Laptop must not sleep. | both rooms logging |
| Fri 00:30–01:30 | M4.4 run `scripts/make_mock_data.py`; read `data-mock/EXPECTED.md`; start `explainer/` **template** path | template message for Delhi mock |
| Sat 07:30–09:00 | Stop logging; M4.2 merge to contract CSV, add heater rows, fill `data/README.md` log sheet; commit `data/real/home_demo_real.csv`; send to Avasyu | **real CSV on `main` by 09:00** |
| **Sat 10:00** | Checkpoint 1 | real data in repo |
| Sat 10:00–13:00 | M4.3 `sensor/upload_csv.py` (test against Dhruba's API); M4.5 explainer: Strands Agents + number post-check + tests; request Bedrock model access with Dhruba | `explain()` returns `generated_by: "strands"` locally |
| Sat 13:00–16:00 | M4.6 sources: one Indian cold-wave figure, CO/charcoal safety guidance, any source for fix percentages → `docs/WRITEUP.md` | links opened and cited |
| Sat 16:00–20:00 | Hand explainer to Dhruba; M2.9 seed demo homes with Dhruba (real, Delhi, sensor, angithi, vent) | all 5 states reachable |
| Sat 20:00–22:00 | M4.7 finalise `docs/DEMO_SCRIPT.md`; agree shot list with the team | **Checkpoint 3 (22:00)** |
| Sun 09:00–12:00 | M4.8 writeup draft complete; collect AI-use lines from everyone | **feature freeze 12:00** |
| Sun 12:00–16:00 | M4.9 record voice-over, edit clips from Aheli + Dhruba (< 3:00), upload YouTube **unlisted**, test in a signed-out browser | link works |
| Sun 16:00–18:00 | Final checklist (`WORKPLAN.md` §8) with Avasyu; M4.10 **submit the form** (one per team) | confirmation received |

**Hands to:** Avasyu → real CSV; Dhruba → explainer module, seed data; everyone → final writeup + video link.
**Needs from:** Dhruba → API URL/token for upload, Bedrock access; Aheli + Dhruba → screen recordings; everyone → AI-use lines.

---

## 6. Hand-off matrix

| From → To | What | By when |
|---|---|---|
| Sejal → Avasyu | Real CSV (`data/real/home_demo_real.csv`) | Sat 09:00 |
| Dhruba → All | AWS logins (private), API URL + `TP_TOKEN` (private) | Sat 02:00 / Sat 11:00 |
| Avasyu → Dhruba | `engine-v0.1.0` tag | Sat 14:00 |
| Sejal → Dhruba | `explainer/` module | Sat 16:00 |
| Aheli → Dhruba | Amplify URL (CORS + alert link) | Sat 19:00 |
| Dhruba + Sejal → All | 5 seeded demo homes | Sat 21:00 |
| Aheli, Dhruba → Sejal | Screen recordings | Sun 15:00 |
| All → Sejal | AI-use lines, writeup review | Sun 15:00 |
| Sejal → Organisers | Submission form | **Sun 18:00** |

## 7. Calls

| Time | Call | Lead | Agenda |
|---|---|---|---|
| Sat 10:00 | Checkpoint 1 + contract freeze | Avasyu | status per person, blockers, freeze |
| Sat 16:00 | Checkpoint 2: end to end | Dhruba | real readings → UI → email |
| Sat 22:00 | Checkpoint 3: polish + video plan | Sejal | demo homes, shot list |
| Sun 12:00 | Feature freeze | Avasyu | what ships, what is cut |
| Sun 17:00 | Final check before submit | Sejal | checklist §8 |

If someone is stuck for more than 45 minutes: post in the team chat with what you tried. The backup person (table at the top) steps in.
