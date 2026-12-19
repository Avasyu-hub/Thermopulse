"""Time helpers. Everything in THERMOPULSE is IST (+05:30), ISO 8601 (CONTRACT conventions)."""
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def now_ist():
    return datetime.now(IST).replace(microsecond=0)


def parse_ts(value):
    """Parse an ISO string (or datetime) into an IST-aware datetime. Naive input is assumed to be IST."""
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(str(value).strip())
        except ValueError as exc:
            raise ValueError(f"Bad timestamp: {value!r}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt.astimezone(IST)


def iso(dt):
    return dt.astimezone(IST).replace(microsecond=0).isoformat()


def to_ist_iso(value):
    """Normalise any timestamp to '2026-12-19T23:05:00+05:30' so string sort order == time order."""
    return iso(parse_ts(value))


def floor_hour(dt):
    return dt.replace(minute=0, second=0, microsecond=0)
