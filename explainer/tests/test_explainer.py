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
        "subject": "Bedroom may fall to about 12 °C by 06:50 tonight",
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
    bad = {"subject": "Bedroom may fall to 12 °C", "body": "Cold tonight.", "generated_by": "strands"}
    monkeypatch.setattr(explainer, "strands_message", lambda d: bad)
    assert explain(decision)["generated_by"] == "template"


# Extra: a good AI message is accepted
def test_good_ai_output_is_used(monkeypatch):
    decision = load("decision_home_demo_delhi.json")
    good = {
        "subject": "Bedroom may fall to about 8.5 °C by 06:50",
        "body": "Model estimate: the Bedroom may reach 8.5 °C (range 8.1-9.0 °C). Sleeping in the Inner room is free and keeps it near 10.4 °C.",
        "generated_by": "strands",
    }
    monkeypatch.setattr(explainer, "strands_message", lambda d: good)
    assert explain(decision)["generated_by"] == "strands"
    