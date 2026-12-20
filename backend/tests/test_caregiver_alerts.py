"""POST /homes subscribes the home's caregiver email to the alert topic, filtered to that home."""
import json
import os

import pytest

boto3 = pytest.importorskip("boto3")
moto = pytest.importorskip("moto")


@pytest.fixture
def aws(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x")
    with moto.mock_aws():
        topic = boto3.client("sns").create_topic(Name="thermopulse-alerts")["TopicArn"]
        monkeypatch.setenv("TP_SNS_TOPIC_ARN", topic)
        yield topic


def _subs(topic):
    return boto3.client("sns").list_subscriptions_by_topic(TopicArn=topic)["Subscriptions"]


def _policy(arn):
    a = boto3.client("sns").get_subscription_attributes(SubscriptionArn=arn)["Attributes"]
    return json.loads(a.get("FilterPolicy") or "{}")


def test_new_home_subscribes_its_caregiver(aws):
    from common import alerts
    assert alerts.subscribe_caregiver("nani_home", "nani.carer@example.com") in ("confirmation_email_sent", "subscribed")
    subs = _subs(aws)
    assert len(subs) == 1 and subs[0]["Endpoint"] == "nani.carer@example.com" and subs[0]["Protocol"] == "email"


def test_same_email_second_home_extends_filter_not_duplicate(aws):
    from common import alerts
    alerts.subscribe_caregiver("home_a", "carer@example.com")
    arn = _subs(aws)[0]["SubscriptionArn"]
    if not arn.startswith("arn:"):
        pytest.skip("subscription still pending in this moto version")
    assert alerts.subscribe_caregiver("home_b", "carer@example.com") == "subscribed"
    assert len(_subs(aws)) == 1
    assert sorted(_policy(arn)["home_id"]) == ["home_a", "home_b"]


def test_bad_or_missing_email_and_no_topic_never_raise(aws, monkeypatch):
    from common import alerts
    assert alerts.subscribe_caregiver("h", "") == "no_valid_email"
    assert alerts.subscribe_caregiver("h", "not-an-email") == "no_valid_email"
    monkeypatch.delenv("TP_SNS_TOPIC_ARN")
    assert alerts.subscribe_caregiver("h", "a@b.co") == "alerts_not_configured"
    assert _subs(aws) == []


def test_post_homes_returns_alert_status_and_skips_demo(aws, monkeypatch):
    from api import handler
    monkeypatch.setattr(handler.ddb, "put_home", lambda h: None)
    base = {"lat": 22.5, "lon": 88.3, "rooms": [{"room_id": "bedroom", "name": "Bedroom"}],
            "caregiver_email": "x@example.com"}
    status, body = handler.post_home({"body": json.dumps({**base, "home_id": "real_home"})})
    assert status == 200 and body["alerts"] in ("confirmation_email_sent", "subscribed")
    status, body = handler.post_home({"body": json.dumps({**base, "home_id": "demo_home", "is_demo": True})})
    assert status == 200 and "alerts" not in body
    assert len(_subs(aws)) == 1


def test_get_home_masks_caregiver_email(monkeypatch):
    from api import handler
    monkeypatch.setattr(handler, "_require_home", lambda hid: {"home_id": hid, "caregiver_email": "nani.carer@example.com"})
    status, body = handler.get_home({"pathParameters": {"home_id": "h"}})
    assert status == 200 and body["caregiver_email"] == "n***@example.com"
