import copy
import json

from thermopulse_engine import run
from thermopulse_engine.fixes import REASON_S6

SEALING = {"door_draft_strip", "window_film", "curtain_plus_strip"}
FORBIDDEN_WORDS = ("open", "window open", "all night", "gas", "kerosene", "charcoal", "wood")


def _req(data_mock, name):
    return json.loads((data_mock / f"request_home_demo_{name}.json").read_text(encoding="utf-8"))


def _room(d, rid):
    return next(r for r in d["rooms"] if r["room_id"] == rid)


def test_move_room(data_mock):
    d = run(_req(data_mock, "delhi"))
    bed = _room(d, "bedroom")
    assert bed["fixes"], "expected bedroom fixes"
    top = bed["fixes"][0]
    assert top["fix_id"] == "move_to:inner_room" and top["evidence"] == "measured"
    assert top["cost_inr"] == 0 and top["gain_per_100inr"] is None
    inner = _room(d, "inner_room")
    assert top["min_c"] == inner["tonight"]["min_c"]  # the other room's own model and start
    assert top["gain_c"] >= 0.2


def test_s6_no_sealing(data_mock):
    req = _req(data_mock, "delhi")
    req = copy.deepcopy(req)
    bed = next(r for r in req["home"]["rooms"] if r["room_id"] == "bedroom")
    bed["heater"] = {"type": "gas", "vented": True, "power_w": None, "runs_until": None}
    d = run(req)
    room = _room(d, "bedroom")
    assert room["state"] == "planning_permitted"
    ids = {f["fix_id"] for f in room["fixes"]}
    assert not ids & SEALING
    s6 = {r["fix_id"] for r in d["trace"]["fixes_rejected"]
          if r["room_id"] == "bedroom" and r["reason"] == REASON_S6}
    assert s6 == SEALING
    assert {"rule": "S5", "room_id": None} in d["safety"]["rules_fired"]


def test_fix_rules(data_mock):
    for name in ("delhi", "real"):
        d = run(_req(data_mock, name))
        budget = _req(data_mock, name)["home"]["budget_inr"]
        considered = d["trace"]["fixes_considered"]
        assert {"heavy_curtain", "door_draft_strip", "curtain_plus_strip", "window_film",
                "preheat_1h", "move_to:inner_room", "move_to:bedroom"} == set(considered)
        for room in d["rooms"]:
            fixes = room["fixes"]
            assert len(fixes) <= 4
            for f in fixes:
                assert f["gain_c"] >= 0.2 and f["cost_inr"] <= budget
                assert f["fix_id"] in considered
                assert not any(w in f["label"].lower() for w in FORBIDDEN_WORDS)  # S7
                if f["evidence"] == "assumed":
                    assert "team estimate, not measured" in f["assumption"]
            # free first (largest gain), then gain per ₹100 descending
            free = [f for f in fixes if f["cost_inr"] == 0]
            paid = [f for f in fixes if f["cost_inr"] > 0]
            assert fixes == free + paid
            assert [f["gain_c"] for f in free] == sorted((f["gain_c"] for f in free), reverse=True)
            assert [f["gain_per_100inr"] for f in paid] == sorted(
                (f["gain_per_100inr"] for f in paid), reverse=True)
        # inner room has no window and no heater -> no curtain / film / preheat
        inner = _room(d, "inner_room")
        assert not {f["fix_id"] for f in inner["fixes"]} & {"heavy_curtain", "window_film",
                                                            "curtain_plus_strip", "preheat_1h"}


def test_budget_filters(data_mock):
    req = _req(data_mock, "delhi")
    req["home"]["budget_inr"] = 0
    bed = _room(run(req), "bedroom")
    assert all(f["cost_inr"] == 0 for f in bed["fixes"])
