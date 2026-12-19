import json
import os
import sys

# let the tests import explainer.py from the folder above
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

import explainer
from explainer import (
    explain,
    template_message,
    find_invalid_numbers,
    accept_model_output,
    model_allowed,
)

MOCK = os.path.join(HERE, "..", "..", "data-mock")


def load(name):
    with open(os.path.join(MOCK, name), encoding="utf-8") as fh:
        return json.load(fh)


# Test 1: template output uses exactly the facts' numbers
def test_template_uses_only_fact_numbers():
    decision = load("decision_home_demo_delhi.json")
    msg = template_message(decision)
    text = msg["subject"] + " " + msg["body"]
    assert find_invalid_numbers(text, decision["alert"]["facts"]) == []
    assert msg["generated_by"] == "template"


# Test 2: the check rejects an invented number
def test_check_rejects_invented_number():
    decision = load("decision_home_demo_delhi.json")
    fake = {
        "subject": "Bedroom may fall to about 12 ┬░C by 06:50 tonight",
        "body": "Facts say 8.5, but this message says 12.",
    }
    assert accept_model_output(fake, decision) is False


# Test 3: safety decisions use the template, warning text word for word
def test_safety_uses_template_verbatim():
    decision = load("decision_home_demo_angithi.json")
    msg = explain(decision)
    assert msg["generated_by"] == "template"
    assert msg["subject"].startswith("Safety warning")
    for warning in decision["safety"]["warnings"]:
        assert warning in msg["body"]
    assert model_allowed(decision) is False


# Test 4: no Bedrock credentials -> template, no exception
def test_no_credentials_falls_back_to_template(monkeypatch):
    for var in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    decision = load("decision_home_demo_delhi.json")
    msg = explain(decision)
    assert msg["generated_by"] == "template"


# Extra: a bad sensor or unknown venting must never say "no action needed"
def test_blocked_cases_never_say_no_action():
    for name in ("decision_home_demo_sensor.json", "decision_home_demo_vent.json"):
        msg = explain(load(name))
        assert "No action needed" not in msg["subject"]
        assert "cannot predict" in msg["subject"]



# Extra: if the AI invents a number, we fall back to the template
def test_bad_ai_output_falls_back(monkeypatch):
    decision = load("decision_home_demo_delhi.json")
    bad = {"subject": "Bedroom may fall to 12 ┬░C", "body": "Cold tonight.", "generated_by": "strands"}
    monkeypatch.setattr(explainer, "strands_message", lambda d: bad)
    assert explain(decision)["generated_by"] == "template"


# Extra: a good AI message is accepted
def test_good_ai_output_is_used(monkeypatch):
    decision = load("decision_home_demo_delhi.json")
    good = {
        "subject": "Bedroom may fall to about 8.5 ┬░C by 06:50",
        "body": "Model estimate: the Bedroom may reach 8.5 ┬░C (range 8.1-9.0 ┬░C). Sleeping in the Inner room is free and keeps it near 10.4 ┬░C.",
        "generated_by": "strands",
    }
    monkeypatch.setattr(explainer, "strands_message", lambda d: good)
    assert explain(decision)["generated_by"] == "strands"
# Regression 1: real demo is already below threshold at night start
def test_real_demo_already_below_at_start():
    decision = load("decision_home_demo_real.json")
    msg = template_message(decision)
    assert "is already below" in msg["body"]
    assert "at 19:00" in msg["body"]


# Regression 2: Delhi falls below later
def test_delhi_demo_will_drop_below_later():
    decision = load("decision_home_demo_delhi.json")
    msg = template_message(decision)
    assert "will drop below" in msg["body"]
    assert "from about 23:10" in msg["body"]


# Regression 3: recommendation says best option
def test_recommendation_says_best_option():
    decision = load("decision_home_demo_delhi.json")
    msg = template_message(decision)
    assert "Best option:" in msg["body"]
    assert "Cheapest option:" not in msg["body"]


# Regression 4: missing fix details do not crash
def test_missing_fix_details_are_handled():
    decision = load("decision_home_demo_delhi.json")
    facts = decision["alert"]["facts"]
    facts["top_fix_label"] = None
    facts["top_fix_min_c"] = None
    facts["top_fix_cost_inr"] = None
    msg = template_message(decision)
    assert "No suitable fix is currently available." in msg["body"]


# Regression 5: sensor explanation is not repeated
def test_sensor_message_avoids_duplicate_explanation():
    decision = load("decision_home_demo_sensor.json")
    msg = template_message(decision)
    assert msg["body"].count("Readings jump suddenly") == 1
    assert "Move the sensor to chest height" in msg["body"]
