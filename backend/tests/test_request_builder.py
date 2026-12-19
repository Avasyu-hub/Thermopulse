from datetime import timedelta

from common import openmeteo, request_builder as rb, timeutil


def sample_payload():
    times, temps = [], []
    for day in (18, 19, 20, 21):
        for hour in range(24):
            times.append(f"2026-12-{day}T{hour:02d}:00")
            temps.append(10.0 + hour * 0.1)
    temps[5] = None  # Open-Meteo can return gaps
    return {"utc_offset_seconds": 19800, "hourly": {"time": times, "temperature_2m": temps}}


def test_parse_hourly_uses_ist_and_skips_gaps():
    pts = openmeteo.parse_hourly(sample_payload())
    assert len(pts) == 95
    assert pts[0]["ts"] == "2026-12-18T00:00:00+05:30"


def test_night_window_evening_and_after_midnight():
    now = timeutil.parse_ts("2026-12-20T19:00:05+05:30")
    start, end = rb.night_window(now)
    assert timeutil.iso(start) == "2026-12-20T19:00:05+05:30"
    assert timeutil.iso(end) == "2026-12-21T08:00:00+05:30"
    start, end = rb.night_window(timeutil.parse_ts("2026-12-21T03:00:00+05:30"))
    assert timeutil.iso(end) == "2026-12-21T08:00:00+05:30"


def test_build_request_shape():
    now = timeutil.parse_ts("2026-12-20T19:00:05+05:30")
    weather = openmeteo.split(openmeteo.parse_hourly(sample_payload()), now)
    home = {"home_id": "h", "rooms": [{"room_id": "bedroom"}, {"room_id": "inner_room"}]}
    rows = {"bedroom": [{"ts": "2026-12-20T18:00:00+05:30", "temp_c": 20.5, "heater_on": 1},
                        {"ts": "2026-12-20T17:00:00+05:30", "temp_c": 21.0}]}
    req = rb.build_engine_request(home, rows, weather, now)
    assert set(req["readings"]) == {"bedroom", "inner_room"}
    assert [r["ts"] for r in req["readings"]["bedroom"]] == sorted(r["ts"] for r in req["readings"]["bedroom"])
    assert req["readings"]["inner_room"] == []
    assert req["night"]["end"] == "2026-12-21T08:00:00+05:30"
    assert req["forecast"][0]["ts"] == "2026-12-20T19:00:00+05:30"
    assert timeutil.parse_ts(req["forecast"][-1]["ts"]) <= timeutil.parse_ts(req["night"]["end"])
    assert req["config_overrides"] == {}
