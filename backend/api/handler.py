"""HTTP API Lambda (API Gateway HTTP API, payload v2). Implements the 8 routes of CONTRACT section 6."""
import base64
import hmac
import json
import logging
import os
import re
from decimal import Decimal

from common import alerts, ddb, pipeline, timeutil

log = logging.getLogger()
log.setLevel(logging.INFO)

ID_RE = re.compile(r"^[a-z0-9_]+$")
SOURCES = {"esp32", "manual", "csv_upload", "simulated"}
HEATER_TYPES = {"none", "electric", "gas", "kerosene", "charcoal", "wood", "unknown"}
SLEEPERS = {"elderly", "baby", "adult", "none"}
DATA_LABELS = {"real", "simulated", "mixed"}
MAX_READINGS = 2000


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def _default(o):
    if isinstance(o, Decimal):
        return int(o) if o.as_tuple().exponent >= 0 else float(o)
    raise TypeError(f"Cannot serialise {type(o)}")


def _resp(status, body):
    return {"statusCode": status, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body, default=_default)}


def _json_body(event):
    raw = event.get("body")
    if not raw:
        return {}
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    try:
        obj = json.loads(raw)
    except ValueError:
        raise ApiError(400, "Body is not valid JSON")
    if not isinstance(obj, dict):
        raise ApiError(400, "Body must be a JSON object")
    return obj


def _check_token(event):
    expected = os.environ.get("TP_TOKEN", "")
    given = (event.get("headers") or {}).get("x-tp-token", "")
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        raise ApiError(401, "Missing or wrong x-tp-token header")


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _check_id(value, what):
    if not isinstance(value, str) or not ID_RE.match(value):
        raise ApiError(400, f"{what} must be lowercase letters, digits and underscores (a-z0-9_)")


def _require_home(home_id):
    home = ddb.get_home(home_id)
    if not home:
        raise ApiError(404, f"Unknown home_id: {home_id}")
    return home


# ---- routes -------------------------------------------------------------

def health(event):
    return 200, {"ok": True, "engine_version": pipeline.get_engine()["version"]}


def post_home(event):
    h = _json_body(event)
    _check_id(h.get("home_id"), "home_id")
    if not _num(h.get("lat")) or not _num(h.get("lon")):
        raise ApiError(400, "lat and lon must be numbers")
    rooms = h.get("rooms")
    if not isinstance(rooms, list) or not rooms:
        raise ApiError(400, "rooms must be a non-empty list")
    seen = set()
    for room in rooms:
        if not isinstance(room, dict):
            raise ApiError(400, "each room must be an object")
        _check_id(room.get("room_id"), "room_id")
        if room["room_id"] in seen:
            raise ApiError(400, f"duplicate room_id {room['room_id']}")
        seen.add(room["room_id"])
        if room.get("sleeper") is not None and room["sleeper"] not in SLEEPERS:
            raise ApiError(400, f"sleeper must be one of {sorted(SLEEPERS)}")
        heater = room.get("heater")
        if heater is not None and heater.get("type") not in HEATER_TYPES:
            raise ApiError(400, f"heater.type must be one of {sorted(HEATER_TYPES)}")
    if h.get("data_label") is not None and h["data_label"] not in DATA_LABELS:
        raise ApiError(400, f"data_label must be one of {sorted(DATA_LABELS)}")
    h.setdefault("timezone", "Asia/Kolkata")
    h.setdefault("alert_level_c", 16.0)
    h.setdefault("co_alarm_present", False)
    h.setdefault("is_demo", False)
    h.setdefault("data_label", "simulated")  # the cautious label when nobody says
    ddb.put_home(h)
    out = {"home_id": h["home_id"]}
    if not h.get("is_demo"):  # demo homes keep the deploy-time subscription (AlertHomeIds)
        out["alerts"] = alerts.subscribe_caregiver(h["home_id"], h.get("caregiver_email"))
    return 200, out


def list_homes(event):
    return 200, [
        {"home_id": h["home_id"], "display_name": h.get("display_name"),
         "is_demo": h.get("is_demo", False), "data_label": h.get("data_label")}
        for h in ddb.list_homes()
    ]


def _mask_email(email):
    """GET routes need no token, so never return a caregiver's full address: "nani.carer@x.com" -> "n***@x.com"."""
    if not isinstance(email, str) or "@" not in email:
        return email
    user, _, domain = email.partition("@")
    return f"{user[:1]}***@{domain}"


def get_home(event):
    home = dict(_require_home(event["pathParameters"]["home_id"]))
    if "caregiver_email" in home:
        home["caregiver_email"] = _mask_email(home["caregiver_email"])
    return 200, home


def post_readings(event):
    b = _json_body(event)
    home = _require_home(b.get("home_id"))
    room_id = b.get("room_id")
    if room_id not in {r["room_id"] for r in home["rooms"]}:
        raise ApiError(400, f"room_id {room_id!r} is not in home {home['home_id']}")
    if b.get("source") not in SOURCES:
        raise ApiError(400, f"source must be one of {sorted(SOURCES)}")
    rows = b.get("readings")
    if not isinstance(rows, list) or not rows:
        raise ApiError(400, "readings must be a non-empty list")
    if len(rows) > MAX_READINGS:
        raise ApiError(400, f"max {MAX_READINGS} readings per request")
    for i, r in enumerate(rows):
        if not isinstance(r, dict) or not _num(r.get("temp_c")):
            raise ApiError(400, f"readings[{i}]: temp_c must be a number")
        try:
            timeutil.parse_ts(r.get("ts"))
        except ValueError:
            raise ApiError(400, f"readings[{i}]: ts must be an ISO 8601 timestamp")
    return 200, {"stored": ddb.put_readings(home["home_id"], room_id, b["source"], rows)}


def get_readings(event):
    home = _require_home(event["pathParameters"]["home_id"])
    qs = event.get("queryStringParameters") or {}
    room_id = qs.get("room_id")
    if room_id not in {r["room_id"] for r in home["rooms"]}:
        raise ApiError(400, "query parameter room_id is required and must be a room of this home")
    since = None
    if qs.get("since"):
        try:  # a '+' in a query string arrives as a space, so put it back
            since = timeutil.to_ist_iso(qs["since"].replace(" ", "+"))
        except ValueError:
            raise ApiError(400, "since must be an ISO 8601 timestamp")
    rows = ddb.get_readings(home["home_id"], room_id, since)
    return 200, [{"ts": r["ts"], "temp_c": r["temp_c"], "heater_on": r.get("heater_on", 0), "source": r.get("source")}
                 for r in rows]


def run_home(event):
    home_id = event["pathParameters"]["home_id"]
    b = _json_body(event)
    now = None
    if b.get("now"):  # optional, for tests and demos: run "as if" at this time
        try:
            now = timeutil.parse_ts(b["now"])
        except ValueError:
            raise ApiError(400, "now must be an ISO 8601 timestamp")
    item = pipeline.run_home(home_id, explain=bool(b.get("explain")), send_alert=bool(b.get("send_alert")),
                             now=now, overrides=b.get("config_overrides") or {})
    return 200, item


def latest(event):
    home_id = event["pathParameters"]["home_id"]
    _require_home(home_id)
    item = ddb.latest_result(home_id)
    if not item:
        raise ApiError(404, "No run yet for this home. Call POST /homes/{home_id}/run first.")
    return 200, item


ROUTES = {
    "GET /health": health,
    "POST /homes": post_home,
    "GET /homes": list_homes,
    "GET /homes/{home_id}": get_home,
    "POST /readings": post_readings,
    "GET /homes/{home_id}/readings": get_readings,
    "POST /homes/{home_id}/run": run_home,
    "GET /homes/{home_id}/latest": latest,
}
WRITE_ROUTES = {"POST /homes", "POST /readings", "POST /homes/{home_id}/run"}


def lambda_handler(event, context):
    route = event.get("routeKey")
    try:
        fn = ROUTES.get(route)
        if fn is None:
            raise ApiError(404, f"No such route: {route}")
        if route in WRITE_ROUTES:
            _check_token(event)
        status, body = fn(event)
        return _resp(status, body)
    except ApiError as e:
        return _resp(e.status, {"error": e.message})
    except pipeline.PipelineError as e:
        log.warning("pipeline error: %s", e)
        return _resp(e.status, {"error": str(e)})
    except Exception:
        log.exception("Unhandled error on %s", route)
        return _resp(500, {"error": "Internal error - see the Lambda logs"})
