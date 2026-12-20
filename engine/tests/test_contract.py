import copy
import json

import jsonschema
import pytest

from thermopulse_engine import run
from thermopulse_engine.trace import build_alert
from thermopulse_engine.safety import SafetyResult

NAMES = ["real", "delhi", "sensor", "angithi", "vent"]
# Every fact the explainer (explainer/explainer.py) reads for a warning alert.
EXPLAINER_FACTS = {"room_name", "min_c", "min_range_c", "min_time_local", "below_alert_from_local",
                   "alert_level_c", "top_fix_label", "top_fix_min_c", "top_fix_cost_inr"}


def _req(data_mock, name):
    return json.loads((data_mock / f"request_home_demo_{name}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def schema():
    from pathlib import Path
    path = Path(__file__).resolve().parents[2] / "docs" / "decision.schema.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", NAMES)
def test_contract(data_mock, schema, name):
    d = run(_req(data_mock, name))
    jsonschema.validate(d, schema)
    json.dumps(d, allow_nan=False)  # plain JSON: no numpy types, no NaN
    assert d["engine_version"] == "0.1.2"
    assert d["trace"]["limitations"][-1] == "Cannot detect carbon monoxide."
    for room in d["rooms"]:
        if room["state"] != "planning_permitted":
            assert room["tonight"] is None and room["fixes"] is None
        if room["state"] not in ("planning_permitted", "model_unavailable"):
            assert room["model"] is None and room["validation"] is None
        if room["state"] not in ("insufficient_readings", "inconsistent_readings"):
            assert room["evidence_request"] is None
    if d["alert"]["level"] == "warning":
        assert set(d["alert"]["facts"]) == EXPLAINER_FACTS


@pytest.mark.parametrize("name", NAMES)
def test_deterministic(data_mock, name):
    req = _req(data_mock, name)
    before = copy.deepcopy(req)
    a = json.dumps(run(req), sort_keys=True, allow_nan=False)
    b = json.dumps(run(copy.deepcopy(req)), sort_keys=True, allow_nan=False)
    assert a == b
    assert req == before  # run() does not mutate its input


def test_alert_warning_delhi(data_mock):
    d = run(_req(data_mock, "delhi"))
    a = d["alert"]
    assert a["send"] and a["level"] == "warning" and a["room_id"] == "bedroom"
    f = a["facts"]
    bed = next(r for r in d["rooms"] if r["room_id"] == "bedroom")
    assert f["min_c"] == round(bed["tonight"]["min_c"], 1)
    assert f["min_time_local"] == bed["tonight"]["min_ts"][11:16]
    assert f["top_fix_label"] == "Sleep in the Inner room tonight" and f["top_fix_cost_inr"] == 0
    assert f["alert_level_c"] == 16.0


def _room(rid, sleeper, min_c, state="planning_permitted"):
    return {"room_id": rid, "name": rid.title(), "sleeper": sleeper, "state": state, "fixes": [],
            "tonight": {"min_c": min_c, "min_range_c": [min_c - 1, min_c + 1],
                        "min_ts": "2026-12-20T06:00:00+05:30",
                        "below_alert_from": "2026-12-20T01:00:00+05:30"}}


def test_alert_rules():
    s = SafetyResult()
    # tie on min_c -> elderly/baby room wins even if listed second
    a = build_alert([_room("a", "adult", 12.0), _room("b", "baby", 12.0)], s, 16.0)
    assert a["room_id"] == "b" and a["facts"]["top_fix_label"] is None
    # nothing below the alert level -> no alert
    a = build_alert([_room("a", "adult", 16.0)], s, 16.0)
    assert a == {"send": False, "room_id": None, "level": "none", "facts": {}}
    # S1/S2 beats warning; S3 (blocked) alone sends nothing
    s.room_rule = {"x": "S2"}
    a = build_alert([_room("a", "adult", 5.0), _room("x", "adult", 0, "planning_refused")], s, 16.0)
    assert a["level"] == "safety" and a["room_id"] == "x"
    s.room_rule = {"x": "S3"}
    a = build_alert([_room("x", "adult", 0, "planning_refused")], s, 16.0)
    assert a["send"] is False
