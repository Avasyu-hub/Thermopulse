# engine/ — M1 · Avasyu (Engine lead)

Pure Python package `thermopulse_engine`. Turns an `EngineRequest` into a `Decision` (both defined in `../docs/CONTRACT.md`). **No AWS, no network, numpy only.** M2 imports it inside Lambda; M3 and M4 only see its JSON output.

Read first: `../README.md` §2–5, `../docs/CONTRACT.md`, `../docs/ENGINE_SPEC.md` (the math — follow it exactly).

## Layout

```
engine/
├── pyproject.toml          # name = "thermopulse-engine", requires numpy, python >= 3.12
├── thermopulse_engine/
│   ├── __init__.py         # run(request) -> decision
│   ├── config.py           # defaults from ENGINE_SPEC §1, load_config(overrides)
│   ├── timeutil.py         # ISO parse/format with +05:30, hours between, interpolation
│   ├── checks.py           # C1–C5
│   ├── safety.py           # S1–S8, fixed warning texts
│   ├── model.py            # simulate(), fit()
│   ├── validate.py         # 70/30 split, RMSE, outliers
│   ├── night.py            # tonight's simulation + band
│   ├── fixes.py            # catalogue + ranking
│   └── trace.py            # trace + alert facts
├── tests/                  # pytest, uses ../data-mock/
└── RESULTS.md              # (M1.10) real-data results
```

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e engine pytest jsonschema
python scripts/make_mock_data.py                        # creates data-mock/
pytest engine/tests -q
python -c "import json,thermopulse_engine as e; print(json.dumps(e.run(json.load(open('data-mock/request_home_demo_real.json'))), indent=1)[:2000])"
```

## Tasks (from WORKPLAN §4)

M1.1 skeleton → M1.2 simulate → M1.3 fit → M1.4 checks → M1.5 validation → M1.6 safety → M1.7 night → M1.8 fixes → M1.9 alert/trace + schema test → M1.10 real data → M1.11 tag `engine-v0.1.0`.

## Done-when for the whole package

- `pytest engine/tests -q` all green (tests listed in ENGINE_SPEC §10).
- Each `data-mock/request_*.json` gives the state written in `data-mock/EXPECTED.md`.
- Real CSV from M4 gives a Decision with `rmse_test_c` reported.
- `run()` never raises on bad input; a broken input yields a state and a message.

---

## Prompt for your AI agent (copy everything below)

```
You are helping me build the "engine" package of THERMOPULSE, a hackathon project (Winter Hacks, deadline Sunday 20 Dec 2026 midnight IST).
I am attaching: README.md, WORKPLAN.md, docs/CONTRACT.md, docs/ENGINE_SPEC.md, engine/README.md, and sample files from data-mock/.

Build the Python package engine/thermopulse_engine exactly as specified in docs/ENGINE_SPEC.md:
- Python 3.12, numpy only (no scipy, no pandas). Deterministic. No network, no AWS.
- Public entry point: run(request: dict) -> dict, input = EngineRequest, output = Decision, exactly the JSON shapes in docs/CONTRACT.md §4–5 (same field names, same nesting, nulls where the contract says null).
- Model: dT/dt = -k(T - T_out) + g*h, exact exponential step, open-loop grid search over k (400 log-spaced values 0.01–2.0 per hour) and g (0–15 step 0.1, only if heater-on share is 5–95%), plausible k range via SSE <= SSE_min*(1+3.84/(n-p)).
- Validation: fit on first 70% (time order), simulate last 30% open-loop from the measured temperature, RMSE in °C, > 1.0 => state "model_unavailable". Then refit on all data for tonight.
- Data checks C1–C5, safety rules S1–S8 with the exact warning texts from the spec (do not reword them), tonight's simulation with a 10-minute step and a band, fix catalogue and ranking as in §7, alert and trace as in §8.
- Five room states only: planning_permitted, insufficient_readings, inconsistent_readings, model_unavailable, planning_refused. safety.status is ok | refused | blocked.
- run() must never raise on bad data; return a state with a human-readable state_message instead.
Write it file by file in the layout from engine/README.md, with pytest tests from ENGINE_SPEC §10 that use the data-mock/ files.
Start with config.py, timeutil.py and model.py (simulate + fit) and their tests, then continue in the order of WORKPLAN tasks M1.1–M1.9.
Never invent fields that are not in the contract. If something in the spec is ambiguous, tell me and choose the safer, simpler option.
```
