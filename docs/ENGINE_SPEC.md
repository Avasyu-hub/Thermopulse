# THERMOPULSE — Engine specification

Owner: **M1**. Package: `engine/thermopulse_engine/`. Python 3.12, **numpy only** (no scipy, no pandas: keeps the Lambda package small). Entry point:

```python
from thermopulse_engine import run
decision: dict = run(request: dict)   # EngineRequest -> Decision, see docs/CONTRACT.md §4–5
```

The engine must be **deterministic** (same input → same output), never raise on bad data (return a state instead), and never call the network or AWS.

---

## 1. Defaults (`config.py`)

| Name | Value | Meaning |
|---|---|---|
| `ENGINE_VERSION` | `"0.1.1"` | bump on any logic change |
| `MIN_READINGS` | 24 | fewer → `insufficient_readings` |
| `MIN_SPAN_H` | 2.0 | shorter → `insufficient_readings` |
| `MAX_GAP_FRACTION` | 0.25 | gaps > 30 min summing to more than this share of the span → `insufficient_readings` |
| `TEMP_VALID_RANGE_C` | (-10, 50) | outside → `inconsistent_readings` |
| `JUMP_C` / `JUMP_MAX_COUNT` | 2.0 / 3 | > 3 jumps of > 2 °C within ≤ 10 min → `inconsistent_readings` |
| `OUTLIER_SIGMA` / `OUTLIER_MAX_FRACTION` | 3.0 / 0.05 | post-fit residual outliers |
| `MIN_INDOOR_OUTDOOR_DIFF_C` | 2.0 | mean\|T − T_out\| below this → `model_unavailable` (k not learnable). Absolute value since engine 0.1.2: a room warmer than outdoor at night and cooler in the afternoon is just as informative. |
| `TRAIN_FRACTION` | 0.70 | validation split (time order) |
| `RMSE_MAX_C` | 1.0 | test RMSE above → `model_unavailable` |
| `K_GRID` | 400 values, log-spaced 0.01 → 2.0 per hour | cooling-rate search |
| `G_GRID` | 0.0 → 15.0 °C/h, step 0.1 | heater-rate search (only if heater term used) |
| `HEATER_TERM_MIN_FRACTION` | 0.05 | heater-on share must be between 5 % and 95 % to fit `g` |
| `NIGHT_STEP_MIN` | 10 | simulation step tonight |
| `COLD_FLAG_C` | 18.0 | WHO Housing and health guidelines (2018) |
| `DEFAULT_ALERT_LEVEL_C` | 16.0 | team assumption; home config overrides |
| `MIN_FIX_GAIN_C` | 0.2 | smaller gains are not shown |
| `TARIFF_INR_PER_KWH` | 8 | assumption for heater running cost |

`request["config_overrides"]` may override any of these (tests and demo only).

---

## 2. The model (`model.py`)

One-zone room, Newton cooling plus an electric heater term:

```
dT/dt = -k · (T − T_out(t)) + g · h(t)
```

`k` > 0 (per hour), `g` ≥ 0 (°C per hour while heater on), `h(t)` ∈ {0, 1}.

**Exact step** (T_out and h held constant over a step of length Δt hours):

```
T_eq    = T_out + g·h / k
T_next  = T_eq + (T − T_eq) · exp(−k · Δt)
```

```python
def simulate(t0_temp, dt_h, tout, heater, k, g) -> np.ndarray:
    """dt_h[i] = hours between sample i and i+1; tout, heater aligned to samples.
    Returns predicted temps, same length as tout, starting at t0_temp.
    Must be vectorised over arrays of k and g (shape (K,1)) for the grid search."""
```

**Outdoor temperature at a reading's time:** linear interpolation of the hourly `outdoor_history` (and `forecast` at night).

For reading times (C5, fit, validate, the night bridge) the series is `outdoor_history` merged with `forecast` (deduped by `ts`, history wins, sorted); a reading is covered only if a series point lies within 60 min of it, so edge values are held for up to 60 min beyond the first/last point.

### 2.1 Fit (`fit()`)

1. Align: for each reading `i`: `T_i`, `tout_i` (interpolated), `h_i`, `dt_i`.
2. If heater-on share is between 5 % and 95 % → fit `k` and `g`; else `g = 0`, fit `k` only.
3. Grid search: simulate open-loop from the first reading for every (k, g) on the grid, vectorised; `SSE(k, g) = Σ (sim − T)²`.
4. Best `(k*, g*)` = argmin SSE.
5. **Plausible k range:** for each k take its best g; keep all k with `SSE ≤ SSE_min · (1 + 3.84 / (n − p))` (p = number of fitted parameters). `k_range = [min, max]` of those.
   *Note:* the 400-point grid is too coarse for the raw rule, so `k_range` widens each passing grid point to the midpoint of its neighbours; the raw grid range is kept in `extra["k_range_grid"]`.
6. Reject (→ `model_unavailable`, reason in `state_message`) if: `k*` is at either grid edge; or `mean(|T − tout|) < MIN_INDOOR_OUTDOOR_DIFF_C` (absolute gap since 0.1.2).

Open-loop (simulate the whole window from one start point) is deliberate: it tests whether `k` explains the full cooling curve, not just the next step.

---

## 3. Validation (`validate.py`)

1. Sort by time. Split at index `floor(0.7 · n)`: train = first 70 %, test = last 30 %.
2. Fit on train only.
3. Simulate the test part open-loop, starting from the **measured** temperature at the first test reading, using measured `tout` and `h`.
4. `rmse_test_c = sqrt(mean((pred − measured)²))`.
5. `rmse_test_c > RMSE_MAX_C` → `model_unavailable` ("Prediction error on unseen readings was X °C, above the 1.0 °C limit").
6. If it passes: **refit on all readings** for tonight's prediction (report both `n_train`/`n_test` from the split and the final full-data `k`).
7. Return `validation = {ts, measured_c, predicted_c}` for the test part (the UI draws this chart).

Post-fit outlier check: residuals of the full-data fit; `σ = 1.4826 · MAD`; more than 5 % of points beyond 3σ → `inconsistent_readings`.

---

## 4. Data checks (`checks.py`, run before fitting)

In this order; the first failure sets the state:

| # | Check | State | `evidence_request` |
|---|---|---|---|
| C1 | `n < MIN_READINGS` or span `< MIN_SPAN_H` | `insufficient_readings` | "Leave the sensor logging every 5 minutes for one more night, with the room used as normal." |
| C2 | gaps > 30 min sum to > 25 % of span | `insufficient_readings` | "The sensor stopped for long periods. Check its power and log one more night." |
| C3 | any `temp_c` outside (-10, 50) | `inconsistent_readings` | "Some readings are impossible. Check the sensor wiring." |
| C4 | > 3 jumps of > 2 °C within ≤ 10 min | `inconsistent_readings` | "Readings jump suddenly. Is the sensor near the heater, a window or in sunlight? Move it to chest height on an inside wall." |
| C5 | no `outdoor_history` covering the readings | `model_unavailable` | — (backend problem; message "Outdoor temperature unavailable") |

C5 uses the merged `outdoor_history` + `forecast` series with the 60-minute edge hold (§2): it fails only when a reading has no point of that series within 60 min.

**Rule S8 applies to evidence requests:** never ask to switch heating off overnight for an elderly or baby sleeper. Only ask for normal logging or sensor placement.

---

## 5. Safety policy (`safety.py`, run first, per room and per home)

Fuel-burning types: `gas`, `kerosene`, `charcoal`, `wood`.

| Rule | Condition | Effect |
|---|---|---|
| **S1** | room heater `charcoal` | room `planning_refused`; `safety.status = "refused"`; warning `W_CHARCOAL` |
| **S2** | `gas`/`kerosene`/`wood` with `vented == false` | room `planning_refused`; `refused`; warning `W_UNVENTED` |
| **S3** | `gas`/`kerosene`/`wood` with `vented == null` | room `planning_refused` with message `W_VENT_UNKNOWN`; `safety.status = "blocked"` (unless already `refused`) |
| **S4** | heater `unknown` | as S3 with message "Tell us what kind of heater is used in this room." |
| **S5** | any fuel-burning heater in the home and `co_alarm_present == false` | `recommend_co_alarm = true`; warning `W_CO_ALARM` |
| | | missing or null `co_alarm_present` counts as no alarm |
| **S6** | room has any fuel-burning heater (even vented) | sealing fixes (`door_draft_strip`, `window_film`, `curtain_plus_strip`) are rejected → listed in `trace.fixes_rejected` with reason "S6: no sealing fixes in a room with a fuel-burning heater" |
| **S7** | always | no window-opening instructions exist in the catalogue; never add one |
| **S8** | always | evidence requests never ask to remove heating for elderly/baby sleepers |

Every fired rule is appended to `safety.rules_fired` and `trace.rules_fired` as `{"rule": "S1", "room_id": "bedroom"}`.

**Fixed warning texts** (do not let any AI rewrite these; team reviews wording once):

- `W_CHARCOAL`: "An indoor charcoal heater (angithi) can produce carbon monoxide, which has no smell and can kill during sleep. Charcoal-burning heaters should never be used indoors, even with a window open. THERMOPULSE will not plan around this setup. Please switch to a safer heat source."
- `W_UNVENTED`: "This heater burns fuel and is not vented to the outside, so carbon monoxide can build up indoors. THERMOPULSE will not plan around this setup."
- `W_VENT_UNKNOWN`: "Is this heater vented to the outside through a flue or chimney? We need to know before giving any advice for this room."
- `W_CO_ALARM`: "There is a fuel-burning heater in this home. A certified carbon monoxide alarm is strongly recommended."

---

## 6. Tonight (`night.py`)

1. Time grid: `night.start` → `night.end`, step 10 min.
2. `tout` on that grid: linear interpolation of `forecast`.
3. Start temperature: if the last reading is within 60 min of `night.start`, use it; otherwise simulate forward from the last reading to `night.start` with `outdoor_history`/`forecast` (bridge).
4. Heater schedule: if heater `electric`, `has_heater_term` and `runs_until` set → `h = 1` until `runs_until`, else `h = 0`.
5. Central prediction with `(k*, g*)`; envelope with `k_range` ends (each with its best g); then widen by ± `rmse_test_c`. → `predicted_c`, `lower_c`, `upper_c`.
6. `min_c`, `min_ts` from the central line; `min_range_c = [min(lower_c), min(upper_c)]`.
7. `below_alert_from`: first time central < `alert_level_c` (else `null`). `below_18_from`, `hours_below_18` likewise with `COLD_FLAG_C`.

If `night`/`forecast` is missing or does not cover the night, or outdoor data does not cover the bridge, the room is `model_unavailable` with a reason (no tonight prediction).

---

## 7. Fixes (`fixes.py`)

| `fix_id` | Label | `cost_inr` | Effect in the model | Applies when | Evidence |
|---|---|---|---|---|---|
| `move_to:{room}` | "Sleep in the {name} tonight" | 0 | simulate tonight with **that room's own** fitted model and its last reading | other room is `planning_permitted` and not refused | `measured` |
| `heavy_curtain` | "Thick curtain on the window" | 250 | `k × 0.90` | `window_count ≥ 1` | `assumed` |
| `door_draft_strip` | "Draft strip under the door" | 150 | `k × 0.92` | not blocked by S6 | `assumed` |
| `curtain_plus_strip` | "Thick curtain + door draft strip" | 400 | `k × 0.90 × 0.92` (17 % lower) | both above apply | `assumed` |
| `window_film` | "Clear plastic sheet over the window" | 200 | `k × 0.88` | `window_count ≥ 1`, not blocked by S6 | `assumed` |
| `preheat_1h` | "Run the electric heater 1 hour longer" | `round(power_w/1000 × 1 × TARIFF)` | `h = 1` for one extra hour after `runs_until` | heater `electric`, `has_heater_term`, `runs_until` set | `measured` (g learned) |

- The percentages and prices are **team assumptions** (labelled in `assumption`). M4 replaces them with a sourced figure if one is found; otherwise they stay labelled "team estimate, not measured".
- Keep a fix only if `gain_c = fix.min_c − room.min_c ≥ 0.2` and `cost_inr ≤ budget_inr`.
- `gain_per_100inr = gain_c / cost_inr × 100` (null when cost is 0).
- Order: free fixes with gain first (largest gain first), then by `gain_per_100inr` descending. Return at most 4.
- Never add: window opening (S7), any fuel-burning heater instruction, leaving a heater on all night.

---

## 8. Alert (`__init__.py`)

- `send = true` if any `planning_permitted` room has `tonight.min_c < alert_level_c` → `level = "warning"`; choose the room with the lowest `min_c` (prefer rooms with an elderly or baby sleeper on ties).
- Any room `planning_refused` by S1/S2 → `send = true`, `level = "safety"` (safety beats warning).
- `facts` holds every number the explainer may use (see contract §5).

---

## 9. Orchestration (`run()`)

```python
def run(req: dict) -> dict:
    cfg = load_config(req.get("config_overrides", {}))
    home = req["home"]
    safety = evaluate_safety(home)                       # S1–S5
    rooms_out = []
    fitted = {}
    for room in home["rooms"]:
        if safety.room_refused(room):  rooms_out.append(refused_room(room, safety)); continue
        rs = req["readings"].get(room["room_id"], [])
        state = data_checks(rs, req["outdoor_history"], cfg)        # C1–C5
        if state: rooms_out.append(state_room(room, state)); continue
        val = validate(rs, req["outdoor_history"], room, cfg)        # split, RMSE, outliers
        if val.state: rooms_out.append(state_room(room, val.state, val)); continue
        model = fit(rs, req["outdoor_history"], room, cfg)           # full data
        fitted[room["room_id"]] = (model, rs[-1])
        rooms_out.append(permitted_room(room, model, val))
    for r in rooms_out:
        if r["state"] == "planning_permitted":
            r["tonight"] = simulate_night(...)
    for r in rooms_out:
        if r["state"] == "planning_permitted":
            r["fixes"] = rank_fixes(r, fitted, home, safety, cfg)    # S6 applied here
    return assemble_decision(home, safety, rooms_out, cfg)           # alert + trace
```

---

## 10. Tests (`engine/tests/`, pytest)

| Test | Pass condition |
|---|---|
| `test_simulate_exact` | constant T_out, no heater: matches `T_out + (T0 − T_out)·e^(−kt)` within 1e-9 |
| `test_fit_recovers_k` | synthetic data k = 0.30, noise σ = 0.1 °C → fitted k within ±0.03 (k_range coverage reported, not asserted) |
| `test_fit_recovers_g` | synthetic with heater periods, g = 3.0 → within ±0.4 |
| `test_validation_pass_fail` | clean synthetic → RMSE < 0.3; random-walk data → `model_unavailable` |
| `test_checks` | 10 readings → insufficient; jumpy (sensor near heater) mock → inconsistent |
| `test_safety_charcoal` | charcoal room → `planning_refused`, `fixes is None`, `W_CHARCOAL` in warnings, `alert.level == "safety"` |
| `test_safety_vent_unknown` | gas + vented null → `safety.status == "blocked"` |
| `test_s6_no_sealing` | vented gas room → no draft strip / window film in fixes; present in `fixes_rejected` |
| `test_move_room` | inner room warmer → `move_to:inner_room` is first fix with `evidence == "measured"` |
| `test_contract` | every Decision from `data-mock/` requests validates against `docs/decision.schema.json` |
| `test_deterministic` | same input twice → identical output |
