"""DynamoDB helpers: Decimal <-> float conversion plus small get/put/query/batch helpers (CONTRACT section 3)."""
import json
import os
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

from common import timeutil

_resource = None

TABLE_ENV = {
    "homes": ("TABLE_HOMES", "tp_homes"),
    "readings": ("TABLE_READINGS", "tp_readings"),
    "results": ("TABLE_RESULTS", "tp_results"),
}


def _ddb():
    global _resource
    if _resource is None:
        _resource = boto3.resource("dynamodb")
    return _resource


def tbl(kind):
    env, default = TABLE_ENV[kind]
    return _ddb().Table(os.environ.get(env, default))


# ---- Decimal conversion -------------------------------------------------

def to_ddb(obj):
    """Python floats -> Decimal (boto3 rejects float)."""
    return json.loads(json.dumps(obj), parse_float=Decimal)


def from_ddb(obj):
    """Decimal -> int (whole numbers) or float, recursively. DynamoDB drops trailing zeros, so 21.0 comes back as 21."""
    if isinstance(obj, Decimal):
        return int(obj) if obj.as_tuple().exponent >= 0 else float(obj)
    if isinstance(obj, list):
        return [from_ddb(x) for x in obj]
    if isinstance(obj, dict):
        return {k: from_ddb(v) for k, v in obj.items()}
    return obj


# ---- generic helpers ----------------------------------------------------

def get_item(kind, key):
    return from_ddb(tbl(kind).get_item(Key=key).get("Item"))


def put_item(kind, item):
    tbl(kind).put_item(Item=to_ddb(item))


def query_all(kind, key_condition, **kwargs):
    items, start_key = [], None
    while True:
        args = dict(KeyConditionExpression=key_condition, **kwargs)
        if start_key:
            args["ExclusiveStartKey"] = start_key
        resp = tbl(kind).query(**args)
        items.extend(resp.get("Items", []))
        start_key = resp.get("LastEvaluatedKey")
        if not start_key:
            return from_ddb(items)


def scan_all(kind):
    items, start_key = [], None
    while True:
        args = {"ExclusiveStartKey": start_key} if start_key else {}
        resp = tbl(kind).scan(**args)
        items.extend(resp.get("Items", []))
        start_key = resp.get("LastEvaluatedKey")
        if not start_key:
            return from_ddb(items)


def batch_write(kind, items, key_names):
    """Batch put. key_names de-duplicates items with the same key inside one batch."""
    with tbl(kind).batch_writer(overwrite_by_pkeys=list(key_names)) as bw:
        for item in items:
            bw.put_item(Item=to_ddb(item))


# ---- domain helpers -----------------------------------------------------

def get_home(home_id):
    return get_item("homes", {"home_id": home_id})


def put_home(home):
    put_item("homes", home)


def list_homes():
    return scan_all("homes")


def room_key(home_id, room_id):
    return f"{home_id}#{room_id}"


def put_readings(home_id, room_id, source, readings):
    """Store readings (CONTRACT 1b). Returns the number stored."""
    rk = room_key(home_id, room_id)
    items = []
    for r in readings:
        item = {
            "room_key": rk,
            "ts": timeutil.to_ist_iso(r["ts"]),
            "temp_c": round(float(r["temp_c"]), 2),
            "heater_on": int(r.get("heater_on") or 0),
            "source": source,
        }
        if r.get("rh_pct") is not None:
            item["rh_pct"] = round(float(r["rh_pct"]), 2)
        items.append(item)
    batch_write("readings", items, ("room_key", "ts"))
    return len(items)


def get_readings(home_id, room_id, since_iso=None):
    cond = Key("room_key").eq(room_key(home_id, room_id))
    if since_iso:
        cond = cond & Key("ts").gte(since_iso)
    return query_all("readings", cond)


def put_result(item):
    put_item("results", item)


def latest_result(home_id):
    items = query_all("results", Key("home_id").eq(home_id), ScanIndexForward=False, Limit=1)
    return items[0] if items else None
