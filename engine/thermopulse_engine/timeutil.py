"""Timestamp helpers. All engine timestamps are ISO 8601 with the IST offset (+05:30)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np

IST = timezone(timedelta(hours=5, minutes=30))


def parse_ts(s) -> datetime | None:
    """Parse an ISO timestamp to an aware datetime in IST.

    Naive timestamps are taken as IST. Returns None if `s` cannot be parsed.
    """
    if isinstance(s, datetime):
        dt = s
    else:
        try:
            dt = datetime.fromisoformat(str(s).strip())
        except (TypeError, ValueError):
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt.astimezone(IST)


def format_ts(dt: datetime) -> str:
    """Format as e.g. '2026-12-20T19:00:00+05:30'."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt.astimezone(IST).isoformat(timespec="seconds")


def to_epoch_h(ts) -> float:
    """Hours since the Unix epoch (NaN if unparseable)."""
    dt = parse_ts(ts)
    return float("nan") if dt is None else dt.timestamp() / 3600.0


def hours_between(a, b) -> float:
    """Hours from `a` to `b` (positive if b is later). NaN if either is unparseable."""
    return to_epoch_h(b) - to_epoch_h(a)


def interp_series(series: list[dict], target_ts, tol_h: float = 1e-6) -> np.ndarray:
    """Linear interpolation of an hourly series [{"ts", "temp_c"}] onto `target_ts`.

    Targets outside the series' time span (or a series with fewer than 2 valid points)
    give NaN: no extrapolation.
    """
    targets = np.array([to_epoch_h(t) for t in target_ts], dtype=float)
    xs, ys = [], []
    for p in series or []:
        try:
            x, y = to_epoch_h(p["ts"]), float(p["temp_c"])
        except (TypeError, ValueError, KeyError):
            continue
        if np.isfinite(x) and np.isfinite(y):
            xs.append(x)
            ys.append(y)
    if len(xs) < 2:
        return np.full(targets.shape, np.nan)
    xs_a, ys_a = np.array(xs), np.array(ys)
    order = np.argsort(xs_a, kind="stable")
    xs_a, ys_a = xs_a[order], ys_a[order]
    out = np.interp(targets, xs_a, ys_a)
    outside = ~np.isfinite(targets) | (targets < xs_a[0] - tol_h) | (targets > xs_a[-1] + tol_h)
    out[outside] = np.nan
    return out
