# backend/ + infra/ — M2 · Dhruba (Cloud / backend)

AWS Lambda handlers + AWS SAM template. Wraps the engine (`../engine`) and the explainer (`../explainer`), stores data in DynamoDB, runs nightly with EventBridge Scheduler and alerts by SNS email.

Read first: `../README.md` §3, `../docs/CONTRACT.md` (§3 tables, §4 EngineRequest, §6 API, §8 SNS), `../docs/EXTERNAL.md` §1–4.

## Layout

```
backend/
├── requirements.txt        # numpy, strands-agents (boto3 is in the Lambda runtime)
├── common/
│   ├── ddb.py              # to_ddb()/from_ddb() Decimal conversion, get/put helpers, batch write readings
│   ├── openmeteo.py        # fetch(lat, lon) -> (outdoor_history, forecast) with +05:30 timestamps
│   └── request_builder.py  # build_engine_request(home, readings, weather, now)
├── api/handler.py          # routes in CONTRACT §6
├── nightly/handler.py      # for each home: build request -> engine.run -> store -> explain -> SNS
└── tests/                  # fixtures/open_meteo_sample.json, test_request_builder.py
infra/
└── template.yaml           # SAM: tables, 2 functions, HTTP API, scheduler, SNS topic, parameters
```

## Key implementation notes

- **Packaging the engine:** in `template.yaml`, use `CodeUri: ../` with a build step that copies `engine/thermopulse_engine`, `explainer/` and `backend/` into the artifact, or (simpler) add `../engine` as a local path in `requirements.txt` (`./engine`) and let `sam build` install it. Test with `sam build && sam local invoke`.
- **numpy wheels:** if `sam build` on Windows/macOS produces a non-Linux wheel, use `sam build --use-container`.
- **Decimal:** DynamoDB rejects Python floats. Always `to_ddb()` before put, `from_ddb()` after get.
- **Readings query:** `tp_readings` query by `room_key = home#room` and `ts >= now − 48h` (ISO strings sort correctly when all have `+05:30`).
- **Night window:** `night.start` = today 19:00 local (or now if later), `night.end` = next day 08:00.
- **Run now vs nightly:** both call the same function `run_home(home_id, explain, send_alert)`.
- **SNS:** publish with `MessageAttributes={"home_id": {"DataType": "String", "StringValue": home_id}}`; subject ≤ 100 chars. Email subscription created in the console (or template parameter `CaregiverEmail`); the address must click "Confirm subscription" once.
- **Scheduler:** `AWS::Scheduler::Schedule` with `ScheduleExpression: cron(0 19 * * ? *)`, `ScheduleExpressionTimezone: Asia/Kolkata`, target = nightly function. For the video, create a one-off `at(2026-12-19T21:30:00)` schedule.
- **Security:** write routes check header `x-tp-token` against env `TP_TOKEN`. CORS: Amplify URL + `http://localhost:5173`.
- **Logs for the video:** one clear line per run: `run home=home_demo_delhi rooms=2 states=planning_permitted,planning_permitted min_c=9.4 alert=warning`.

## Environment variables (SAM parameters → Lambda env)

`TABLE_HOMES`, `TABLE_READINGS`, `TABLE_RESULTS`, `TP_TOKEN`, `TP_SNS_TOPIC_ARN`, `TP_AMPLIFY_URL`, `TP_BEDROCK_MODEL_ID`, `TP_BEDROCK_REGION`.

## Done when (WORKPLAN §5)

`curl $API/health` works · M4's CSV uploads and reads back · `POST /homes/home_demo_real/run` returns a valid Decision · a scheduled run sends a real email with the engine's numbers · all 5 demo homes return their expected state.

---

## Prompt for your AI agent (copy everything below)

```
You are helping me build the AWS backend of THERMOPULSE, a hackathon project (Winter Hacks, deadline Sunday 20 Dec 2026 midnight IST, AWS must be visibly used).
I am attaching: README.md, WORKPLAN.md, docs/CONTRACT.md, docs/EXTERNAL.md, backend/README.md, and data-mock/ samples.

Build, in region ap-south-1, with AWS SAM (infra/template.yaml) and Python 3.12 Lambdas:
1. Three DynamoDB tables (on-demand) with the exact keys in CONTRACT §3.
2. Lambda "api" behind an API Gateway HTTP API implementing exactly the routes in CONTRACT §6 (CORS for http://localhost:5173 and an Amplify URL parameter; write routes require header x-tp-token == env TP_TOKEN).
3. backend/common/openmeteo.py: one call to https://api.open-meteo.com/v1/forecast with hourly=temperature_2m, timezone=Asia/Kolkata, past_days=2, forecast_days=2; return outdoor_history and forecast lists of {"ts": ISO with +05:30, "temp_c": float}.
4. backend/common/request_builder.py: builds the EngineRequest of CONTRACT §4 (last 48 h readings per room, night = 19:00 today -> 08:00 tomorrow local).
5. POST /homes/{home_id}/run: build request -> thermopulse_engine.run(request) -> store Decision in tp_results (sort key run_ts) -> if body.explain, call explainer.explain(decision) -> return Decision plus "message".
6. Lambda "nightly": same run for every home; if decision["alert"]["send"], publish to SNS topic thermopulse-alerts with message attribute home_id, subject <= 100 chars, body from the explainer plus the dashboard link TP_AMPLIFY_URL/?home=<id>.
7. EventBridge Scheduler: cron(0 19 * * ? *) in timezone Asia/Kolkata targeting "nightly".
8. IAM: least privilege for the tables, SNS publish, bedrock:InvokeModel.
Handle DynamoDB Decimal conversion everywhere. Treat thermopulse_engine and explainer as installed packages (do not reimplement them; if they are not ready yet, use a stub that returns data-mock/decision_home_demo_real.json).
Give me the full template.yaml, every handler file, a requirements.txt, and exact commands to build, deploy (sam build --use-container if needed; sam deploy --guided) and test each route with curl.
```
