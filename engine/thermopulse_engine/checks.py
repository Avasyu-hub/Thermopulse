"""Data quality checks C1–C5 (docs/ENGINE_SPEC.md §4).

Checks run in order C1 -> C5; the first failure sets the room state.
Rule S8: evidence requests never ask to switch heating off overnight for elderly or
baby sleepers — only normal logging or sensor placement.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .config import load_config
from .timeutil import OUTDOOR_EDGE_HOLD_H, interp_series, to_epoch_h

GAP_THRESHOLD_H = 0.5          # 30 minutes
JUMP_WINDOW_MIN = 10.0         # <= 10 minutes between readings

MSG_C1 = (
    "Leave the sensor logging every 5 minutes for one more night, "
    "with the room used as normal."
)
MSG_C2 = (
    "The sensor stopped for long periods. Check its power and log one more night."
)
MSG_C3 = "Some readings are impossible. Check the sensor wiring."
MSG_C4 = (
    "Readings jump suddenly. Is the sensor near the heater, a window or in sunlight? "
    "Move it to chest height on an inside wall."
)
MSG_C5 = "Outdoor temperature unavailable."


@dataclass
class CheckFailure:
    state: str
    state_message: str
    evidence_request: dict | None = None
    check_id: str = ""


def data_checks(
    readings: list[dict] | None,
    outdoor_history: list[dict] | None,
    cfg: dict | None = None,
) -> CheckFailure | None:
    """Run checks C1–C5 in order. Returns the first CheckFailure, or None if all pass."""
    cfg = cfg or load_config()
    min_readings = int(cfg["MIN_READINGS"])
    min_span_h = float(cfg["MIN_SPAN_H"])
    max_gap_fraction = float(cfg["MAX_GAP_FRACTION"])
    temp_lo, temp_hi = (float(cfg["TEMP_VALID_RANGE_C"][0]), float(cfg["TEMP_VALID_RANGE_C"][1]))
    jump_c = float(cfg["JUMP_C"])
    jump_max_count = int(cfg["JUMP_MAX_COUNT"])

    # Parse readings preserving original index for deterministic sorting.
    rows: list[tuple[float, int, float, str]] = []
    for idx, rd in enumerate(readings or []):
        try:
            t = to_epoch_h(rd["ts"])
            temp = float(rd["temp_c"])
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
        if np.isfinite(t):
            rows.append((t, idx, temp, str(rd["ts"])))
    rows.sort(key=lambda r: (r[0], r[1]))

    n = len(rows)
    span_h = (rows[-1][0] - rows[0][0]) if n >= 2 else 0.0

    # C1: minimum count and time span.
    if n < min_readings or span_h < min_span_h:
        return CheckFailure(
            state="insufficient_readings",
            state_message="Not enough readings yet.",
            evidence_request={
                "what": MSG_C1,
                "why": (
                    f"Got {n} readings spanning {span_h:.1f} hours; "
                    f"need at least {min_readings} readings over {min_span_h:.1f} hours."
                ),
            },
            check_id="C1",
        )

    # C2: gaps > 30 min summing to > MAX_GAP_FRACTION of span.
    gap_sum = 0.0
    for i in range(n - 1):
        dt_h = rows[i + 1][0] - rows[i][0]
        if dt_h > GAP_THRESHOLD_H:
            gap_sum += dt_h
    if span_h > 0.0 and (gap_sum / span_h) > max_gap_fraction:
        return CheckFailure(
            state="insufficient_readings",
            state_message="The sensor stopped for long periods.",
            evidence_request={
                "what": MSG_C2,
                "why": (
                    f"Gaps over 30 minutes made up {gap_sum / span_h * 100:.0f}% "
                    f"of the {span_h:.1f}-hour log (limit {max_gap_fraction * 100:.0f}%)."
                ),
            },
            check_id="C2",
        )

    # C3: any temp_c outside TEMP_VALID_RANGE_C (-10, 50) or non-finite.
    bad_temps = [r[2] for r in rows if not np.isfinite(r[2]) or r[2] < temp_lo or r[2] > temp_hi]
    if bad_temps:
        return CheckFailure(
            state="inconsistent_readings",
            state_message="Some readings are outside the valid temperature range.",
            evidence_request={
                "what": MSG_C3,
                "why": (
                    f"Found {len(bad_temps)} reading(s) outside "
                    f"{temp_lo:.0f} to {temp_hi:.0f} °C."
                ),
            },
            check_id="C3",
        )

    # C4: > JUMP_MAX_COUNT jumps of > JUMP_C within <= 10 min.
    jumps = 0
    for i in range(n - 1):
        dt_min = (rows[i + 1][0] - rows[i][0]) * 60.0
        if dt_min <= JUMP_WINDOW_MIN + 1e-6 and abs(rows[i + 1][2] - rows[i][2]) > jump_c:
            jumps += 1
    if jumps > jump_max_count:
        return CheckFailure(
            state="inconsistent_readings",
            state_message="Readings jump suddenly.",
            evidence_request={
                "what": MSG_C4,
                "why": (
                    f"Found {jumps} jumps larger than {jump_c:.1f} °C within "
                    f"{JUMP_WINDOW_MIN:.0f} minutes (limit {jump_max_count})."
                ),
            },
            check_id="C4",
        )

    # C5: the outdoor series (outdoor_history merged with forecast by run()) must cover
    # all reading timestamps, holding edge values for up to OUTDOOR_EDGE_HOLD_H.
    ts = [r[3] for r in rows]
    tout = interp_series(outdoor_history or [], ts, hold_h=OUTDOOR_EDGE_HOLD_H)
    if not np.all(np.isfinite(tout)):
        return CheckFailure(
            state="model_unavailable",
            state_message=MSG_C5,
            evidence_request=None,
            check_id="C5",
        )

    return None
