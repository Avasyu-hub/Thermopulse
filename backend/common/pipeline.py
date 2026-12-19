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
    return "0.1.0"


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


# ---- demo fixtures ------------------------------------------------------
# Demo homes (is_demo = true) can run from a stored request_<home_id>.json so they do not
# depend on live weather or on 48-hour-old readings. Real homes always run live.

MIN_LIVE_READINGS = 24           # a real-labelled demo home goes live once it has this many real readings
EXCLUDED_LIVE_SOURCES = {"simulated"}
FIXTURE_NOTE = "Demo home: stored readings and weather from a fixture, dates shifted to today."
FIXTURE_REAL_NOTE = "This home's real log is not uploaded yet: the numbers come from mock data."


def _fixture_path(home_id):
    if not re.fullmatch(r"[a-z0-9_]+", home_id or ""):
        return None
    here = os.path.dirname(os.path.abspath(__file__))
    name = f"request_{home_id}.json"
    for path in (os.path.join(here, "..", "data_mock", name),
                 os.path.join(here, "..", "..", "data-mock", name)):
        if os.path.exists(path):
            return path
    return None


def _load_fixture(home_id):
    path = _fixture_path(home_id)
    if not path:
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _shift_iso(value, delta):
    return timeutil.iso(timeutil.parse_ts(value) + delta)


def shift_request_to_today(req, now):
    """Moves every timestamp by a whole number of days so the fixture's 'now' falls on today's date (IST).
    Clock times are kept (a 19:00 run stays a 19:00 run). Returns req unchanged if it is already today."""
    days = (now.date() - timeutil.parse_ts(req["now"]).date()).days
    if days == 0:
        return req
    delta = timedelta(days=days)

    def pts(rows, **extra):
        return [dict(r, ts=_shift_iso(r["ts"], delta)) for r in rows]

    out = dict(req)
    out["now"] = _shift_iso(req["now"], delta)
    out["readings"] = {room: pts(rows) for room, rows in req.get("readings", {}).items()}
    out["outdoor_history"] = pts(req.get("outdoor_history", []))
    out["forecast"] = pts(req.get("forecast", []))
    night = req.get("night") or {}
    out["night"] = {k: _shift_iso(v, delta) for k, v in night.items()}
    return out


def _fixture_request(fixture, home, now, overrides):
    req = dict(shift_request_to_today(fixture, now))
    req["home"] = home  # the stored home config is the source of truth
    req["readings"] = dict(req.get("readings", {}))
    for room in home["rooms"]:
        req["readings"].setdefault(room["room_id"], [])
    if overrides:
        req["config_overrides"] = overrides
    return req


def _mark_fixture_decision(decision, home):
    """Make it visible, inside the Decision itself, that this run used stored demo data."""
    trace = decision.get("trace")
    notes = [FIXTURE_NOTE]
    if home.get("data_label") == "real":
        decision["data_label"] = "simulated"  # mock data must never be shown as real
        notes.append(FIXTURE_REAL_NOTE)
    if isinstance(trace, dict):
        trace["forecast_source"] = "demo_fixture"
        lims = trace.get("limitations")
        if isinstance(lims, list):
            lims.extend(n for n in notes if n not in lims)


def _live_readings(home, now):
    """Last 48 h per room from DynamoDB. For real-labelled homes, simulated rows are dropped."""
    since = timeutil.iso(now - timedelta(hours=request_builder.READINGS_WINDOW_H))
    drop_simulated = home.get("data_label") == "real"
    out = {}
    for room in home["rooms"]:
        rows = ddb.get_readings(home["home_id"], room["room_id"], since)
        if drop_simulated:
            rows = [r for r in rows if r.get("source") not in EXCLUDED_LIVE_SOURCES]
        out[room["room_id"]] = rows
    return out


# ---- the run ------------------------------------------------------------

def _log_line(home_id, decision, input_source):
    rooms = decision.get("rooms") or []
    mins = [r["tonight"]["min_c"] for r in rooms if r.get("tonight") and r["tonight"].get("min_c") is not None]
    log.info(
        "run home=%s rooms=%d states=%s min_c=%s alert=%s engine=%s input=%s",
        home_id, len(rooms), ",".join(r.get("state", "?") for r in rooms),
        f"{min(mins):.1f}" if mins else "-",
        (decision.get("alert") or {}).get("level", "none"),
        decision.get("engine_source", "engine"), input_source,
    )


def run_home(home_id, explain=False, send_alert=False, now=None, overrides=None):
    """Runs one home. Returns the stored item: the Decision plus an optional 'message'."""
    now = now or timeutil.now_ist()
    home = ddb.get_home(home_id)
    if not home:
        raise HomeNotFound(f"Unknown home_id: {home_id}")

    fixture = _load_fixture(home_id) if home.get("is_demo") else None
    if home.get("is_demo") and fixture is None:
        log.warning("home=%s is_demo but has no fixture - running live", home_id)

    readings, use_fixture = None, False
    if fixture is not None:
        if home.get("data_label") == "real":
            readings = _live_readings(home, now)
            best = max((len(rows) for rows in readings.values()), default=0)
            use_fixture = best < MIN_LIVE_READINGS  # not enough real readings yet
        else:
            use_fixture = True

    if use_fixture:
        request = _fixture_request(fixture, home, now, overrides)
    else:
        if readings is None:
            readings = _live_readings(home, now)
        try:
            weather = openmeteo.fetch(home["lat"], home["lon"], now)
        except openmeteo.OpenMeteoError as exc:
            raise WeatherUnavailable(str(exc)) from exc
        request = request_builder.build_engine_request(home, readings, weather, now, overrides)

    decision = get_engine()["run"](request)
    if use_fixture:
        _mark_fixture_decision(decision, home)

    alert = decision.get("alert") or {}
    will_send = bool(send_alert and alert.get("send"))
    message = make_message(decision) if (explain or will_send) else None

    item = dict(decision)
    item.setdefault("home_id", home_id)
    item.setdefault("run_ts", request["now"])
    if message:
        item["message"] = message
    ddb.put_result(item)

    if will_send:
        publish_alert(home_id, decision, message)
    _log_line(home_id, decision, "demo_fixture" if use_fixture else "live")
    return item
