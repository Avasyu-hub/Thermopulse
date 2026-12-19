"""Builds the EngineRequest of CONTRACT section 4."""
from datetime import timedelta

from common import timeutil

READINGS_WINDOW_H = 48


def night_window(now):
    """Night = 19:00 today -> 08:00 tomorrow (local). If now is later than 19:00, start now.
    Between midnight and 08:00 we are already inside tonight's night, so it ends at 08:00 today."""
    today_19 = now.replace(hour=19, minute=0, second=0, microsecond=0)
    if now.hour < 8:
        return now, now.replace(hour=8, minute=0, second=0, microsecond=0)
    start = max(now, today_19)
    end = (today_19 + timedelta(days=1)).replace(hour=8)
    return start, end


def _shape_readings(rows):
    out = [
        {"ts": r["ts"], "temp_c": float(r["temp_c"]), "heater_on": int(r.get("heater_on") or 0)}
        for r in rows
    ]
    out.sort(key=lambda r: r["ts"])
    return out


def _between(points, lo, hi):
    return [p for p in points if lo <= timeutil.parse_ts(p["ts"]) <= hi]


def build_engine_request(home, readings_by_room, weather, now, config_overrides=None):
    """home: stored home config. readings_by_room: {room_id: [stored reading items]}.
    weather: (outdoor_history, forecast) from openmeteo.fetch. now: IST datetime."""
    outdoor_history, forecast = weather
    start, end = night_window(now)
    window_start = now - timedelta(hours=READINGS_WINDOW_H)

    readings = {
        room["room_id"]: _shape_readings(readings_by_room.get(room["room_id"], []))
        for room in home["rooms"]
    }
    return {
        "now": timeutil.iso(now),
        "home": home,
        "readings": readings,
        "outdoor_history": _between(outdoor_history, window_start - timedelta(hours=1), now),
        # From the current hour (not night start), so a mid-day run's night bridge from
        # the last reading to night start has outdoor temperatures to use.
        "forecast": _between(forecast, timeutil.floor_hour(min(now, start)), end),
        "night": {"start": timeutil.iso(start), "end": timeutil.iso(end)},
        "config_overrides": config_overrides or {},
    }
