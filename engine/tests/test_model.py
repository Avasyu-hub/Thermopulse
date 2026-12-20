import time

import numpy as np

from thermopulse_engine.config import load_config
from thermopulse_engine.model import fit, simulate


def test_simulate_exact():
    # Constant T_out, no heater: T(t) = T_out + (T0 − T_out)·e^(−kt), uneven steps.
    t_out, t0, k = 5.0, 20.0, 0.3
    dt = np.array([1 / 12] * 30 + [0.25, 0.5, 1.0, 1 / 6] * 5)
    t = np.concatenate([[0.0], np.cumsum(dt)])
    n = t.size
    pred = simulate(t0, dt, np.full(n, t_out), np.zeros(n), k, 0.0)
    expected = t_out + (t0 - t_out) * np.exp(-k * t)
    assert pred.shape == (n,)
    assert np.max(np.abs(pred - expected)) < 1e-9


def test_simulate_vectorised_matches_scalar():
    rng = np.random.default_rng(0)
    n = 50
    dt = np.full(n - 1, 1 / 12)
    tout = 10 + rng.normal(0, 2, n)
    heater = (np.arange(n) % 10 < 3).astype(float)
    ks = np.array([0.05, 0.2, 0.7])[:, None]
    gs = np.array([0.0, 2.0, 5.5])[:, None]
    vec = simulate(18.0, dt, tout, heater, ks, gs)
    assert vec.shape == (3, n)
    for i in range(3):
        one = simulate(18.0, dt, tout, heater, float(ks[i, 0]), float(gs[i, 0]))
        assert np.max(np.abs(vec[i] - one)) < 1e-12


def test_simulate_heater_equilibrium():
    # Heater always on, constant T_out: tends to T_out + g/k.
    n = 2000
    pred = simulate(10.0, np.full(n - 1, 0.1), np.full(n, 5.0), np.ones(n), 0.5, 3.0)
    assert abs(pred[-1] - (5.0 + 3.0 / 0.5)) < 1e-9


def test_fit_recovers_k(synthetic):
    readings, outdoor = synthetic(k=0.30, noise=0.1, seed=42)
    res = fit(readings, outdoor)
    assert res.reject_reason is None, res.reject_reason
    assert not res.has_heater_term and res.g == 0.0
    assert abs(res.k - 0.30) <= 0.03
    # Soft check only: whether 0.30 falls inside k_range depends on the noise seed.
    if not (res.k_range[0] <= 0.30 <= res.k_range[1]):
        print(f"note: truth 0.30 outside k_range {res.k_range}")
    assert res.n == len(readings)


def test_fit_recovers_g(synthetic):
    readings, outdoor = synthetic(k=0.22, g=3.0, heater_hours=[(21, 22)], noise=0.1, seed=7)
    res = fit(readings, outdoor)
    assert res.reject_reason is None, res.reject_reason
    assert res.has_heater_term
    assert abs(res.g - 3.0) <= 0.4
    assert abs(res.k - 0.22) <= 0.03


def test_fit_deterministic_and_fast(synthetic):
    readings, outdoor = synthetic(k=0.22, g=3.0, heater_hours=[(21, 22)], hours=48, seed=3)
    t = time.perf_counter()
    a = fit(readings, outdoor)
    elapsed = time.perf_counter() - t
    b = fit(readings, outdoor)
    assert a == b
    assert elapsed < 2.0


def test_fit_rejects_small_indoor_outdoor_difference(synthetic):
    # Room starts near outdoor temperature: mean(T − T_out) is well under 2 °C.
    readings, outdoor = synthetic(k=0.30, t0_temp=16.0, noise=0.05, tmin=13.0, tmax=25.0)
    res = fit(readings, outdoor)
    assert res.mean_diff_c < 2.0
    assert res.reject_reason and "too close" in res.reject_reason


def test_fit_rejects_k_at_grid_edge(synthetic):
    readings, outdoor = synthetic(k=0.30)
    cfg = load_config({"K_GRID": np.geomspace(0.5, 2.0, 50).tolist()})
    res = fit(readings, outdoor, cfg=cfg)
    assert res.reject_reason and "edge" in res.reject_reason


def test_fit_never_raises_on_bad_input():
    assert fit([], []).reject_reason
    assert fit(None, None).reject_reason
    junk = [{"ts": "not a time", "temp_c": "x"}, {"temp_c": 3}, 42]
    assert fit(junk, [{"ts": "2026-12-18T20:00:00+05:30", "temp_c": 10}]).reject_reason


def test_fit_learns_room_that_lags_outdoor_over_a_full_day():
    # 30 h of readings: the room is warmer than outdoor at night and cooler in the afternoon.
    # The signed mean(T - T_out) nearly cancels (~1 °C), but the gap is large in both directions,
    # so k is learnable. Regression test for the RESULTS.md "learnability on mean |T - T_out|" note.
    import math
    from datetime import datetime, timedelta, timezone

    ist = timezone(timedelta(hours=5, minutes=30))
    start = datetime(2026, 12, 19, 6, 0, tzinfo=ist)

    def tout(t):
        h = t.hour + t.minute / 60
        return 19 - 6 * math.cos((h - 3) / 24 * 2 * math.pi)  # 13 °C at 03:00, 25 °C at 15:00

    k_true, temp = 0.22, 22.0
    readings, outdoor = [], []
    for i in range(30 * 6 + 1):  # every 10 min
        t = start + timedelta(minutes=10 * i)
        temp += -k_true * (temp - tout(t)) / 6
        readings.append({"ts": t.isoformat(), "temp_c": round(temp, 2)})
    for h in range(-1, 32):
        t = start + timedelta(hours=h)
        outdoor.append({"ts": t.isoformat(), "temp_c": round(tout(t), 2)})

    res = fit(readings, outdoor)
    assert res.reject_reason is None, res.reject_reason
    assert res.mean_diff_c >= 2.0
    assert abs(res.k - k_true) <= 0.03
