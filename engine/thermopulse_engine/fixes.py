"""Fix catalogue and ranking (docs/ENGINE_SPEC.md §7), with safety rule S6.

S7: the catalogue below is closed. It contains no window-opening fix, no fuel-burning
heater instruction and nothing that leaves a heater on all night; never add one.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .config import load_config
from .model import FitResult
from .night import heater_off_time, night_curves, start_temperature
from .safety import SafetyResult
from .timeutil import parse_ts

SEALING = ("door_draft_strip", "window_film", "curtain_plus_strip")
REASON_S6 = "S6: no sealing fixes in a room with a fuel-burning heater"
MAX_FIXES = 4

# fix_id -> (label, cost_inr, k multiplier). Percentages are team assumptions (spec §7).
K_FIXES = {
    "heavy_curtain": ("Thick curtain on the window", 250, 0.90),
    "door_draft_strip": ("Draft strip under the door", 150, 0.92),
    "curtain_plus_strip": ("Thick curtain + door draft strip", 400, 0.90 * 0.92),
    "window_film": ("Clear plastic sheet over the window", 200, 0.88),
}
CATALOGUE_ORDER = ("heavy_curtain", "door_draft_strip", "curtain_plus_strip", "window_film", "preheat_1h")


@dataclass
class RoomPlan:
    """What fixes.py needs about one planning_permitted room."""
    room: dict
    fit: FitResult
    t0: float          # tonight's start temperature (bridged like night.py)
    min_c: float       # unrounded minimum of tonight's central line

    @property
    def name(self) -> str:
        return str(self.room.get("name") or self.room.get("room_id") or "room")


def plan_room(room: dict, fit: FitResult, readings, outdoor_history, forecast, night,
              cfg: dict) -> RoomPlan | None:
    """Recompute tonight's start temperature and unrounded central minimum for a room."""
    start = parse_ts((night or {}).get("start"))
    if start is None:
        return None
    t0 = start_temperature(readings, outdoor_history, forecast, start, fit.k, cfg)
    if t0 is None:
        return None
    curves = night_curves(room, fit, t0, night, forecast, cfg)
    if curves is None:
        return None
    return RoomPlan(room=room, fit=fit, t0=t0, min_c=float(np.min(curves[1])))


def _window_count(room: dict) -> int:
    try:
        return int(room.get("window_count") or 0)
    except (TypeError, ValueError):
        return 0


def _budget(home: dict) -> float:
    try:
        b = float(home.get("budget_inr"))
        return b if math.isfinite(b) else math.inf
    except (TypeError, ValueError):
        return math.inf


def _central_min(plan: RoomPlan, night, forecast, cfg, k_factor=1.0, extra_heater_h=0.0):
    curves = night_curves(plan.room, plan.fit, plan.t0, night, forecast, cfg,
                          k_factor=k_factor, extra_heater_h=extra_heater_h)
    return None if curves is None else float(np.min(curves[1]))


def considered_ids(room_id: str, all_room_ids: list[str]) -> list[str]:
    return [f"move_to:{rid}" for rid in all_room_ids if rid != room_id] + list(CATALOGUE_ORDER)


def rank_fixes(room_id: str, plans: dict[str, RoomPlan], all_rooms: list[dict], home: dict,
               safety: SafetyResult, night: dict, forecast: list, cfg: dict | None = None):
    """Returns (fixes, rejected) for one planning_permitted room.

    fixes: CONTRACT `rooms[].fixes`, ranked, at most 4.
    rejected: [{"fix_id", "room_id", "reason"}] for every considered fix not shown.
    """
    cfg = cfg or load_config()
    me = plans[room_id]
    room = me.room
    budget = _budget(home)
    tariff = float(cfg["TARIFF_INR_PER_KWH"])
    candidates, rejected = [], []

    def reject(fid, reason):
        rejected.append({"fix_id": fid, "room_id": room_id, "reason": reason})

    def candidate(fid, label, cost, fix_min, evidence, assumption):
        if fix_min is None:
            reject(fid, "Could not simulate this fix tonight.")
            return
        candidates.append({"fix_id": fid, "label": label, "cost_inr": int(cost), "_min": fix_min,
                           "evidence": evidence, "assumption": assumption})

    # move_to:{room}: the other room's own fitted model and its own (bridged) start.
    for other in all_rooms:
        oid = str(other.get("room_id") or "unknown")
        if oid == room_id:
            continue
        fid = f"move_to:{oid}"
        oname = str(other.get("name") or oid)
        if safety.room_refused(oid):
            reject(fid, f"The {oname} is refused by the safety rules.")
        elif oid not in plans:
            reject(fid, f"The {oname} has no validated prediction tonight.")
        else:
            candidate(fid, f"Sleep in the {oname} tonight", 0, plans[oid].min_c, "measured",
                      f"Uses the {oname}'s own learned model.")

    # k-multiplier fixes, with window and S6 conditions.
    has_window = _window_count(room) >= 1
    fuel = safety.room_has_fuel_heater(room_id)
    for fid, (label, cost, factor) in K_FIXES.items():
        if fid in SEALING and fuel:
            reject(fid, REASON_S6)
            continue
        if fid in ("heavy_curtain", "window_film", "curtain_plus_strip") and not has_window:
            reject(fid, "No window in this room.")
            continue
        pct = round((1.0 - factor) * 100)
        candidate(fid, label, cost, _central_min(me, night, forecast, cfg, k_factor=factor),
                  "assumed", f"Assumed {pct}% lower cooling rate (team estimate, not measured).")

    # preheat_1h: electric heater with a learned heater term and runs_until set.
    heater = room.get("heater") if isinstance(room.get("heater"), dict) else {}
    start, end = parse_ts((night or {}).get("start")), parse_ts((night or {}).get("end"))
    off = heater_off_time(room, me.fit, start) if start else None
    if heater.get("type") != "electric":
        reject("preheat_1h", "No electric heater in this room.")
    elif not me.fit.has_heater_term:
        reject("preheat_1h", "No heater-on periods in the readings; heater effect unknown.")
    elif off is None:
        reject("preheat_1h", "Heater switch-off time (runs_until) not set.")
    elif end is not None and (off - end).total_seconds() / 3600.0 >= -1.0:
        # S7: one more hour would keep the heater on to the end of the night.
        reject("preheat_1h", "One more hour would leave the heater on all night.")
    else:
        try:
            power_w = float(heater.get("power_w"))
        except (TypeError, ValueError):
            power_w = math.nan
        if not (math.isfinite(power_w) and power_w > 0):
            reject("preheat_1h", "Heater power unknown, so the running cost cannot be estimated.")
        else:
            cost = round(power_w / 1000.0 * 1.0 * tariff)
            candidate("preheat_1h", "Run the electric heater 1 hour longer", cost,
                      _central_min(me, night, forecast, cfg, extra_heater_h=1.0), "measured",
                      f"Uses the heater effect learned from your readings; electricity at "
                      f"₹{tariff:g}/kWh (assumed).")

    # Filter: gain >= MIN_FIX_GAIN_C and cost <= budget.
    min_gain = float(cfg["MIN_FIX_GAIN_C"])
    kept = []
    for c in candidates:
        gain = c["_min"] - me.min_c
        if gain < min_gain:
            reject(c["fix_id"], f"Gain {gain:.2f} °C is below {min_gain:g} °C.")
        elif c["cost_inr"] > budget:
            reject(c["fix_id"], f"Cost ₹{c['cost_inr']} is over the budget of ₹{budget:g}.")
        else:
            c["_gain"] = gain
            kept.append(c)

    # Order: free fixes first (largest gain), then gain per ₹100 descending; fix_id breaks ties.
    def key(c):
        if c["cost_inr"] == 0:
            return (0, -c["_gain"], c["fix_id"])
        return (1, -c["_gain"] / c["cost_inr"], c["fix_id"])

    kept.sort(key=key)
    for c in kept[MAX_FIXES:]:
        reject(c["fix_id"], f"Not in the top {MAX_FIXES} fixes.")

    fixes = []
    for c in kept[:MAX_FIXES]:
        gain = c["_gain"]
        fixes.append({
            "fix_id": c["fix_id"],
            "label": c["label"],
            "cost_inr": c["cost_inr"],
            "min_c": round(c["_min"], 2),
            "gain_c": round(gain, 2),
            "gain_per_100inr": None if c["cost_inr"] == 0 else round(gain / c["cost_inr"] * 100, 2),
            "evidence": c["evidence"],
            "assumption": c["assumption"],
        })
    return fixes, rejected
