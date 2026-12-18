# THERMOPULSE — External services, datasets, hardware and setup

Everything the team needs from outside the repo, with setup steps. Owners in brackets.

---

## 0. Event checklist (everyone, tonight)

- [ ] Check in to Winter Hacks on the WeMakeDevs site (each member, own account).
- [ ] AWS Builder Center profile + **student verification** (mandatory, ~2 min, via SheerID). Can be done after submitting, but do it now.
- [ ] Join Discord (`discord.gg/wemakedevs`) for support.
- [ ] Each member: note which AI coding tools you use. The writeup must list them.

---

## 1. AWS account [Dhruba (M2) sets up, everyone uses]

| Item | Setting |
|---|---|
| Account | One team account (owner: Dhruba; Avasyu has admin access as backup). New accounts get up to **$200** free credits; more can be requested through the organisers' credits form. |
| Region | **ap-south-1 (Mumbai)** for everything except Bedrock if the chosen model is not offered there (see §4). |
| Access for teammates | IAM → Users → one user per member, console access + access keys, policy `AdministratorAccess` (hackathon only; delete after). Turn on MFA for the root user. |
| Budget alarm | Billing → Budgets → monthly budget $20, email alert at 80 %. |
| Never commit | access keys, `TP_TOKEN`, emails. Use `.env` (git-ignored) and Lambda environment variables. |

### Tools to install (each member who deploys or tests)

| Tool | Version | Who |
|---|---|---|
| Git | any | all |
| Python | 3.12 | M1, M2, M4 |
| AWS CLI v2 | latest | M2 (M4 for explainer tests) |
| AWS SAM CLI | latest | M2 |
| Node.js | 20 LTS | M3 |
| Arduino IDE 2 + ESP32 board package (Espressif) + "DHT sensor library" (Adafruit) | latest | M4 |
| Docker (optional) | latest | M2, only if `sam build --use-container` is needed for numpy wheels |

Configure: `aws configure` → your user's keys, region `ap-south-1`, output `json`.

---

## 2. AWS services used

| Service | What for | Owner | Notes |
|---|---|---|---|
| **AWS Lambda** (Python 3.12) | `api` (HTTP routes) and `nightly` (scheduled run) | M2 | Package `engine/` + `explainer/` with the function. numpy via `requirements.txt` (SAM builds it). Memory 512 MB, timeout 60 s. |
| **Amazon API Gateway** (HTTP API) | Public REST endpoint for the dashboard and the sensor | M2 | CORS for Amplify domain + `http://localhost:5173`. |
| **Amazon DynamoDB** | `tp_homes`, `tp_readings`, `tp_results` | M2 | On-demand. Keys in `docs/CONTRACT.md` §3. |
| **Amazon EventBridge Scheduler** | Nightly run at 19:00 IST | M2 | Cron `cron(0 19 * * ? *)` with timezone `Asia/Kolkata`. For the demo, add a one-off schedule a few minutes ahead. |
| **Amazon SNS** | Email alert to the caregiver | M2 | Topic `thermopulse-alerts`, email subscription (must confirm), filter policy on `home_id`. **Email only**: SMS to Indian numbers requires TRAI DLT sender registration. |
| **Strands Agents** (AWS open-source SDK) + **Amazon Bedrock** | Plain-language alert text from the Decision | M4 | See §4. |
| **AWS Amplify Hosting** | Hosts the React dashboard from GitHub | M3 | Monorepo app root `web/`, env var `VITE_API_URL`. |
| **AWS SAM** (open source) | Infrastructure as code: `infra/template.yaml` | M2 | `sam build && sam deploy --guided` |
| Amazon CloudWatch Logs | Lambda logs, shown in the demo video | M2 | automatic |

Show every one of these on screen in the video (rule: AWS must be visible in the demo, not just named in the writeup).

---

## 3. Open-Meteo weather API [M2]

- Endpoint: `https://api.open-meteo.com/v1/forecast`
- No API key needed for non-commercial use (keys are only for commercial use).
- One call gives both what we need:

```
https://api.open-meteo.com/v1/forecast?latitude=22.5726&longitude=88.3639&hourly=temperature_2m&timezone=Asia%2FKolkata&past_days=2&forecast_days=2
```

- `past_days=2` → outdoor temperature during the sensor's learning night (`outdoor_history`).
- `forecast_days=2` → tonight's hourly forecast (`forecast`).
- Response: `hourly.time[]` (local time strings, no offset; add `+05:30`) and `hourly.temperature_2m[]`.
- Cache per home per run; call once per home per night.
- Demo coordinates: Kolkata (our real room) `22.5726, 88.3639`; Delhi (cold-wave story) `28.6139, 77.2090`.

---

## 4. Strands Agents + Amazon Bedrock [M4]

1. Bedrock console (region of your choice) → **Model access** → request access to one small, cheap text model (e.g. an Amazon Nova Lite/Micro or a Claude Haiku model). Check which models are offered in `ap-south-1`; if the one you want is not, call Bedrock in `us-east-1` from the Lambda (cross-region call is fine for text).
2. `pip install strands-agents` (add to `backend/requirements.txt`).
3. In `explainer/explainer.py`:

```python
from strands import Agent
from strands.models import BedrockModel

model = BedrockModel(model_id=os.environ["TP_BEDROCK_MODEL_ID"], region_name=os.environ.get("TP_BEDROCK_REGION", "us-east-1"))
agent = Agent(model=model, system_prompt=SYSTEM_PROMPT)
```

4. Lambda role needs `bedrock:InvokeModel` (and `bedrock:InvokeModelWithResponseStream`) on that model.
5. Always keep the **template fallback** (no Bedrock → still a correct message).
6. Verify the exact Strands import paths and model IDs against the current Strands docs before coding (SDK versions move).

---

## 5. Datasets

| Dataset | Use | Owner | Access |
|---|---|---|---|
| **Our own sensor log** (primary) | Learning, validation chart, demo | M4 | `data/real/*.csv`, schema in `docs/CONTRACT.md` §1a. Record location, dates, sensor model, room description in `data/README.md`. |
| **Mock data** | Day-1 development for everyone; refusal test cases | M1/M4 | `python scripts/make_mock_data.py` → `data-mock/` (labelled `simulated`) |
| **UCI SML2010** (backup) | Engine testing on real third-party data if our log fails | M1 | UCI ML Repository, dataset id 274: ~40 days, 15-min indoor temperatures (dining room, room) and a weather-forecast temperature column usable as T_out. `pip install ucimlrepo` → `fetch_ucirepo(id=274)`. Credit it if used. Times are UTC; house is in Spain. |
| WHO Housing and health guidelines (2018) | 18 °C cold-home threshold | M4 | https://www.ncbi.nlm.nih.gov/books/NBK535294/ |
| Indian cold-wave health figure | Writeup "why it matters" | M4 | Open question: find one reliable source (IMD, NDMA or a peer-reviewed paper); cite only what you have opened. |
| CO / charcoal-heater safety guidance | Wording of warnings | M4 | Check a public-health source (e.g. CDC carbon monoxide pages) and cite it in the writeup. |

---

## 6. Hardware [M4]

**Goal: one real overnight log of ≥ 2 rooms, every 5 minutes, starting Friday night.**

| Part | Approx. price | Notes |
|---|---|---|
| ESP32 dev board (DevKit V1 / WROOM-32) | ₹350–500 | any ESP32 with Wi-Fi |
| DHT22 (AM2302) sensor module | ₹180–300 | ±0.5 °C; module version has the pull-up resistor. DS18B20 or BME280 also fine. |
| Jumper wires, USB cable, phone charger | — | |
| Second sensor (or second ESP32) | as above | for the second room ("move the bed" fix needs two learned rooms) |

Prices are rough market ranges, not quotes.

**Wiring (DHT22 module):** `+` → 3V3, `−` → GND, `out` → GPIO 4.

**Placement:** chest height (~1.2 m) on an inside wall, away from the heater, windows, direct sun, and the bed (body heat). Not on the floor.

**Calibration protocol for tonight** (makes the cooling curve learnable):

1. Start logging both rooms now.
2. If you have an **electric** room heater: run it in one room for ~1 hour, then switch it off; write down the on/off times (they become `heater_on`). **Electric only. Never use a fuel-burning heater for this.**
3. Leave doors and windows as they normally are at night; note any change with the time.
4. Let it log until ~08:00. Do not touch the sensors.

**No hardware?** Use any digital thermometer and write readings every 15 minutes for at least 6 hours in each room (gives ≥ 24 readings) into the CSV format. Label `source=manual`.

---

## 7. Costs (expected)

| Item | Expected cost |
|---|---|
| Lambda, API Gateway, DynamoDB, EventBridge, SNS email | within free tier / a few cents for this usage |
| Amplify Hosting | within free tier for one small site |
| Bedrock | a few cents (tens of short calls) |
| Hardware | ~₹600–1,000 if not already owned |

Set the budget alarm anyway (§1).
