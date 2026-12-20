# THERMOPULSE — cold-night alerts for caregivers

**Which room will get dangerously cold tonight, when, and what's the cheapest thing that helps?**

🔗 **Live app:** https://thermopulse.amplify.app
🎬 **Demo video (under 3 min):** https://youtu.be/0B61_wRd4Zo
🏁 Built for **Winter Hacks 2026** (WeMakeDevs × AWS, Bharat Builds Tour)

---

## The problem

In an Indian winter, an elderly parent can spend the whole night in a room that is dangerously cold, while their son or daughter lives in another city and has no idea. Most homes have no central heating and poor insulation, and the WHO recommends at least **18 °C** indoors. Families also have no simple, trustworthy advice on what they can do *tonight* that is cheap and safe.

**Who it's for:** caregivers looking after an elderly or vulnerable person from a distance, and the person at home.

## What it does

Every evening at **7 PM IST**, THERMOPULSE:

1. **Learns each room.** It fits a cooling model to the room's own temperature readings
   `dT/dt = −k·(T − T_out) + g·heater`
2. **Checks itself.** It hides the last 30% of the readings and predicts them. It only shows a forecast if the error (RMSE) is **under 1 °C**.
3. **Predicts tonight.** It runs the model against tonight's outdoor forecast (Open-Meteo) to estimate each room's lowest temperature and when it happens, with a range. Every prediction is labelled a *model estimate*.
4. **Tests fixes, it doesn't guess.** Each fix (sleep in the inner room, run the heater longer, a plastic sheet on the window, a draft stopper) is **re-simulated** and ranked by **°C gained per ₹**. Free options come first, and assumed effects are marked *"Team estimate"*.
5. **Applies safety rules written in code.**
   - Charcoal *angithi* used indoors → **refuses** heating advice and warns about carbon monoxide
   - Gas heater with unknown venting → **asks first**
   - Sensor placed next to a heater → says **"check the sensor"** instead of making a bad prediction
   - States plainly that it **cannot detect carbon monoxide**
6. **Alerts the caregiver.** It sends a plain-language email, e.g. *"Bedroom may fall below 16 °C from about 03:50 — best option: sleep in the inner room (free)."*

The dashboard's **"How the engine decided"** panel and full trace show the readings used, the learned cooling rate, the rules applied, and the engine's limits. No number on screen is hard-coded: every figure comes from the engine. The alert text comes from a deterministic template that may only use numbers present in the engine's output. An optional Strands Agents / Bedrock phrasing path exists in [`explainer/`](explainer/) but is not enabled in the deployed stack.

## Architecture: AWS, ap-south-1 (Mumbai)

```
Sensor / CSV ──► API Gateway ──► Lambda (thermopulse-api) ──► DynamoDB
                                                              ▲
EventBridge Scheduler (19:00 IST) ──► Lambda (thermopulse-nightly)
                                        ├─ Open-Meteo forecast
                                        ├─ THERMOPULSE engine (Python + numpy)
                                        ├─ results ──► DynamoDB
                                        └─ alert   ──► Amazon SNS ──► caregiver email
Caregiver dashboard (React + TypeScript) on AWS Amplify Hosting ──► API Gateway
```

| Service | Role |
|---|---|
| **Amazon API Gateway** (HTTP API) | 8 routes: `GET /health`, `POST /homes`, `GET /homes`, `GET /homes/{id}`, `POST /readings`, `GET /homes/{id}/readings`, `POST /homes/{id}/run`, `GET /homes/{id}/latest`. Writes need a token. |
| **AWS Lambda** (Python 3.12) | `thermopulse-api` handles the API and on-demand runs; `thermopulse-nightly` runs the evening job |
| **Amazon DynamoDB** | `tp_homes`, `tp_readings` (time series), `tp_results` (predictions, fixes, trace) |
| **Amazon EventBridge Scheduler** | `cron(0 19 * * ? *)` in the Asia/Kolkata time zone |
| **Amazon SNS** | Email alerts to caregivers |
| **AWS Amplify Hosting** | Dashboard at thermopulse.amplify.app |
| **AWS SAM** | Whole stack as code: [`infra/template.yaml`](infra/template.yaml) |
| **IAM / CloudWatch Logs** | Least-privilege roles; logs for the nightly runs |

## Honest note on data

We had no sensor hardware during the hackathon, so the **demo homes use simulated readings**, and the dashboard labels them *"Simulated"*. The pipeline accepts real readings through `POST /readings` or a CSV upload ([`sensor/`](sensor/)). Connecting a low-cost sensor (e.g. ESP32 + DHT22) is the next step. External data used for checking is listed in [`docs/EXTERNAL.md`](docs/EXTERNAL.md).

## Repository layout

| Folder | What's inside |
|---|---|
| [`engine/`](engine/) | Cooling-model fit, validation, data checks (C1–C5), safety rules (S1–S8), night simulation, fix ranking, trace |
| [`explainer/`](explainer/) | Turns engine output into plain-language alert text |
| [`backend/`](backend/) | Lambda handlers (`api/`, `nightly/`) and shared code |
| [`infra/`](infra/) | AWS SAM template |
| [`web/`](web/) | React + Vite + TypeScript + Recharts dashboard |
| [`sensor/`](sensor/) | CSV upload and log-merging tools |
| [`scripts/`](scripts/) | Local API (SQLite), mock data, demo seeding |
| [`data-mock/`](data-mock/) | Demo home fixtures |
| [`docs/`](docs/) | Engine spec, API contract, write-up, demo script, team, AI use, original plan |

## Tests

**77 automated tests pass:** engine 57, explainer 12, backend 8 (plus 2 that are skipped without AWS).

```bash
cd engine    && python -m pytest -q
cd explainer && python -m pytest -q
cd backend   && python -m pytest -q
```

## Run locally

```bash
pip install numpy
python scripts/local_api.py            # local API on :8000 (SQLite)

cd web
# web/.env.local  (never commit this file)
#   VITE_USE_MOCK=false
#   VITE_API_URL=http://127.0.0.1:8000
#   VITE_TP_TOKEN=<local token>
npm install && npm run dev
```

Deploy to AWS: `sam build && sam deploy --guided` from `infra/`.

## Team

| Member | Role |
|---|---|
| **Avasyu Roy** | Team lead · engine · front end |
| **Dhruba Roy** | AWS cloud: SAM, Lambda, DynamoDB, Scheduler, SNS, Amplify |
| **Aheli Jana** | Dashboard design: illustrated room cutaway |
| **Sejal Panigrahi** | Explainer, data tools, docs, demo video, submission |

The original weekend plan is kept in [`docs/PLANNING.md`](docs/PLANNING.md).

## License

See [LICENSE](LICENSE).
