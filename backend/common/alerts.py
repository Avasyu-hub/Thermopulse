"""Caregiver email subscriptions (CONTRACT section 8).

Each home's alerts are published to one SNS topic with a `home_id` message attribute. Every caregiver
email gets its own subscription whose filter policy lists the homes it should hear about, so a home
added from the dashboard emails *its* caregiver. SNS sends the caregiver a one-time "Confirm
subscription" email first; until they click it, nothing is delivered (that is AWS's anti-spam rule).
"""
import json
import logging
import os
import re

import boto3

log = logging.getLogger()

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _topic():
    return os.environ.get("TP_SNS_TOPIC_ARN")


def _find_subscription(sns, topic, email):
    paginator = sns.get_paginator("list_subscriptions_by_topic")
    for page in paginator.paginate(TopicArn=topic):
        for sub in page.get("Subscriptions", []):
            if sub.get("Protocol") == "email" and sub.get("Endpoint", "").lower() == email.lower():
                return sub
    return None


def subscribe_caregiver(home_id, email):
    """Make sure `email` receives alerts for `home_id`. Returns a short status string, never raises."""
    topic = _topic()
    if not topic:
        return "alerts_not_configured"
    if not email or not EMAIL_RE.match(str(email)):
        return "no_valid_email"
    sns = boto3.client("sns")
    try:
        existing = _find_subscription(sns, topic, email)
        if existing is None:
            resp = sns.subscribe(
                TopicArn=topic, Protocol="email", Endpoint=email, ReturnSubscriptionArn=True,
                Attributes={"FilterPolicy": json.dumps({"home_id": [home_id]})},
            )
            log.info("subscribed caregiver for home=%s (pending confirmation)", home_id)
            return "confirmation_email_sent" if resp.get("SubscriptionArn") else "subscribe_failed"

        arn = existing.get("SubscriptionArn", "")
        if not arn.startswith("arn:"):  # "PendingConfirmation": cannot change it until confirmed
            return "confirmation_pending"
        attrs = sns.get_subscription_attributes(SubscriptionArn=arn).get("Attributes", {})
        policy = json.loads(attrs.get("FilterPolicy") or "{}")
        homes = policy.get("home_id") or []
        if not isinstance(homes, list):
            homes = [homes]
        if home_id not in homes:
            policy["home_id"] = homes + [home_id]
            sns.set_subscription_attributes(
                SubscriptionArn=arn, AttributeName="FilterPolicy", AttributeValue=json.dumps(policy))
        return "subscribed"
    except Exception:  # alerts must never break creating a home
        log.exception("could not subscribe caregiver for home=%s", home_id)
        return "subscribe_failed"
