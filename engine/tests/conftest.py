import math
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest

from thermopulse_engine.model import simulate
from thermopulse_engine.timeutil import IST, format_ts, interp_series

REPO = Path(__file__).resolve().parents[2]
DATA_MOCK = REPO / "data-mock"


def _outdoor_hourly(start: datetime, end: datetime, tmin=13.0, tmax=25.0):
    out, t = [], start
    while t <= end:
        h = t.hour + t.minute / 60
        val = (tmax + tmin) / 2 + (tmax - tmin) / 2 * math.cos((h - 14.0) / 24.0 * 2 * math.pi)
        out.append({"ts": format_ts(t), "temp_c": round(val, 2)})
        t += timedelta(hours=1)
    return out


def make_synthetic(k, g=0.0, heater_hours=(), t0_temp=21.5, noise=0.1, seed=42,
                   hours=11.0, step_min=5, tmin=6.0, tmax=19.0):
    """Readings simulated from the exact model, plus Gaussian noise (fixed seed).

    heater_hours: iterable of (start_hour, end_hour) local hours where the heater is on
    (end exclusive, may wrap past midnight with end < start).
    """
    start = datetime(2026, 12, 18, 21, 0, tzinfo=IST)
    n = int(round(hours * 60 / step_min)) + 1
    times = [start + timedelta(minutes=step_min * i) for i in range(n)]
    ts = [format_ts(t) for t in times]
    outdoor = _outdoor_hourly(start - timedelta(hours=1), times[-1] + timedelta(hours=1), tmin, tmax)

    def on(t):
        hh = t.hour + t.minute / 60
        for a, b in heater_hours:
            if (a <= hh < b) if a < b else (hh >= a or hh < b):
                return 1
        return 0

    heater = np.array([on(t) for t in times], dtype=float)
    tout = interp_series(outdoor, ts)
    dt_h = np.full(n - 1, step_min / 60)
    truth = simulate(t0_temp, dt_h, tout, heater, k, g)
    rng = np.random.default_rng(seed)
    temps = truth + rng.normal(0.0, noise, n)
    readings = [{"ts": s, "temp_c": float(v), "heater_on": int(h)}
                for s, v, h in zip(ts, temps, heater)]
    return readings, outdoor


@pytest.fixture
def synthetic():
    return make_synthetic


@pytest.fixture
def data_mock():
    return DATA_MOCK
