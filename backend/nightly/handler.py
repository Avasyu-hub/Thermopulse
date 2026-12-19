"""Nightly Lambda: run every home, store the Decision, email the caregiver if the engine says so.
Manual test payloads: {} (all homes) | {"home_id": "home_test"} | {"home_id": "...", "now": "2026-12-20T19:00:00+05:30"}"""
import logging

from common import ddb, pipeline, timeutil

log = logging.getLogger()
log.setLevel(logging.INFO)


def lambda_handler(event, context):
    event = event or {}
    now = timeutil.parse_ts(event["now"]) if event.get("now") else None
    if event.get("home_id"):
        home_ids = [event["home_id"]]
    else:
        home_ids = [h["home_id"] for h in ddb.list_homes()]

    results = []
    for home_id in home_ids:
        try:
            item = pipeline.run_home(home_id, explain=True, send_alert=True, now=now)
            results.append({"home_id": home_id, "ok": True, "alert": (item.get("alert") or {}).get("level")})
        except Exception as exc:  # one bad home must not stop the others
            log.exception("run failed for home=%s", home_id)
            results.append({"home_id": home_id, "ok": False, "error": str(exc)})
    log.info("nightly finished: %d homes, %d failed", len(results), sum(1 for r in results if not r["ok"]))
    return {"homes": len(results), "results": results}
