"""Tonight's prediction (docs/ENGINE_SPEC.md §6)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta

import numpy as np

from .config import load_config
from .model import FitResult, simulate
from .timeutil import format_ts, interp_series, parse_ts, to_epoch_h

BRIDGE_MAX_GAP_H = 1.0   # last reading within 60 min of night.start -> use it directly
MSG_NO_NIGHT = "Tonight's window or forecast is unavailable, so no prediction can be made."
MSG_NO_BRIDGE = ("Outdoor temperature between the last reading and tonight is unavailable, "
                 "so tonight's starting temperature is unknown.")


def _r2(x: float) -> float:
    return round(float(x), 2)


def parse_hhmm(s) -> tuple[int, int] | None:
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(s)) if s is not None else None
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    return (hh, mm) if hh < 24 and mm < 60 else None


def heater_off_time(room: dict, fit_res: FitResult, start: datetime) -> datetime | None:
    """§6 step 4: the time the heater is switched off tonight, or None if h = 0 all night.

    Only for an `electric` heater with a learned heater term and `runs_until` set. The
    off time is the first occurrence of runs_until (local HH:MM) at or after night.start.
    """
    heater = room.get("heater") if isinstance(room, dict) else None
    if not isinstance(heater, dict) or heater.get("type") != "electric":
        return None
    if not fit_res.has_heater_term:
        return None
    hm = parse_hhmm(heater.get("runs_until"))
    if hm is None:
        return None
    off = start.replace(hour=hm[0], minute=hm[1], second=0, microsecond=0)
    if off < start:
        off += timedelta(days=1)
    return off


def merged_outdoor(outdoor_history: list[dict], forecast: list[dict]) -> list[dict]:
    """outdoor_history plus forecast points at timestamps the history does not have."""
    seen, out = set(), []
    for series in (outdoor_history or [], forecast or []):
        for p in series:
            if not isinstance(p, dict):
                continue
            x = to_epoch_h(p.get("ts"))
            if np.isfinite(x) and x not in seen:
                seen.add(x)
                out.append(p)
    return out


def last_reading(readings: list[dict]) -> tuple[datetime, float] | None:
    best = None
    for rd in readings or []:
        if not isinstance(rd, dict):
            continue
        dt = parse_ts(rd.get("ts"))
        try:
            temp = float(rd.get("temp_c"))
        except (TypeError, ValueError):
            continue
        if dt is not None and np.isfinite(temp) and (best is None or dt >= best[0]):
            best = (dt, temp)
    return best


def _grid(start: datetime, end: datetime, step_min: int) -> list[datetime]:
    out, t, step = [], start, timedelta(minutes=step_min)
    while t <= end:
        out.append(t)
        t += step
    if out and out[-1] < end:
        out.append(end)
    return out


def start_temperature(readings, outdoor_history, forecast, start: datetime, k: float,
                      cfg: dict) -> float | None:
    """§6 step 3. Bridge (h = 0) from the last reading to night.start when the gap > 60 min."""
    last = last_reading(readings)
    if last is None:
        return None
    t_last, temp_last = last
    gap_h = (start - t_last).total_seconds() / 3600.0
    if gap_h <= BRIDGE_MAX_GAP_H:
        return temp_last
    grid = _grid(t_last, start, int(cfg["NIGHT_STEP_MIN"]))
    tout = interp_series(merged_outdoor(outdoor_history, forecast), [format_ts(t) for t in grid])
    if not np.all(np.isfinite(tout)):
        return None
    dt_h = np.diff([t.timestamp() / 3600.0 for t in grid])
    return float(simulate(temp_last, dt_h, tout, np.zeros(len(grid)), k, 0.0)[-1])


def night_curves(room: dict, fit_res: FitResult, t0: float, night: dict, forecast: list[dict],
                 cfg: dict, k_factor: float = 1.0, extra_heater_h: float = 0.0):
    """Central and k_range-end curves on tonight's grid. Returns (grid, central, lo_k, hi_k)
    or None. `k_factor` / `extra_heater_h` are for fixes.py (k × factor, preheat)."""
    start, end = parse_ts((night or {}).get("start")), parse_ts((night or {}).get("end"))
    if start is None or end is None or end <= start:
        return None
    grid = _grid(start, end, int(cfg["NIGHT_STEP_MIN"]))
    ts = [format_ts(t) for t in grid]
    tout = interp_series(forecast, ts)
    if not np.all(np.isfinite(tout)):
        return None
    off = heater_off_time(room, fit_res, start)
    if off is not None and extra_heater_h:
        off += timedelta(hours=extra_heater_h)
    h = np.array([1.0 if (off is not None and t < off) else 0.0 for t in grid])
    dt_h = np.diff([t.timestamp() / 3600.0 for t in grid])

    g_star = float(fit_res.g or 0.0)
    k_lo, k_hi = fit_res.k_range
    g_lo, g_hi = fit_res.extra.get("g_at_k_range", (g_star, g_star))
    central = simulate(t0, dt_h, tout, h, fit_res.k * k_factor, g_star)
    lo_k = simulate(t0, dt_h, tout, h, k_lo * k_factor, g_lo)
    hi_k = simulate(t0, dt_h, tout, h, k_hi * k_factor, g_hi)
    return grid, central, lo_k, hi_k


def _first_below(grid, values, level) -> str | None:
    idx = np.flatnonzero(values < level)
    return format_ts(grid[int(idx[0])]) if idx.size else None


def summarize(grid, central, lo_k, hi_k, rmse: float, alert_level_c: float, cfg: dict) -> dict:
    """§6 steps 5–7 -> CONTRACT `rooms[].tonight`."""
    rmse = float(rmse or 0.0)
    stack = np.vstack([central, lo_k, hi_k])
    lower = stack.min(axis=0) - rmse
    upper = stack.max(axis=0) + rmse
    imin = int(np.argmin(central))
    cold = float(cfg["COLD_FLAG_C"])
    # Hours below 18 °C: each 10-min step counts if the central line is below 18 at its start.
    dt_h = np.diff([t.timestamp() / 3600.0 for t in grid])
    hours_below = float(np.sum(dt_h[central[:-1] < cold])) if len(grid) > 1 else 0.0
    return {
        "ts": [format_ts(t) for t in grid],
        "predicted_c": [_r2(v) for v in central],
        "lower_c": [_r2(v) for v in lower],
        "upper_c": [_r2(v) for v in upper],
        "min_c": _r2(central[imin]),
        "min_range_c": [_r2(lower.min()), _r2(upper.min())],
        "min_ts": format_ts(grid[imin]),
        "below_alert_from": _first_below(grid, central, alert_level_c),
        "below_18_from": _first_below(grid, central, cold),
        "hours_below_18": round(hours_below, 1),
    }


def alert_level(home: dict, cfg: dict) -> float:
    try:
        v = float((home or {}).get("alert_level_c"))
        if np.isfinite(v):
            return v
    except (TypeError, ValueError):
        pass
    return float(cfg["DEFAULT_ALERT_LEVEL_C"])


def simulate_night(room: dict, fit_res: FitResult, rmse_test_c: float, readings: list[dict],
                   outdoor_history: list[dict], forecast: list[dict], night: dict, home: dict,
                   cfg: dict | None = None) -> tuple[dict | None, str | None]:
    """Returns (tonight dict, None) or (None, reason message). Never raises."""
    cfg = cfg or load_config()
    try:
        start = parse_ts((night or {}).get("start"))
        if start is None or not fit_res.ok or fit_res.k_range is None:
            return None, MSG_NO_NIGHT
        t0 = start_temperature(readings, outdoor_history, forecast, start, fit_res.k, cfg)
        if t0 is None:
            return None, MSG_NO_BRIDGE
        curves = night_curves(room, fit_res, t0, night, forecast, cfg)
        if curves is None:
            return None, MSG_NO_NIGHT
        return summarize(*curves, rmse_test_c, alert_level(home, cfg), cfg), None
    except Exception:
        return None, MSG_NO_NIGHT
