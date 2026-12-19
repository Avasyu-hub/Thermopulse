"""Open-Meteo client (free, no key). Returns hourly outdoor temperatures with +05:30 timestamps."""
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from common import timeutil

log = logging.getLogger(__name__)

BASE_URL = "https://api.open-meteo.com/v1/forecast"
IST_OFFSET_SECONDS = 19800


class OpenMeteoError(Exception):
    pass


def build_url(lat, lon):
    params = {
        "latitude": f"{float(lat):.4f}",
        "longitude": f"{float(lon):.4f}",
        "hourly": "temperature_2m",
        "timezone": "Asia/Kolkata",
        "past_days": 2,
        "forecast_days": 2,
    }
    return BASE_URL + "?" + urllib.parse.urlencode(params)


def parse_hourly(payload):
    """Open-Meteo JSON -> [{"ts": ISO +05:30, "temp_c": float}, ...] (hours with no value are skipped)."""
    offset = payload.get("utc_offset_seconds")
    if offset is not None and offset != IST_OFFSET_SECONDS:
        raise OpenMeteoError(f"Unexpected timezone offset {offset}")
    hourly = payload.get("hourly") or {}
    times, temps = hourly.get("time"), hourly.get("temperature_2m")
    if not times or temps is None or len(times) != len(temps):
        raise OpenMeteoError("Unexpected Open-Meteo response shape")
    out = []
    for t, v in zip(times, temps):
        if v is None:
            continue
        dt = datetime.fromisoformat(t).replace(tzinfo=timeutil.IST)
        out.append({"ts": timeutil.iso(dt), "temp_c": round(float(v), 2)})
    return out


def split(points, now):
    """History = hours up to now. Forecast = hours from the current hour onwards."""
    cut = timeutil.floor_hour(now)
    history, forecast = [], []
    for p in points:
        dt = timeutil.parse_ts(p["ts"])
        if dt <= now:
            history.append(p)
        if dt >= cut:
            forecast.append(p)
    return history, forecast


def fetch(lat, lon, now=None, timeout=10, attempts=3):
    """Returns (outdoor_history, forecast). Raises OpenMeteoError if all attempts fail."""
    now = now or timeutil.now_ist()
    url = build_url(lat, lon)
    last = None
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "thermopulse-hackathon/0.1"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            return split(parse_hourly(payload), now)
        except (urllib.error.URLError, TimeoutError, ValueError, OpenMeteoError) as exc:
            last = exc
            log.warning("Open-Meteo attempt %d/%d failed: %s", i + 1, attempts, exc)
            if i < attempts - 1:
                time.sleep(1.5 * (i + 1))
    raise OpenMeteoError(f"Open-Meteo unavailable: {last}")
