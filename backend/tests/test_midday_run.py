"""Mid-day "Run now": the forecast must start at the current hour so the engine's night
bridge (last reading -> night start) has outdoor temperatures to use."""
import math
from datetime import timedelta

import pytest

from common import openmeteo, request_builder as rb, timeutil

engine = pytest.importorskip("thermopulse_engine")

NOW = "2026-12-20T11:40:00+05:30"


def _outdoor(hour):
    return 12.5 + 6.5 * math.cos((hour - 14.0) / 24.0 * 2 * math.pi)


def _payload():
    """Open-Meteo-shaped hourly weather covering 2 days (Dec 20-21, local)."""
    times, temps = [], []
    for day in (20, 21):
        for hour in range(24):
            times.append(f"2026-12-{day}T{hour:02d}:00")
            temps.append(round(_outdoor(hour), 2))
    return {"utc_offset_seconds": 19800, "hourly": {"time": times, "temperature_2m": temps}}


def _readings(now, k=0.15, step_min=5):
    """Every 5 min from 00:00 to 11:38, simulated from the engine's RC model (no heater)."""
    t = now.replace(hour=0, minute=0, second=0, microsecond=0)
    last = now - timedelta(minutes=2)
    temp, out = 22.0, []
    while t <= last:
        out.append({"ts": timeutil.iso(t), "temp_c": round(temp, 3), "heater_on": 0})
        tout = _outdoor(t.hour + t.minute / 60.0)
        temp = tout + (temp - tout) * math.exp(-k * step_min / 60.0)
        t += timedelta(minutes=step_min)
    out[-1]["ts"] = timeutil.iso(last)  # last reading at 11:38
    return out


def _home():
    return {
        "home_id": "home_midday", "display_name": "Mid-day test", "lat": 22.57, "lon": 88.36,
        "timezone": "Asia/Kolkata", "caregiver_email": "caregiver@example.com",
        "alert_level_c": 16.0, "budget_inr": 2000, "co_alarm_present": False,
        "rooms": [{"room_id": "inner_room", "name": "Inner room", "sleeper": "none",
                   "heater": {"type": "none", "vented": None, "power_w": None, "runs_until": None},
                   "window_count": 0}],
        "is_demo": True, "data_label": "simulated",
    }


def test_midday_run_forecast_starts_at_current_hour_and_engine_plans():
    now = timeutil.parse_ts(NOW)
    weather = openmeteo.split(openmeteo.parse_hourly(_payload()), now)
    readings = _readings(now)
    assert readings[-1]["ts"] == "2026-12-20T11:38:00+05:30"
    req = rb.build_engine_request(_home(), {"inner_room": readings}, weather, now)

    assert req["night"]["start"] == "2026-12-20T19:00:00+05:30"
    assert req["forecast"][0]["ts"] == "2026-12-20T11:00:00+05:30"
    assert req["outdoor_history"][-1]["ts"] == "2026-12-20T11:00:00+05:30"

    decision = engine.run(req)
    states = {r["room_id"]: (r["state"], r["state_message"]) for r in decision["rooms"]}
    assert states["inner_room"][0] == "planning_permitted", states
