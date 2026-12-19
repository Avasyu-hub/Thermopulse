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


# Outdoor temperature at reading times may hold the first/last point's value for up to
# this long beyond the series' edges (ENGINE_SPEC §2, §4).
OUTDOOR_EDGE_HOLD_H = 1.0


def _valid_point(p) -> tuple[float, float] | None:
    try:
        x, y = to_epoch_h(p["ts"]), float(p["temp_c"])
    except (TypeError, ValueError, KeyError):
        return None
    return (x, y) if np.isfinite(x) and np.isfinite(y) else None


def merged_outdoor(outdoor_history: list[dict], forecast: list[dict]) -> list[dict]:
    """outdoor_history merged with forecast: deduped by ts (history wins), sorted by time."""
    seen, out = set(), []
    for series in (outdoor_history or [], forecast or []):
        for p in series:
            v = _valid_point(p) if isinstance(p, dict) else None
            if v is not None and v[0] not in seen:
                seen.add(v[0])
                out.append((v[0], p))
    out.sort(key=lambda e: e[0])
    return [p for _, p in out]


def interp_series(series: list[dict], target_ts, tol_h: float = 1e-6,
                  hold_h: float = 0.0) -> np.ndarray:
    """Linear interpolation of an hourly series [{"ts", "temp_c"}] onto `target_ts`.

    With `hold_h` = 0, targets outside the series' time span (or a series with fewer than
    2 valid points) give NaN: no extrapolation. With `hold_h` > 0, a target is covered only
    if a series point lies within `hold_h` hours of it; beyond the edges the edge value is
    held.
    """
    targets = np.array([to_epoch_h(t) for t in target_ts], dtype=float)
    xs, ys = [], []
    for p in series or []:
        v = _valid_point(p)
        if v is not None:
            xs.append(v[0])
            ys.append(v[1])
    if len(xs) < 2:
        return np.full(targets.shape, np.nan)
    xs_a, ys_a = np.array(xs), np.array(ys)
    order = np.argsort(xs_a, kind="stable")
    xs_a, ys_a = xs_a[order], ys_a[order]
    out = np.interp(targets, xs_a, ys_a)
    outside = ~np.isfinite(targets) | (targets < xs_a[0] - tol_h) | (targets > xs_a[-1] + tol_h)
    if hold_h > 0:
        # Covered = a real point within hold_h. This holds edge values up to hold_h beyond
        # the span and refuses to bridge interior gaps wider than 2 * hold_h (e.g. history
        # ending hours before the forecast starts).
        idx = np.clip(np.searchsorted(xs_a, np.nan_to_num(targets)), 1, len(xs_a) - 1)
        nearest = np.minimum(np.abs(targets - xs_a[idx - 1]), np.abs(targets - xs_a[idx]))
        outside = ~np.isfinite(targets) | ~(nearest <= hold_h + tol_h)
    out[outside] = np.nan
    return out
