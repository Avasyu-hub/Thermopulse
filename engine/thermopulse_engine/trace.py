"""Alert, trace and final Decision clean-up (docs/ENGINE_SPEC.md §8–9, CONTRACT §5)."""
from __future__ import annotations

import math

import numpy as np

from .safety import REFUSING_RULES, SafetyResult

LIMITATIONS = [
    "One-zone model: ignores sun, cooking and body heat.",
    "Range includes model fit uncertainty, not forecast error.",
    "Cannot detect carbon monoxide.",
]
VULNERABLE = {"elderly", "baby"}
EVIDENCE_STATES = {"insufficient_readings", "inconsistent_readings"}


def _r1(x):
    return None if x is None else round(float(x), 1)


def _local_hhmm(ts):
    """'2026-12-20T06:50:00+05:30' -> '06:50' (timestamps are already IST)."""
    return ts[11:16] if isinstance(ts, str) and len(ts) >= 16 else None


def build_alert(rooms_out: list[dict], safety: SafetyResult, alert_level_c: float) -> dict:
    """§8: safety (S1/S2) beats warning; warning picks the coldest permitted room."""
    for r in rooms_out:
        if safety.room_rule.get(r["room_id"]) in REFUSING_RULES:
            return {"send": True, "room_id": r["room_id"], "level": "safety",
                    "facts": {"room_name": r["name"]}}

    permitted = [(i, r) for i, r in enumerate(rooms_out)
                 if r["state"] == "planning_permitted" and r.get("tonight")]
    if not permitted:
        return {"send": False, "room_id": None, "level": "none", "facts": {}}
    # Lowest min_c; ties -> elderly/baby sleeper first, then room order.
    _, room = min(permitted, key=lambda p: (p[1]["tonight"]["min_c"],
                                            0 if p[1]["sleeper"] in VULNERABLE else 1, p[0]))
    t = room["tonight"]
    if not t["min_c"] < alert_level_c:
        return {"send": False, "room_id": None, "level": "none", "facts": {}}
    top = room["fixes"][0] if room.get("fixes") else None
    return {
        "send": True,
        "room_id": room["room_id"],
        "level": "warning",
        "facts": {
            "room_name": room["name"],
            "min_c": _r1(t["min_c"]),
            "min_range_c": [_r1(v) for v in t["min_range_c"]],
            "min_time_local": _local_hhmm(t["min_ts"]),
            "below_alert_from_local": _local_hhmm(t["below_alert_from"]),
            "alert_level_c": _r1(alert_level_c),
            "top_fix_label": top["label"] if top else None,
            "top_fix_min_c": _r1(top["min_c"]) if top else None,
            "top_fix_cost_inr": int(top["cost_inr"]) if top else None,
        },
    }


def enforce_room_rules(room: dict) -> dict:
    """CONTRACT §5 field rules, applied last so no code path can break them."""
    state = room["state"]
    if state != "planning_permitted":
        room["tonight"] = None
        room["fixes"] = None
        if state != "model_unavailable":
            room["model"] = None
            room["validation"] = None
    if state not in EVIDENCE_STATES:
        room["evidence_request"] = None
    return room


def build_trace(req: dict, rooms_in: list[dict], rooms_out: list[dict], readings: dict,
                safety: SafetyResult, considered: list[str], rejected: list[dict],
                cfg: dict) -> dict:
    refused = {r["room_id"] for r in rooms_out if r["state"] == "planning_refused"}
    used = {}
    for r in rooms_in:
        rid = str(r.get("room_id") or "unknown")
        rs = readings.get(r.get("room_id"))
        used[rid] = 0 if rid in refused or not isinstance(rs, list) else len(rs)
    trace = {
        "readings_used": used,
        "forecast_source": str(req.get("forecast_source") or "open-meteo"),
        "rules_fired": [dict(x) for x in safety.rules_fired],
        "fixes_considered": list(considered),
        "fixes_rejected": list(rejected),
        "thresholds": {
            "min_readings": cfg["MIN_READINGS"],
            "min_span_h": cfg["MIN_SPAN_H"],
            "rmse_max_c": cfg["RMSE_MAX_C"],
            "cold_flag_c": cfg["COLD_FLAG_C"],
        },
        "limitations": list(LIMITATIONS),
    }
    if req.get("forecast_fetched_at"):
        trace["forecast_fetched_at"] = str(req["forecast_fetched_at"])
    return trace


def to_plain(obj):
    """Plain JSON types only: numpy scalars/arrays -> Python, NaN/inf -> None, tuples -> lists."""
    if isinstance(obj, dict):
        return {str(k): to_plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_plain(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [to_plain(v) for v in obj.tolist()]
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if obj is None or isinstance(obj, str):
        return obj
    return str(obj)
