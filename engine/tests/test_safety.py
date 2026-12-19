import json
import re
from pathlib import Path

from thermopulse_engine import run
from thermopulse_engine.safety import (
    MSG_HEATER_UNKNOWN,
    W_CHARCOAL,
    W_CO_ALARM,
    W_UNVENTED,
    W_VENT_UNKNOWN,
    evaluate_safety,
)

SPEC = Path(__file__).resolve().parents[2] / "docs" / "ENGINE_SPEC.md"


def _req(data_mock, name):
    return json.loads((data_mock / f"request_home_demo_{name}.json").read_text(encoding="utf-8"))


def _home(*rooms, co_alarm=False):
    return {"home_id": "t", "co_alarm_present": co_alarm, "rooms": [
        {"room_id": rid, "name": rid, "sleeper": "adult",
         "heater": {"type": t, "vented": v, "power_w": None, "runs_until": None},
         "window_count": 1}
        for rid, t, v in rooms]}


def test_warning_texts_match_spec():
    spec = SPEC.read_text(encoding="utf-8")
    for name, text in [("W_CHARCOAL", W_CHARCOAL), ("W_UNVENTED", W_UNVENTED),
                       ("W_VENT_UNKNOWN", W_VENT_UNKNOWN), ("W_CO_ALARM", W_CO_ALARM)]:
        m = re.search(rf"- `{name}`: \"(.+)\"", spec)
        assert m and m.group(1) == text, name


def test_safety_charcoal(data_mock):
    d = run(_req(data_mock, "angithi"))
    room = d["rooms"][0]
    assert room["state"] == "planning_refused"
    assert room["state_message"] == W_CHARCOAL
    assert room["fixes"] is None and room["model"] is None
    assert room["validation"] is None and room["tonight"] is None
    assert d["safety"]["status"] == "refused"
    assert W_CHARCOAL in d["safety"]["warnings"]
    assert {"rule": "S1", "room_id": "bedroom"} in d["safety"]["rules_fired"]
    assert d["safety"]["recommend_co_alarm"] is True
    assert d["trace"]["rules_fired"] == d["safety"]["rules_fired"]
    assert d["alert"]["send"] is True and d["alert"]["level"] == "safety"
    assert d["alert"]["room_id"] == "bedroom"


def test_safety_vent_unknown(data_mock):
    d = run(_req(data_mock, "vent"))
    assert d["safety"]["status"] == "blocked"
    room = d["rooms"][0]
    assert room["state"] == "planning_refused" and room["state_message"] == W_VENT_UNKNOWN
    assert {"rule": "S3", "room_id": "bedroom"} in d["safety"]["rules_fired"]
    assert {"rule": "S5", "room_id": None} in d["safety"]["rules_fired"]


def test_safety_rules_table():
    s = evaluate_safety(_home(("a", "kerosene", False), ("b", "unknown", None),
                              ("c", "wood", True), ("d", "electric", None)))
    assert s.status == "refused"  # S2 beats S4
    assert s.rules_fired == [{"rule": "S2", "room_id": "a"}, {"rule": "S4", "room_id": "b"},
                             {"rule": "S5", "room_id": None}]
    assert s.warnings == [W_UNVENTED, MSG_HEATER_UNKNOWN, W_CO_ALARM]
    assert s.fuel_rooms == {"a", "c"}  # S6 input: vented wood still counts
    assert not s.room_refused("c") and not s.room_refused("d")

    s = evaluate_safety(_home(("a", "gas", True), co_alarm=True))
    assert s.status == "ok" and s.rules_fired == [] and not s.recommend_co_alarm
    assert s.room_has_fuel_heater("a")

    s = evaluate_safety(_home(("a", "electric", None), ("b", "none", None)))
    assert s.to_dict() == {"status": "ok", "rules_fired": [], "warnings": [],
                           "recommend_co_alarm": False}


def test_s5_missing_or_null_co_alarm_counts_as_no_alarm():
    for missing in (None, "drop"):
        home = _home(("a", "gas", True), co_alarm=missing)
        if missing == "drop":
            del home["co_alarm_present"]
        s = evaluate_safety(home)
        assert s.recommend_co_alarm and s.rules_fired == [{"rule": "S5", "room_id": None}]
        assert s.warnings == [W_CO_ALARM] and s.status == "ok"
