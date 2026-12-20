# web/ — M3 · Aheli (Front end)

React + Vite + TypeScript dashboard, hosted on AWS Amplify. Reads `Decision` JSON (contract §5) from the API, or from `data-mock/` while the API is not ready.

Read first: `../README.md` §2, `../docs/CONTRACT.md` §2, §5, §6. **Display only what the Decision contains. Never compute or type a temperature yourself.**

## Layout

```
web/
├── index.html
├── package.json            # react, react-dom, recharts, vite, typescript
├── .env.local              # VITE_API_URL=..., VITE_USE_MOCK=1, VITE_TP_TOKEN=... (not committed)
├── public/mock/            # copy of ../data-mock/*.json for mock mode
└── src/
    ├── api.ts              # listHomes, getHome, getLatest, runNow, createHome; mock mode switch
    ├── types.ts            # TypeScript types mirroring CONTRACT §2 and §5
    ├── App.tsx             # header, home switcher, data-label badge, room cards grid, About
    ├── components/
    │   ├── RoomCard.tsx    # 5 state variants
    │   ├── TonightChart.tsx
    │   ├── ValidationChart.tsx
    │   ├── FixList.tsx
    │   ├── WhyDrawer.tsx
    │   ├── SafetyPanel.tsx
    │   ├── SetupForm.tsx
    │   └── About.tsx
    └── styles.css
```

## Room card wording (by `room.state`)

| State | Title | Body |
|---|---|---|
| `planning_permitted` | "{name}: about {tonight.min_c} °C by {time of tonight.min_ts}" | "Model estimate, range {min_range_c[0]}–{min_range_c[1]} °C." If `below_alert_from`: red badge "Below your alert level ({alert_level_c} °C) from {time}". Else neutral badge "Stays above your alert level" (never say "safe"). Then `FixList`, then "Why?" |
| `insufficient_readings` | "{name}: not enough readings yet" | `evidence_request.what` + `evidence_request.why` |
| `inconsistent_readings` | "{name}: check the sensor" | `evidence_request.what` + `.why` |
| `model_unavailable` | "{name}: prediction unavailable" | `state_message`; if `validation` present, show `ValidationChart` so the user sees why |
| `planning_refused` | "{name}: we can't plan for this room" | `SafetyPanel` with `safety.warnings` **verbatim**, no fixes |

Above all cards: if `safety.recommend_co_alarm`, a yellow banner with the CO-alarm warning text from `safety.warnings`.

## Charts (Recharts)

- **TonightChart:** x = `tonight.ts` (show local HH:MM), line `predicted_c`, shaded area between `lower_c` and `upper_c`, dashed horizontal line at the home's `alert_level_c` ("Your alert level"), dotted at 18 °C ("WHO cold-home guideline"), dot + label at `min_ts`. Title: "Tonight (model estimate)".
- **ValidationChart:** x = `validation.ts`, two lines `measured_c` (solid) and `predicted_c` (dashed). Title: "Checked on readings the model didn't see · error {rmse_test_c} °C".

## FixList

One row per fix, in the order received: label · "₹{cost_inr}" (or "Free") · "about {min_c} °C (+{gain_c})" · tag "Measured" if `evidence == "measured"` else "Team estimate". Tooltip = `assumption`.

## "Why?" drawer (WhyDrawer)

Sections: Readings used (per room) · Model (k, range, RMSE, train/test counts) · Forecast source and time · Thresholds · Safety rules fired · Fixes considered and rejected (with reasons) · Limitations. Plain list, monospace for numbers.

## Mock mode

`VITE_USE_MOCK=1` → `api.ts` reads `/mock/homes.json` and `/mock/decision_<home_id>.json`. Same TypeScript types as the real API, so switching is one env var.

## Deploy (M3.11)

Amplify console → Host web app → GitHub → repo `thermopulse`, branch `main` → monorepo, app root `web` → build `npm ci && npm run build`, output `dist` → env vars `VITE_API_URL`, `VITE_TP_TOKEN`. Then give M2 the Amplify URL for CORS and the alert link.

## Done when (WORKPLAN §6)

All 5 demo homes render the right card variant; charts match the JSON; "Why?" works; public Amplify URL opens logged-out on a phone.

---

## Prompt for your AI agent (copy everything below)

```
You are helping me build the front end of THERMOPULSE, a hackathon project (Winter Hacks, deadline Sunday 20 Dec 2026 midnight IST).
I am attaching: README.md, WORKPLAN.md, docs/CONTRACT.md, web/README.md, and the files in data-mock/ (homes.json and decision_*.json).

Build a React + Vite + TypeScript single-page app in web/ using Recharts and plain CSS (clean, calm, readable on a phone):
- src/types.ts mirroring the Home config (CONTRACT §2) and Decision (CONTRACT §5) exactly.
- src/api.ts with listHomes, getHome, getLatest(homeId), runNow(homeId), createHome(home); VITE_USE_MOCK=1 reads /mock/*.json, otherwise calls VITE_API_URL with header x-tp-token = VITE_TP_TOKEN for writes.
- App: header "THERMOPULSE", home switcher, badge from data_label ("Real data" / "Simulated" / "Mixed"), CO-alarm banner if safety.recommend_co_alarm, grid of RoomCards, About panel.
- RoomCard with the 5 state variants and the exact wording table in web/README.md; TonightChart and ValidationChart as specified; FixList in the order received; WhyDrawer showing the trace; SafetyPanel showing safety.warnings verbatim.
- SetupForm that POSTs a home config (rooms with sleeper, heater type, vented yes/no/unknown, runs_until, window_count; budget; alert level default 16; caregiver email).
- "Run now" button calling runNow and showing the returned message subject/body.
Rules: never compute, round differently or invent any temperature, cost or time — display only fields from the Decision (format to 1 decimal). Never show the word "safe" for temperatures. Label predicted values "model estimate".
Give me every file in full, plus the commands to run locally and to deploy on AWS Amplify Hosting (monorepo app root web/).
```

## Room view (Dec 20 redesign)

The dashboard opens on an isometric cutaway of the home (`src/scene/`). The drawing is one SVG for day and night; night only changes the lighting (an SVG colour filter, lamp glow, night sky). Every number on it comes from the Decision/Home JSON:

- Room cards: `tonight.min_c`, `min_ts`, `min_range_c`, `below_alert_from`, `alert_level_c`.
- Room colour: the engine state (below alert level / below 18 °C / above 18 °C / safety stop / needs data).
- Fix tags sit on the object they change (window, door, heater; "move to" is the arrow) and use the engine's `label`, `cost_inr`, `gain_c`, `evidence`.
- Heater drawn from the home config (`electric`, `charcoal`, `gas`…).

Theme: **Auto** (night 19:00–06:00 IST), **Day** or **Night** toggle in the top bar; `?theme=day|night` in the URL for recording.

All 8 API routes are used: `/health` (top-bar badge), `/homes` GET/POST, `/homes/{id}`, `/homes/{id}/latest`, `/homes/{id}/run` (Run now), `/homes/{id}/readings` and `POST /readings` (Sensor readings panel + CSV upload).
