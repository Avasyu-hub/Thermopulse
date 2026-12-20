"""One-zone room model, simulation and grid-search fit (docs/ENGINE_SPEC.md §2).

    dT/dt = -k · (T − T_out(t)) + g · h(t)

Exact step with T_out and h held constant over each step of length Δt hours:

    T_eq   = T_out + g·h / k
    T_next = T_eq + (T − T_eq) · exp(−k · Δt)
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .config import load_config
from .timeutil import OUTDOOR_EDGE_HOLD_H, interp_series, to_epoch_h


def simulate(t0_temp, dt_h, tout, heater, k, g) -> np.ndarray:
    """Open-loop simulation from `t0_temp`.

    dt_h[i] = hours between sample i and i+1 (length n-1; a length-n array is accepted
    and its last value ignored). `tout`, `heater` are aligned to the n samples; the
    values at sample i are held over the step i -> i+1.

    `k`, `g` may be scalars or arrays; with shape (K, 1) (or (K, G) broadcast with a
    trailing time axis of size 1) the result has shape (K, n). Scalars give shape (n,).
    Returns predicted temps, same length as `tout`, starting at `t0_temp`.
    """
    tout = np.asarray(tout, dtype=float).ravel()
    heater = np.asarray(heater, dtype=float).ravel()
    dt_h = np.asarray(dt_h, dtype=float).ravel()
    n = tout.size
    kk, gg = np.broadcast_arrays(np.asarray(k, dtype=float), np.asarray(g, dtype=float))
    if kk.ndim >= 1 and kk.shape[-1] == 1:
        kk, gg = kk[..., 0], gg[..., 0]
    T = np.broadcast_to(np.asarray(t0_temp, dtype=float), kk.shape).astype(float)
    out = np.empty(kk.shape + (n,), dtype=float)
    if n == 0:
        return out
    out[..., 0] = T
    g_over_k = gg / kk
    decay_cache: dict[float, np.ndarray] = {}
    for i in range(n - 1):
        d = float(dt_h[i])
        decay = decay_cache.get(d)
        if decay is None:
            decay = np.exp(-kk * d)
            decay_cache[d] = decay
        t_eq = tout[i] + g_over_k * heater[i] if heater[i] else tout[i]
        T = t_eq + (T - t_eq) * decay
        out[..., i + 1] = T
    return out


@dataclass
class FitResult:
    k: float | None = None
    g: float | None = None
    k_range: tuple[float, float] | None = None
    has_heater_term: bool = False
    sse: float | None = None
    n: int = 0
    reject_reason: str | None = None
    mean_diff_c: float | None = None
    fit_start: str | None = None
    fit_end: str | None = None
    extra: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.reject_reason is None and self.k is not None


MSG_TOO_FEW = "Too few usable readings to fit the room model."
MSG_NO_OUTDOOR = "Outdoor temperature unavailable"


def fit_arrays(temps, dt_h, tout, heater, cfg: dict | None = None) -> FitResult:
    """Grid-search fit on aligned arrays (spec §2.1 steps 2–6). Never raises."""
    cfg = cfg or load_config()
    try:
        y = np.asarray(temps, dtype=float).ravel()
        tout = np.asarray(tout, dtype=float).ravel()
        h = (np.asarray(heater, dtype=float).ravel() > 0).astype(float)
        dt_h = np.asarray(dt_h, dtype=float).ravel()
        k_grid = np.asarray(cfg["K_GRID"], dtype=float)
        g_grid_full = np.asarray(cfg["G_GRID"], dtype=float)
    except (TypeError, ValueError, KeyError):
        return FitResult(reject_reason=MSG_TOO_FEW)
    n = y.size
    if n < 3 or tout.size != n or h.size != n or dt_h.size < n - 1 or k_grid.size == 0:
        return FitResult(n=n, reject_reason=MSG_TOO_FEW)
    dt_h = dt_h[: n - 1]
    if not np.all(np.isfinite(tout)):
        return FitResult(n=n, reject_reason=MSG_NO_OUTDOOR)
    if not (np.all(np.isfinite(y)) and np.all(np.isfinite(dt_h)) and np.all(dt_h >= 0)
            and np.all(k_grid > 0)):
        return FitResult(n=n, reject_reason=MSG_TOO_FEW)

    # Step 2: heater term only if heater-on share is within [5 %, 95 %].
    share = float(h.mean())
    lo = float(cfg["HEATER_TERM_MIN_FRACTION"])
    has_heater_term = lo <= share <= 1.0 - lo
    g_grid = g_grid_full if has_heater_term else np.array([0.0])
    p = 2 if has_heater_term else 1
    if n - p <= 0:
        return FitResult(n=n, has_heater_term=has_heater_term, reject_reason=MSG_TOO_FEW)

    # Step 3: SSE on the full (k, g) grid. The model is linear in (T0, T_out, g), so for
    # each k the open-loop trajectory is exactly A_k + g·B_k, where A_k = simulate(g=0)
    # and B_k = simulate(T0=0, T_out=0, g=1). SSE(k, g) is then a quadratic in g,
    # evaluated at every grid g: identical to simulating each (k, g) pair, much faster.
    kcol = k_grid[:, None]
    A = simulate(y[0], dt_h, tout, h, kcol, 0.0)              # (K, n)
    r = A - y[None, :]
    s_rr = np.einsum("kn,kn->k", r, r)
    if has_heater_term:
        B = simulate(0.0, dt_h, np.zeros(n), h, kcol, 1.0)    # (K, n)
        s_rb = np.einsum("kn,kn->k", r, B)
        s_bb = np.einsum("kn,kn->k", B, B)
        gg = g_grid[None, :]
        sse = s_rr[:, None] + 2.0 * gg * s_rb[:, None] + gg * gg * s_bb[:, None]
        sse = np.maximum(sse, 0.0)
    else:
        sse = s_rr[:, None]                                    # (K, 1)

    # Step 4: best (k*, g*). argmin returns the first minimum -> deterministic.
    flat = int(np.argmin(sse))
    ik, ig = divmod(flat, sse.shape[1])
    sse_min = float(sse[ik, ig])
    k_star, g_star = float(k_grid[ik]), float(g_grid[ig])

    # Step 5: plausible k range (best g for each k).
    sse_k = sse.min(axis=1)
    best_g_k = g_grid[np.argmin(sse, axis=1)]
    keep = np.flatnonzero(sse_k <= sse_min * (1.0 + 3.84 / (n - p)))
    i_lo, i_hi = int(keep.min()), int(keep.max())
    k_range_grid = (float(k_grid[i_lo]), float(k_grid[i_hi]))
    # Each grid value stands for the cell up to the midpoints with its neighbours. With
    # ~130+ readings the SSE interval is often narrower than one grid step (≈1.3 % of k),
    # so the raw [min, max] of kept grid values can exclude a true k that lies between
    # two grid points. Report the union of the kept cells instead.
    lo_edge = 0.5 * (k_grid[i_lo - 1] + k_grid[i_lo]) if i_lo > 0 else k_grid[0]
    hi_edge = 0.5 * (k_grid[i_hi] + k_grid[i_hi + 1]) if i_hi < k_grid.size - 1 else k_grid[-1]
    k_range = (float(lo_edge), float(hi_edge))

    # Mean SIZE of the indoor-outdoor gap: a room that is warmer than outdoor at night and cooler
    # in the afternoon is just as informative about k, and a signed mean would let the two cancel.
    mean_diff = float(np.mean(np.abs(y - tout)))
    result = FitResult(k=k_star, g=g_star, k_range=k_range, has_heater_term=has_heater_term,
                       sse=sse_min, n=n, mean_diff_c=mean_diff,
                       extra={"heater_share": share, "p": p, "k_range_grid": k_range_grid,
                              "g_at_k_range": (float(best_g_k[i_lo]), float(best_g_k[i_hi]))})

    # Step 6: rejection rules.
    if ik == 0 or ik == k_grid.size - 1:
        result.reject_reason = (
            f"The fitted cooling rate is at the edge of the search range (k = {k_star:.3f} per hour), "
            "so the readings do not fit the room model."
        )
    elif mean_diff < float(cfg["MIN_INDOOR_OUTDOOR_DIFF_C"]):
        result.reject_reason = (
            f"Indoor and outdoor temperatures were too close (mean difference {mean_diff:.1f} °C, "
            f"below {float(cfg['MIN_INDOOR_OUTDOOR_DIFF_C']):.1f} °C) to learn how fast the room cools."
        )
    return result


def align(readings: list[dict], outdoor_history: list[dict]):
    """Spec §2.1 step 1: (ts, T, tout, h, dt_h) arrays from readings, sorted by time.

    Readings with an unparseable `ts` or non-numeric `temp_c` are dropped.
    """
    rows = []
    for idx, rd in enumerate(readings or []):
        try:
            t = to_epoch_h(rd["ts"])
            temp = float(rd["temp_c"])
            hon = 1.0 if float(rd.get("heater_on") or 0) > 0 else 0.0
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
        if np.isfinite(t) and np.isfinite(temp):
            rows.append((t, idx, temp, hon, rd["ts"]))
    rows.sort(key=lambda r: (r[0], r[1]))
    ts = [r[4] for r in rows]
    t_h = np.array([r[0] for r in rows], dtype=float)
    temps = np.array([r[2] for r in rows], dtype=float)
    heater = np.array([r[3] for r in rows], dtype=float)
    tout = interp_series(outdoor_history, ts, hold_h=OUTDOOR_EDGE_HOLD_H)
    dt_h = np.diff(t_h)
    return ts, temps, tout, heater, dt_h


def fit(readings: list[dict], outdoor_history: list[dict], room: dict | None = None,
        cfg: dict | None = None) -> FitResult:
    """Fit k (and g) to one room's readings (spec §2.1). Never raises.

    `room` is accepted to match the orchestration call in spec §9; the fit itself only
    uses the readings' `heater_on` flags.
    """
    cfg = cfg or load_config()
    try:
        ts, temps, tout, heater, dt_h = align(readings, outdoor_history)
        res = fit_arrays(temps, dt_h, tout, heater, cfg)
        if ts:
            res.fit_start, res.fit_end = ts[0], ts[-1]
        return res
    except Exception:  # defensive: the engine returns a state, never raises
        return FitResult(reject_reason=MSG_TOO_FEW)
