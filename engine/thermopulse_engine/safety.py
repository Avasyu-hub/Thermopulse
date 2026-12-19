"""Safety policy S1–S8 (docs/ENGINE_SPEC.md §5). Runs first, before any fitting.

S1–S5 are evaluated here. S6 is applied by fixes.py using
`SafetyResult.fuel_rooms` / `room_has_fuel_heater()`. S7 and S8 are constraints
on the fix catalogue and evidence requests (nothing to evaluate at run time).
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Fixed warning texts: copied character for character from ENGINE_SPEC §5. Do not reword.
W_CHARCOAL = (
    "An indoor charcoal heater (angithi) can produce carbon monoxide, which has no smell "
    "and can kill during sleep. Charcoal-burning heaters should never be used indoors, "
    "even with a window open. THERMOPULSE will not plan around this setup. Please switch "
    "to a safer heat source."
)
W_UNVENTED = (
    "This heater burns fuel and is not vented to the outside, so carbon monoxide can build "
    "up indoors. THERMOPULSE will not plan around this setup."
)
W_VENT_UNKNOWN = (
    "Is this heater vented to the outside through a flue or chimney? We need to know before "
    "giving any advice for this room."
)
W_CO_ALARM = (
    "There is a fuel-burning heater in this home. A certified carbon monoxide alarm is "
    "strongly recommended."
)
# S4 message (spec §5 table, not one of the four W_ texts).
MSG_HEATER_UNKNOWN = "Tell us what kind of heater is used in this room."

FUEL_BURNING = frozenset({"gas", "kerosene", "charcoal", "wood"})
VENTED_FUEL = frozenset({"gas", "kerosene", "wood"})  # S2/S3 types (charcoal is S1)
HEATER_TYPES = frozenset({"none", "electric", "unknown"}) | FUEL_BURNING

REFUSING_RULES = frozenset({"S1", "S2"})
BLOCKING_RULES = frozenset({"S3", "S4"})


def heater_type(room: dict) -> str:
    """The room's heater type; missing or unrecognised values count as "unknown" (S4)."""
    heater = room.get("heater") if isinstance(room, dict) else None
    t = heater.get("type") if isinstance(heater, dict) else None
    return t if isinstance(t, str) and t in HEATER_TYPES else "unknown"


def _vented(room: dict):
    heater = room.get("heater")
    return heater.get("vented") if isinstance(heater, dict) else None


@dataclass
class SafetyResult:
    status: str = "ok"                                   # ok | refused | blocked
    rules_fired: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    recommend_co_alarm: bool = False
    room_rule: dict[str, str] = field(default_factory=dict)     # room_id -> S1..S4
    room_message: dict[str, str] = field(default_factory=dict)  # room_id -> state_message
    fuel_rooms: frozenset[str] = frozenset()             # S6: rooms with a fuel-burning heater

    def room_refused(self, room_id: str) -> bool:
        """True if S1–S4 fired for this room (state planning_refused)."""
        return room_id in self.room_rule

    def room_has_fuel_heater(self, room_id: str) -> bool:
        return room_id in self.fuel_rooms

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "rules_fired": [dict(r) for r in self.rules_fired],
            "warnings": list(self.warnings),
            "recommend_co_alarm": self.recommend_co_alarm,
        }


def evaluate_safety(home: dict) -> SafetyResult:
    """Apply S1–S5 to the home. Rooms are taken in order; S5 (home-level) comes last."""
    home = home if isinstance(home, dict) else {}
    rooms = [r for r in (home.get("rooms") or []) if isinstance(r, dict)]
    res = SafetyResult()
    fuel = set()

    def add_warning(text: str) -> None:
        if text not in res.warnings:
            res.warnings.append(text)

    for room in rooms:
        rid = str(room.get("room_id") or "unknown")
        t = heater_type(room)
        if t in FUEL_BURNING:
            fuel.add(rid)

        rule = msg = None
        if t == "charcoal":
            rule, msg = "S1", W_CHARCOAL
        elif t in VENTED_FUEL:
            vented = _vented(room)
            if vented is False:
                rule, msg = "S2", W_UNVENTED
            elif vented is None:
                rule, msg = "S3", W_VENT_UNKNOWN
        elif t == "unknown":
            rule, msg = "S4", MSG_HEATER_UNKNOWN

        if rule is not None:
            res.rules_fired.append({"rule": rule, "room_id": rid})
            res.room_rule[rid] = rule
            res.room_message[rid] = msg
            add_warning(msg)

    fired = set(res.room_rule.values())
    if fired & REFUSING_RULES:
        res.status = "refused"
    elif fired & BLOCKING_RULES:
        res.status = "blocked"

    # S5: only co_alarm_present == true counts as an alarm; missing or null = no alarm.
    if fuel and home.get("co_alarm_present") is not True:
        res.recommend_co_alarm = True
        res.rules_fired.append({"rule": "S5", "room_id": None})
        add_warning(W_CO_ALARM)

    res.fuel_rooms = frozenset(fuel)
    return res
