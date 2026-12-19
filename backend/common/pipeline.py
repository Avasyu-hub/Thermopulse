"""The shared run: build request -> engine -> (explain) -> store -> (SNS). Used by api and nightly."""
import importlib
import json
import logging
import os
import re
from datetime import timedelta

import boto3

from common import ddb, openmeteo, request_builder, timeutil

log = logging.getLogger(__name__)


class PipelineError(Exception):
    status = 500


class HomeNotFound(PipelineError):
    status = 404


class WeatherUnavailable(PipelineError):
    status = 502


# ---- engine (M1) --------------------------------------------------------

_engine = None


def _engine_version(mod):
    for name in ("thermopulse_engine.config", "thermopulse_engine"):
        try:
            m = importlib.import_module(name)
        except ImportError:
            continue
        for attr in ("ENGINE_VERSION", "VERSION", "__version__"):
            if hasattr(m, attr):
                return str(getattr(m, attr))
    return "0.1.1"


def _stub_run(request):
    """Used only while thermopulse_engine is not installed: returns the mock Decision."""
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (
        os.path.join(here, "..", "data_mock", "decision_home_demo_real.json"),
        os.path.join(here, "..", "..", "data-mock", "decision_home_demo_real.json"),
    ):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                decision = json.load(f)
            decision["home_id"] = request["home"]["home_id"]
            decision["run_ts"] = request["now"]
            decision["engine_source"] = "stub"
            return decision
    raise PipelineError("Engine is not installed and no stub data was found (data_mock/decision_home_demo_real.json).")


def get_engine():
    global _engine
    if _engine is None:
        try:
            mod = importlib.import_module("thermopulse_engine")
            _engine = {"run": mod.run, "version": _engine_version(mod), "source": "engine"}
        except ModuleNotFoundError as exc:
            if exc.name != "thermopulse_engine":
                raise  # engine IS there but one of its imports (e.g. numpy) is missing: fail loudly
            log.warning("thermopulse_engine not installed - using STUB decision")
            _engine = {"run": _stub_run, "version": "stub", "source": "stub"}
    return _engine


# ---- explainer (M4) -----------------------------------------------------

def _load_explainer():
    for name in ("explainer.explainer", "explainer"):
        try:
            mod = importlib.import_module(name)
        except ModuleNotFoundError as exc:
            log.info("explainer import %s failed: %s", name, exc)
            continue
        if hasattr(mod, "explain"):
            return mod.explain
    return None


def _f(x):
    return "-" if x is None else f"{float(x):.1f}"


def _template_message(decision):
    """Safety net used only if the explainer package is missing or crashes. Numbers come from alert.facts only."""
    alert = decision.get("alert") or {}
    facts = alert.get("facts") or {}
    if alert.get("level") == "safety":
        return {
            "subject": "Safety warning: heating setup cannot be planned",
            "body": "THERMOPULSE cannot plan heating for a room in this home because of its heating setup. "
                    "Please open the dashboard and read the safety warning.",
            "generated_by": "template",
        }
    rng = facts.get("min_range_c") or [None, None]
    room = facts.get("room_name", "A room")
    return {
        "subject": f"{room} may fall to about {_f(facts.get('min_c'))} °C by {facts.get('min_time_local', '-')} tonight",
        "body": (
            f"{room} is predicted to reach about {_f(facts.get('min_c'))} °C "
            f"(range {_f(rng[0])} to {_f(rng[1])} °C) around {facts.get('min_time_local', '-')}. "
            f"It may be below your alert level of {_f(facts.get('alert_level_c'))} °C "
            f"from about {facts.get('below_alert_from_local', '-')}. "
            f"Best fix: {facts.get('top_fix_label', '-')}, about {_f(facts.get('top_fix_min_c'))} °C, "
            f"cost Rs {facts.get('top_fix_cost_inr', '-')}."
        ),
        "generated_by": "template",
    }


def make_message(decision):
    explain = _load_explainer()
    if explain:
        try:
            msg = explain(decision)
            if msg and msg.get("subject") and msg.get("body"):
                return msg
        except Exception:
            log.exception("explainer failed - using template message")
    return _template_message(decision)


# ---- SNS ----------------------------------------------------------------

def _safe_subject(text):
    """SNS email subjects must be ASCII, single-line and under 100 characters."""
    text = text.replace("°C", " C").replace("°", " deg ")
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:99] or "THERMOPULSE alert"


def publish_alert(home_id, decision, message):
    topic = os.environ.get("TP_SNS_TOPIC_ARN")
    if not topic:
        log.warning("TP_SNS_TOPIC_ARN not set - alert not sent")
        return None
    subject, body = message["subject"], message["body"]
    if decision.get("engine_source") == "stub":
        subject = "[TEST stub engine] " + subject
        body = "TEST MESSAGE: the real engine is not installed, these numbers are mock data.\n\n" + body
    base = os.environ.get("TP_AMPLIFY_URL", "").rstrip("/")
    body += f"\n\nDashboard: {base}/?home={home_id}"
    resp = boto3.client("sns").publish(
        TopicArn=topic,
        Subject=_safe_subject(subject),
        Message=body,
        MessageAttributes={"home_id": {"DataType": "String", "StringValue": home_id}},
    )
    return resp.get("MessageId")


# ---- the run ------------------------------------------------------------

def _log_line(home_id, decision):
    rooms = decision.get("rooms") or []
    mins = [r["tonight"]["min_c"] for r in rooms if r.get("tonight") and r["tonight"].get("min_c") is not None]
    log.info(
        "run home=%s rooms=%d states=%s min_c=%s alert=%s engine=%s",
        home_id, len(rooms), ",".join(r.get("state", "?") for r in rooms),
        f"{min(mins):.1f}" if mins else "-",
        (decision.get("alert") or {}).get("level", "none"),
        decision.get("engine_source", "engine"),
    )


def run_home(home_id, explain=False, send_alert=False, now=None, overrides=None):
    """Runs one home. Returns the stored item: the Decision plus an optional 'message'."""
    now = now or timeutil.now_ist()
    home = ddb.get_home(home_id)
    if not home:
        raise HomeNotFound(f"Unknown home_id: {home_id}")

    since = timeutil.iso(now - timedelta(hours=request_builder.READINGS_WINDOW_H))
    readings = {r["room_id"]: ddb.get_readings(home_id, r["room_id"], since) for r in home["rooms"]}

    try:
        weather = openmeteo.fetch(home["lat"], home["lon"], now)
    except openmeteo.OpenMeteoError as exc:
        raise WeatherUnavailable(str(exc)) from exc

    request = request_builder.build_engine_request(home, readings, weather, now, overrides)
    decision = get_engine()["run"](request)

    alert = decision.get("alert") or {}
    will_send = bool(send_alert and alert.get("send"))
    message = make_message(decision) if (explain or will_send) else None

    item = dict(decision)
    item.setdefault("home_id", home_id)
    item.setdefault("run_ts", timeutil.iso(now))
    if message:
        item["message"] = message
    ddb.put_result(item)

    if will_send:
        publish_alert(home_id, decision, message)
    _log_line(home_id, decision)
    return item
