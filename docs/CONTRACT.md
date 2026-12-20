# THERMOPULSE — Data contract

> **Freeze: Saturday 19 Dec 2026, 10:00 IST.** After the freeze, fields may be *added* (optional) but never renamed, removed or retyped. Any change: post in the team chat first.
>
> Conventions for everything below:
> - Timestamps: ISO 8601 with offset, **IST**, e.g. `"2026-12-19T23:05:00+05:30"`.
> - Temperatures: °C, float, rounded to 0.01 in storage, 0.1 on screen.
> - Money: integer rupees (`cost_inr`).
> - IDs: lowercase, `a-z0-9_`, e.g. `home_demo_real`, `bedroom`.
> - Field names: `snake_case`.

---

## 1. Reading (sensor → backend)

### 1a. CSV (file upload / `sensor/upload_csv.py`)

```csv
ts,room_id,temp_c,rh_pct,heater_on
2026-12-19T23:05:00+05:30,bedroom,21.40,58.2,0
2026-12-19T23:10:00+05:30,bedroom,21.30,58.4,0
```

| Column | Type | Required | Notes |
|---|---|---|---|
| `ts` | ISO string | yes | IST offset |
| `room_id` | string | yes | must exist in the home config |
| `temp_c` | float | yes | sensor reading |
| `rh_pct` | float | no | relative humidity, informational only |
| `heater_on` | 0/1 | no (default 0) | 1 only for an **electric** heater; logged by hand if no smart plug |

Sampling: every **5 minutes** (accepted range 1–15 min).

### 1b. JSON body for `POST /readings`

```json
{
  "home_id": "home_demo_real",
  "room_id": "bedroom",
  "source": "esp32",
  "readings": [
    {"ts": "2026-12-19T23:05:00+05:30", "temp_c": 21.40, "rh_pct": 58.2, "heater_on": 0}
  ]
}
```

`source` ∈ `esp32 | manual | csv_upload | simulated`. Max 2,000 readings per request.

---

## 2. Home config (`POST /homes`, stored in `tp_homes`)

```json
{
  "home_id": "home_demo_real",
  "display_name": "Dadi's home",
  "lat": 22.5726,
  "lon": 88.3639,
  "timezone": "Asia/Kolkata",
  "caregiver_email": "caregiver@example.com",
  "alert_level_c": 16.0,
  "budget_inr": 2000,
  "co_alarm_present": false,
  "rooms": [
    {
      "room_id": "bedroom",
      "name": "Bedroom",
      "sleeper": "elderly",
      "heater": {
        "type": "electric",
        "vented": null,
        "power_w": 1000,
        "runs_until": "22:00"
      },
      "window_count": 1
    },
    {
      "room_id": "inner_room",
      "name": "Inner room",
      "sleeper": "none",
      "heater": {"type": "none", "vented": null, "power_w": null, "runs_until": null},
      "window_count": 0
    }
  ],
  "is_demo": true,
  "data_label": "real"
}
```

| Field | Values |
|---|---|
| `sleeper` | `elderly \| baby \| adult \| none` |
| `heater.type` | `none \| electric \| gas \| kerosene \| charcoal \| wood \| unknown` |
| `heater.vented` | `true \| false \| null` (null = unknown; required for gas/kerosene/wood) |
| `heater.runs_until` | `"HH:MM"` local time the heater is switched off at night, or `null` |
| `alert_level_c` | caregiver-chosen alert level; default 16.0 (team assumption) |
| `data_label` | `real \| simulated \| mixed` — shown on the dashboard |

---

## 3. DynamoDB tables (on-demand capacity)

| Table | Partition key | Sort key | Item |
|---|---|---|---|
| `tp_homes` | `home_id` (S) | — | the home config above |
| `tp_readings` | `room_key` (S) = `"{home_id}#{room_id}"` | `ts` (S) | `temp_c`, `rh_pct`, `heater_on`, `source` |
| `tp_results` | `home_id` (S) | `run_ts` (S) | the whole `Decision` JSON |

**Gotcha (M2):** boto3 needs `Decimal`, not `float`. Convert on write (`json.loads(json.dumps(x), parse_float=Decimal)`) and back on read. Helper in `backend/common/ddb.py`.

---

## 4. `EngineRequest` (backend → `engine.run()`)

```json
{
  "now": "2026-12-20T19:00:00+05:30",
  "home": { "...": "home config, section 2" },
  "readings": {
    "bedroom":    [{"ts": "...", "temp_c": 21.4, "heater_on": 0}],
    "inner_room": [{"ts": "...", "temp_c": 22.1, "heater_on": 0}]
  },
  "outdoor_history": [{"ts": "2026-12-19T00:00:00+05:30", "temp_c": 14.2}],
  "forecast": [{"ts": "2026-12-20T19:00:00+05:30", "temp_c": 13.1}],
  "night": {"start": "2026-12-20T19:00:00+05:30", "end": "2026-12-21T08:00:00+05:30"},
  "config_overrides": {}
}
```

- `readings`: last 48 h per room, sorted by `ts`.
- `outdoor_history`: hourly, covering the readings window (Open-Meteo `past_days=2`).
- `forecast`: hourly, covering `night.start` → `night.end` (Open-Meteo `forecast_days=2`).
- `config_overrides`: optional threshold overrides (tests, demo); normally `{}`.

---

## 5. `Decision` (engine → everything else)

```json
{
  "engine_version": "0.1.0",
  "home_id": "home_demo_real",
  "run_ts": "2026-12-20T19:00:05+05:30",
  "data_label": "real",
  "safety": {
    "status": "ok",
    "rules_fired": [],
    "warnings": [],
    "recommend_co_alarm": false
  },
  "rooms": [
    {
      "room_id": "bedroom",
      "name": "Bedroom",
      "sleeper": "elderly",
      "state": "planning_permitted",
      "state_message": "Prediction available.",
      "model": {
        "k_per_h": 0.21,
        "k_range": [0.18, 0.24],
        "g_c_per_h": 2.9,
        "has_heater_term": true,
        "n_train": 67,
        "n_test": 29,
        "rmse_test_c": 0.34,
        "fit_start": "2026-12-19T23:05:00+05:30",
        "fit_end": "2026-12-20T07:00:00+05:30"
      },
      "validation": {
        "ts": ["..."],
        "measured_c": [21.1],
        "predicted_c": [21.0]
      },
      "tonight": {
        "ts": ["2026-12-20T19:00:00+05:30"],
        "predicted_c": [20.4],
        "lower_c": [19.9],
        "upper_c": [20.8],
        "min_c": 15.2,
        "min_range_c": [14.6, 15.9],
        "min_ts": "2026-12-21T06:00:00+05:30",
        "below_alert_from": "2026-12-21T03:10:00+05:30",
        "below_18_from": "2026-12-20T23:40:00+05:30",
        "hours_below_18": 6.3
      },
      "fixes": [
        {
          "fix_id": "move_to:inner_room",
          "label": "Sleep in the Inner room tonight",
          "cost_inr": 0,
          "min_c": 17.6,
          "gain_c": 2.4,
          "gain_per_100inr": null,
          "evidence": "measured",
          "assumption": "Uses the Inner room's own learned model."
        },
        {
          "fix_id": "curtain_plus_strip",
          "label": "Thick curtain + door draft strip",
          "cost_inr": 400,
          "min_c": 16.1,
          "gain_c": 0.9,
          "gain_per_100inr": 0.23,
          "evidence": "assumed",
          "assumption": "Assumed 17% lower cooling rate (team estimate, not measured)."
        }
      ],
      "evidence_request": null
    }
  ],
  "alert": {
    "send": true,
    "room_id": "bedroom",
    "level": "warning",
    "facts": {
      "room_name": "Bedroom",
      "min_c": 15.2,
      "min_range_c": [14.6, 15.9],
      "min_time_local": "06:00",
      "below_alert_from_local": "03:10",
      "alert_level_c": 16.0,
      "top_fix_label": "Sleep in the Inner room tonight",
      "top_fix_min_c": 17.6,
      "top_fix_cost_inr": 0
    }
  },
  "trace": {
    "readings_used": {"bedroom": 96, "inner_room": 96},
    "forecast_source": "open-meteo",
    "forecast_fetched_at": "2026-12-20T19:00:02+05:30",
    "rules_fired": [],
    "fixes_considered": ["move_to:inner_room", "heavy_curtain", "door_draft_strip", "curtain_plus_strip", "window_film", "preheat_1h"],
    "fixes_rejected": [{"fix_id": "preheat_1h", "reason": "No heater-on periods in the readings; heater effect unknown."}],
    "thresholds": {"min_readings": 24, "min_span_h": 2, "rmse_max_c": 1.0, "cold_flag_c": 18.0},
    "limitations": [
      "One-zone model: ignores sun, cooking and body heat.",
      "Range includes model fit uncertainty, not forecast error.",
      "Cannot detect carbon monoxide."
    ]
  }
}
```

### Field rules

| Field | Rule |
|---|---|
| `safety.status` | `ok \| refused \| blocked` (`blocked` = missing critical info, e.g. venting unknown) |
| `rooms[].state` | one of the five states in `README.md` §4 |
| `model`, `validation`, `tonight`, `fixes` | **`null`** unless `state == "planning_permitted"` (exception: `model` + `validation` may be present when `state == "model_unavailable"`, so the UI can show why) |
| `evidence_request` | `null` or `{"what": "...", "why": "..."}` when state is `insufficient_readings` / `inconsistent_readings` |
| `fixes` | sorted best first: free fixes with `gain_c > 0` first, then by `gain_per_100inr` desc; only fixes with `gain_c ≥ 0.2` and `cost_inr ≤ budget_inr` |
| `alert.send` | true if any `planning_permitted` room has `tonight.min_c < home.alert_level_c`, **or** any room is `planning_refused` by S1/S2 (safety alert, `level: "safety"`; safety beats warning). Rooms blocked by S3/S4 (`safety.status = "blocked"`) send no alert. See ENGINE_SPEC §8 |
| `alert.level` | `none \| warning \| safety` |
| `alert.facts` | the **only** numbers the explainer may use |

---

## 6. HTTP API (API Gateway HTTP API → Lambda `api`)

Base URL in front end env: `VITE_API_URL`. CORS: allow the Amplify domain and `http://localhost:5173`. Write routes require header `x-tp-token: <shared token>` (env var `TP_TOKEN`; not a real auth system — fine for a hackathon demo).

| Method | Path | Body / query | Returns |
|---|---|---|---|
| `GET` | `/health` | — | `{"ok": true, "engine_version": "0.1.0"}` |
| `POST` | `/homes` | home config | `{"home_id": "...", "alerts": "confirmation_email_sent"}` (`alerts` optional, non-demo homes only: `confirmation_email_sent` \| `confirmation_pending` \| `subscribed` \| `no_valid_email` \| `alerts_not_configured` \| `subscribe_failed`) |
| `GET` | `/homes` | — | `[{"home_id","display_name","is_demo","data_label"}]` |
| `GET` | `/homes/{home_id}` | — | home config |
| `POST` | `/readings` | section 1b | `{"stored": 96}` |
| `GET` | `/homes/{home_id}/readings` | `?room_id=bedroom&since=ISO` | `[{"ts","temp_c","heater_on"}]` |
| `POST` | `/homes/{home_id}/run` | `{"explain": true, "send_alert": false}` | `Decision` + optional `"message": {"subject","body"}` |
| `GET` | `/homes/{home_id}/latest` | — | latest `Decision` (+ `message`) |

Errors: `{"error": "human-readable text"}` with status 400/404/500.

---

## 7. Explainer (`explainer.explain(decision) -> message`)

```json
{"subject": "Bedroom may fall to about 15 °C by 6 AM tonight",
 "body": "…≤ 80 words, plain English…",
 "generated_by": "strands" }
```

`generated_by` ∈ `strands | template`. The explainer may only use numbers in `decision.alert.facts` (and room names). A post-check rejects any number in the output that is not in `facts` and falls back to the template.

---

## 8. SNS alert

> **Per-home caregiver emails (added 20 Dec, optional field only):** `POST /homes` for a non-demo home subscribes its `caregiver_email` to the topic with filter policy `{"home_id": ["<home_id>"]}` (an existing subscription for the same email gets the home added to its list). SNS first sends a one-time "Confirm subscription" email; nothing is delivered until it is clicked. The deploy-time `CaregiverEmail` + `AlertHomeIds` subscription still covers the demo homes.

- Topic: `thermopulse-alerts`. Subscription: caregiver email (they must click the confirmation email once).
- Message attribute `home_id` (String); subscription filter policy `{"home_id": ["home_demo_real"]}`.
- Subject ≤ 100 characters (SNS email limit). Body ends with the dashboard link: `{AMPLIFY_URL}/?home={home_id}`.
- **Email only** for this hackathon: SMS to Indian numbers needs TRAI DLT sender registration.
