import json
import os
import re
from datetime import datetime

# ---------- Number safety check ----------
# Rule from the README: a message may only contain numbers that
# appear in decision["alert"]["facts"].

TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")
NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def _variants(x):
    """Allowed spellings of a number: 16.0 -> '16.0' and '16'."""
    x = abs(float(x))
    out = {f"{x:.1f}"}
    if x == int(x):
        out.add(str(int(x)))
    return out


def _allowed(facts):
    allowed = set()
    times = set()
    for key in ("min_c", "alert_level_c", "top_fix_min_c"):
        if facts.get(key) is not None:
            allowed |= _variants(facts[key])
    for v in facts.get("min_range_c") or []:
        allowed |= _variants(v)
    if facts.get("top_fix_cost_inr") is not None:
        allowed.add(str(int(facts["top_fix_cost_inr"])))
    for key in ("min_time_local", "below_alert_from_local"):
        t = facts.get(key)
        if t:
            times.add(t)
            times.add(t.lstrip("0"))  # allow 6:50 as well as 06:50
    # digits inside names/labels (e.g. "1 hour longer") are fine
    for key in ("room_name", "top_fix_label"):
        allowed |= set(NUM_RE.findall(facts.get(key) or ""))
    return allowed, times


def find_invalid_numbers(text, facts):
    """Return a list of numbers in `text` that are NOT in `facts`."""
    allowed, times = _allowed(facts)
    bad = [t for t in TIME_RE.findall(text) if t not in times]
    rest = TIME_RE.sub(" ", text)
    bad += [n for n in NUM_RE.findall(rest) if n not in allowed]
    return bad


def within_limits(msg):
    """Subject <= 100 characters, body <= 80 words."""
    return len(msg["subject"]) <= 100 and len(msg["body"].split()) <= 80


def model_allowed(decision):
    """The AI model may only write normal warnings.
    Safety alerts and 'no alert' cases always use the fixed template."""
    alert = decision["alert"]
    return bool(alert.get("send")) and alert.get("level") != "safety"


def accept_model_output(msg, decision):
    """True only if the AI message passes every check."""
    facts = decision["alert"]["facts"]
    text = msg["subject"] + " " + msg["body"]
    if find_invalid_numbers(text, facts):
        return False
    if not within_limits(msg):
        return False
    # README rule: never says the room is "safe"
    if re.search(r"\bsafe", text, re.IGNORECASE):
        return False
    return True


# ---------- Template (works with no AWS) ----------

def _num(x):
    """Show a temperature with 1 decimal, like 15.2"""
    return f"{x:.1f}"


def _room_name(decision, room_id):
    for room in decision.get("rooms", []):
        if room.get("room_id") == room_id:
            return room.get("name", room_id)
    return room_id


def template_message(decision):
    alert = decision["alert"]

    # Rule: no alert -> first check that "no alert" really means "all fine"
    if not alert.get("send"):
        problems = []
        safety = decision.get("safety", {})
        warnings_text = " ".join(safety.get("warnings", []))
        if safety.get("status") == "blocked":
            problems.append(
                warnings_text
                or "THERMOPULSE needs more information about the heating setup."
            )
        for room in decision.get("rooms", []):
            if room.get("state") != "planning_permitted":
                state_msg = (room.get("state_message") or "").strip()
                # skip if the safety warnings already say the same thing
                if state_msg and state_msg in warnings_text:
                    continue
                req = room.get("evidence_request") or {}
                what = (req.get("what") or "").strip()
                why = (req.get("why") or "").strip()

                # Avoid repeating state_message at the start of evidence_request.what.
                if state_msg and what.startswith(state_msg):
                    what = what[len(state_msg):].lstrip()

                parts = [part for part in (state_msg, what, why) if part]
                text = " ".join(parts)
                problems.append(f"{room.get('name', 'A room')}: {text}".strip())
        if problems:
            return {
                "subject": "THERMOPULSE cannot predict tonight yet",
                "body": " ".join(problems)
                + " No prediction was made, so this is not a sign that the room is fine.",
                "generated_by": "template",
            }
        return {
            "subject": "No action needed tonight",
            "body": "THERMOPULSE does not expect any room to fall below your alert level tonight.",
            "generated_by": "template",
        }

    # Rule: safety alerts use the warning text word for word
    if alert.get("level") == "safety":
        room = _room_name(decision, alert.get("room_id"))
        warnings = " ".join(decision["safety"].get("warnings", []))
        return {
            "subject": f"Safety warning for {room}",
            "body": warnings + " THERMOPULSE will not give a heating plan for this room.",
            "generated_by": "template",
        }

    # Normal cold-night warning
    f = alert["facts"]
    lo, hi = f["min_range_c"]

    fix_label = f.get("top_fix_label")
    fix_temp = f.get("top_fix_min_c")
    fix_cost = f.get("top_fix_cost_inr")

    if fix_label is None or fix_temp is None or fix_cost is None:
        recommendation = "No suitable fix is currently available."
    else:
        cost = "free" if fix_cost == 0 else f"Rs {fix_cost}"
        recommendation = (
            f"Best option: {fix_label} "
            f"(about {_num(fix_temp)} °C, {cost})."
        )

    already_below = False
    for room in decision.get("rooms", []):
        if room.get("room_id") == alert.get("room_id"):
            timestamps = room.get("tonight", {}).get("ts", [])
            if timestamps:
                try:
                    start_time = datetime.fromisoformat(
                        timestamps[0]
                    ).strftime("%H:%M")
                    already_below = (
                        start_time == f.get("below_alert_from_local")
                    )
                except (ValueError, TypeError):
                    pass
            break

    if already_below:
        timing = (
            f"is already below your alert level of "
            f"{_num(f['alert_level_c'])} °C at "
            f"{f['below_alert_from_local']}"
        )
    else:
        timing = (
            f"will drop below your alert level of "
            f"{_num(f['alert_level_c'])} °C from about "
            f"{f['below_alert_from_local']}"
        )

    subject = (
        f"{f['room_name']} may fall to about "
        f"{_num(f['min_c'])} °C by {f['min_time_local']} tonight"
    )

    body = (
        f"THERMOPULSE estimates the {f['room_name']} {timing}, "
        f"reaching about {_num(f['min_c'])} °C "
        f"(range {_num(lo)}-{_num(hi)} °C). "
        f"{recommendation} "
        f"This is a model estimate from your room's readings "
        f"and tonight's forecast."
    )

    return {"subject": subject, "body": body, "generated_by": "template"}

# ---------- Strands Agents (AI) version ----------

SYSTEM_PROMPT = """You write a short evening alert for a caregiver about an elderly relative's room temperature tonight.
Use ONLY the numbers and names given in FACTS. Do not add, change, estimate or round any number differently.
Write times exactly as given in FACTS (HH:MM, 24-hour). Do not write times like "6 AM".
Do not give medical advice. Never say the room is "safe". Do not mention carbon monoxide.
Do not add a link or a greeting. No emojis.
Say that this is a model estimate.
Output ONLY JSON, nothing else: {"subject": "<= 100 characters", "body": "<= 80 words, plain, calm, specific: which room, what time, how cold, the cheapest fix"}"""


def strands_message(decision):
    """Ask the AI to write the message. Returns a dict, or None on ANY problem.
    Needs env var TP_BEDROCK_MODEL_ID (and optionally TP_BEDROCK_REGION)."""
    model_id = os.environ.get("TP_BEDROCK_MODEL_ID")
    if not model_id:
        return None
    region = os.environ.get("TP_BEDROCK_REGION", "us-east-1")
    try:
        from strands import Agent
        from strands.models import BedrockModel

        model = BedrockModel(model_id=model_id, region_name=region, temperature=0.2)
        agent = Agent(model=model, system_prompt=SYSTEM_PROMPT, callback_handler=None)
        facts = decision["alert"]["facts"]
        result = agent("FACTS: " + json.dumps(facts, ensure_ascii=False))
        text = str(result)
        start, end = text.find("{"), text.rfind("}")
        data = json.loads(text[start:end + 1])
        return {
            "subject": str(data["subject"]).strip(),
            "body": str(data["body"]).strip(),
            "generated_by": "strands",
        }
    except Exception:
        return None


def explain(decision):
    template = template_message(decision)
    if model_allowed(decision):
        candidate = strands_message(decision)
        if candidate and accept_model_output(candidate, decision):
            return candidate
    return template


# ---------- Quick test when you run this file directly ----------
if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "..", "data-mock", "decision_home_demo_delhi.json")
    with open(path, encoding="utf-8") as fh:
        decision = json.load(fh)

    msg = explain(decision)
    print("SUBJECT:", msg["subject"])
    print("BODY:", msg["body"])
    print("GENERATED BY:", msg["generated_by"])
    print()

    facts = decision["alert"]["facts"]
    good = msg["subject"] + " " + msg["body"]
    print("NUMBER CHECK on real message:", find_invalid_numbers(good, facts) or "OK")

    fake = "Bedroom will fall to 12 °C by 06:50 tonight."
    print("NUMBER CHECK on fake message:", find_invalid_numbers(fake, facts))
