import json
import math
from datetime import datetime, timedelta

import numpy as np
import pytest

from thermopulse_engine import run
from thermopulse_engine.config import load_config
from thermopulse_engine.model import FitResult
from thermopulse_engine.night import heater_off_time, simulate_night
from thermopulse_engine.timeutil import IST, format_ts

START = datetime(2026, 12, 20, 19, 0, tzinfo=IST)
END = datetime(2026, 12, 21, 8, 0, tzinfo=IST)
NIGHT = {"start": format_ts(START), "end": format_ts(END)}


def _flat(temp, a=START - timedelta(hours=12), b=END + timedelta(hours=1)):
    out, t = [], a
    while t <= b:
        out.append({"ts": format_ts(t), "temp_c": temp})
        t += timedelta(hours=1)
    return out


def _fit(k=0.2, g=0.0, heater=False):
    return FitResult(k=k, g=g, k_range=(k * 0.95, k * 1.05), has_heater_term=heater,
                     extra={"g_at_k_range": (g, g)})


def _room(htype="none", runs_until=None):
    return {"room_id": "r", "heater": {"type": htype, "vented": None, "power_w": 1000,
                                       "runs_until": runs_until}}


def _readings(t_last, temp):
    return [{"ts": format_ts(t_last), "temp_c": temp, "heater_on": 0}]


def test_night_exact_constant_outdoor():
    k, tout, t0 = 0.2, 5.0, 20.0
    tonight, reason = simulate_night(_room(), _fit(k), 0.1, _readings(START - timedelta(minutes=30), t0),
                                     _flat(tout), _flat(tout), NIGHT, {"alert_level_c": 16.0})
    assert reason is None
    n = 13 * 6 + 1
    assert all(len(tonight[key]) == n for key in ("ts", "predicted_c", "lower_c", "upper_c"))
    assert tonight["ts"][0] == "2026-12-20T19:00:00+05:30" and tonight["ts"][-1].endswith("08:00:00+05:30")
    for i, v in enumerate(tonight["predicted_c"]):
        assert v == pytest.approx(round(tout + (t0 - tout) * math.exp(-k * i / 6), 2), abs=1e-9)
    # envelope: k_range ends, widened by ± rmse
    assert tonight["lower_c"][0] == pytest.approx(t0 - 0.1) and tonight["upper_c"][0] == pytest.approx(t0 + 0.1)
    assert all(lo <= c <= hi for lo, c, hi in zip(tonight["lower_c"], tonight["predicted_c"], tonight["upper_c"]))
    assert tonight["min_ts"] == tonight["ts"][-1] and tonight["min_c"] == tonight["predicted_c"][-1]
    assert tonight["min_range_c"] == [min(tonight["lower_c"]), min(tonight["upper_c"])]
    # first grid time below 16 / 18 °C: t = ln((T0 - Tout)/(L - Tout)) / k, rounded up to the grid
    for key, level in (("below_alert_from", 16.0), ("below_18_from", 18.0)):
        t_h = math.log((t0 - tout) / (level - tout)) / k
        assert tonight[key] == format_ts(START + timedelta(minutes=10 * math.ceil(t_h * 6)))
    t18 = math.ceil(math.log((t0 - tout) / (18.0 - tout)) / k * 6) / 6
    assert tonight["hours_below_18"] == pytest.approx(round(13.0 - t18, 1))


def test_night_bridge_from_old_reading():
    k, tout, t0 = 0.2, 5.0, 20.0
    tonight, _ = simulate_night(_room(), _fit(k), 0.0, _readings(START - timedelta(hours=3), t0),
                                _flat(tout), _flat(tout), NIGHT, {})
    assert tonight["predicted_c"][0] == pytest.approx(round(tout + (t0 - tout) * math.exp(-k * 3), 2))
    # within 60 min -> reading used as-is
    tonight, _ = simulate_night(_room(), _fit(k), 0.0, _readings(START - timedelta(minutes=60), t0),
                                _flat(tout), _flat(tout), NIGHT, {})
    assert tonight["predicted_c"][0] == t0
    # no outdoor data over the bridge -> no prediction, with a reason
    tonight, reason = simulate_night(_room(), _fit(k), 0.0, _readings(START - timedelta(hours=3), t0),
                                     [], _flat(tout, a=START), NIGHT, {})
    assert tonight is None and reason


def test_night_heater_schedule():
    fit = _fit(0.2, 3.0, heater=True)
    assert heater_off_time(_room("electric", "21:00"), fit, START) == START + timedelta(hours=2)
    assert heater_off_time(_room("electric", "01:30"), fit, START) == START + timedelta(hours=6.5)
    assert heater_off_time(_room("gas", "21:00"), fit, START) is None
    assert heater_off_time(_room("electric", None), fit, START) is None
    assert heater_off_time(_room("electric", "21:00"), _fit(0.2, 3.0, heater=False), START) is None

    args = (_readings(START, 15.0), _flat(5.0), _flat(5.0), NIGHT, {})
    on, _ = simulate_night(_room("electric", "21:00"), fit, 0.0, *args)
    off, _ = simulate_night(_room("none"), fit, 0.0, *args)
    p_on, p_off = np.array(on["predicted_c"]), np.array(off["predicted_c"])
    assert np.all(np.diff(p_on[:13]) > 0)          # heating 19:00-21:00 (T_eq = 5 + 3/0.2 = 20)
    assert np.all(np.diff(p_on[12:]) < 0)          # cooling after 21:00
    assert np.all(np.diff(p_off) < 0)


def test_night_missing_forecast_gives_reason():
    tonight, reason = simulate_night(_room(), _fit(), 0.0, _readings(START, 15.0), _flat(5.0), [], NIGHT, {})
    assert tonight is None and reason
    tonight, reason = simulate_night(_room(), _fit(), 0.0, _readings(START, 15.0), _flat(5.0), _flat(5.0), {}, {})
    assert tonight is None and reason


@pytest.mark.parametrize("name", ["real", "delhi"])
def test_run_fills_tonight(data_mock, name):
    req = json.loads((data_mock / f"request_home_demo_{name}.json").read_text(encoding="utf-8"))
    for room in run(req)["rooms"]:
        t = room["tonight"]
        assert room["state"] == "planning_permitted" and t is not None
        assert len(t["ts"]) == len(t["predicted_c"]) == len(t["lower_c"]) == len(t["upper_c"]) == 79
        assert all(s.endswith("+05:30") for s in t["ts"])
        assert all(v == round(v, 2) for v in t["predicted_c"] + t["lower_c"] + t["upper_c"])
