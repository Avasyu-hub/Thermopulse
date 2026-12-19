"""Outdoor temperature at reading times: outdoor_history merged with forecast, plus a
60-minute edge hold (ENGINE_SPEC §2, §4). Regression for the live mid-hour "Run now" case,
where readings run past the last outdoor_history hour and forecast starts at that hour.
"""
import copy
import json
import math
from datetime import timedelta

from thermopulse_engine import run
from thermopulse_engine.checks import MSG_C5
from thermopulse_engine.timeutil import format_ts, interp_series, merged_outdoor, parse_ts

from conftest import DATA_MOCK


def _real_request():
    with open(DATA_MOCK / "request_home_demo_real.json", encoding="utf-8") as f:
        return json.load(f)


def _last_reading(req):
    return max(parse_ts(r["ts"]) for rs in req["readings"].values() for r in rs)


def _split_history(req, history_end):
    """History up to `history_end`; the removed hours move into the forecast."""
    req = copy.deepcopy(req)
    hist = req["outdoor_history"]
    keep = [p for p in hist if parse_ts(p["ts"]) <= history_end]
    moved = [p for p in hist if parse_ts(p["ts"]) > history_end]
    req["outdoor_history"] = keep
    req["forecast"] = moved + req["forecast"]
    return req


def _states(decision):
    return {r["room_id"]: (r["state"], r["state_message"]) for r in decision["rooms"]}


def test_baseline_real_request_is_permitted():
    states = _states(run(_real_request()))
    assert states and all(s == "planning_permitted" for s, _ in states.values())


def test_history_ends_1h_before_last_reading_forecast_covers():
    req = _real_request()
    last = _last_reading(req)
    req = _split_history(req, last - timedelta(hours=1))
    assert max(parse_ts(p["ts"]) for p in req["outdoor_history"]) == last - timedelta(hours=1)
    states = _states(run(req))
    assert all(s == "planning_permitted" for s, _ in states.values()), states


def test_history_ends_3h_before_last_reading_forecast_covers():
    # Beyond the 60-minute hold: only the merged forecast can cover these readings.
    req = _real_request()
    last = _last_reading(req)
    req = _split_history(req, last - timedelta(hours=3))
    states = _states(run(req))
    assert all(s == "planning_permitted" for s, _ in states.values()), states


def test_neither_history_nor_forecast_covers_readings():
    req = _real_request()
    last = _last_reading(req)
    req = copy.deepcopy(req)
    cut = last - timedelta(hours=3)
    req["outdoor_history"] = [p for p in req["outdoor_history"] if parse_ts(p["ts"]) <= cut]
    # Forecast starts well after the readings end (original demo forecast: night.start).
    assert min(parse_ts(p["ts"]) for p in req["forecast"]) > last + timedelta(hours=1)
    states = _states(run(req))
    assert states
    for state, msg in states.values():
        assert state == "model_unavailable"
        assert msg == MSG_C5 == "Outdoor temperature unavailable"


def test_mid_hour_reading_past_last_history_hour():
    # Readings to 11:08, history to 11:00, forecast from 11:00 onward.
    base = parse_ts("2026-12-19T11:00:00+05:30")
    hist = [{"ts": format_ts(base - timedelta(hours=h)), "temp_c": 20.0 - h * 0.1}
            for h in range(5, -1, -1)]
    fc = [{"ts": format_ts(base + timedelta(hours=h)), "temp_c": 99.0 if h == 0 else 22.0}
          for h in range(0, 4)]
    merged = merged_outdoor(hist, fc)
    # History wins on the duplicate 11:00 point; result is sorted.
    assert [p["temp_c"] for p in merged if parse_ts(p["ts"]) == base] == [20.0]
    assert [parse_ts(p["ts"]) for p in merged] == sorted(parse_ts(p["ts"]) for p in merged)
    v = interp_series(merged, ["2026-12-19T11:08:00+05:30"], hold_h=1.0)
    assert math.isfinite(v[0])


def test_edge_hold_is_60_minutes():
    series = [{"ts": "2026-12-19T10:00:00+05:30", "temp_c": 18.0},
              {"ts": "2026-12-19T11:00:00+05:30", "temp_c": 20.0}]
    v = interp_series(series, ["2026-12-19T09:00:00+05:30", "2026-12-19T12:00:00+05:30",
                               "2026-12-19T08:59:00+05:30", "2026-12-19T12:01:00+05:30"],
                      hold_h=1.0)
    assert v[0] == 18.0 and v[1] == 20.0
    assert math.isnan(v[2]) and math.isnan(v[3])
    # Default (no hold) is unchanged: no extrapolation at all.
    assert math.isnan(interp_series(series, ["2026-12-19T11:08:00+05:30"])[0])


def test_hold_does_not_bridge_wide_interior_gap():
    series = [{"ts": "2026-12-19T05:00:00+05:30", "temp_c": 15.0},
              {"ts": "2026-12-19T19:00:00+05:30", "temp_c": 22.0}]
    v = interp_series(series, ["2026-12-19T05:45:00+05:30", "2026-12-19T12:00:00+05:30",
                               "2026-12-19T18:30:00+05:30"], hold_h=1.0)
    assert math.isfinite(v[0]) and math.isnan(v[1]) and math.isfinite(v[2])
