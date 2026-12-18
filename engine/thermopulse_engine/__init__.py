"""THERMOPULSE engine: EngineRequest -> Decision (docs/CONTRACT.md §4–5).

M1.1 skeleton: `run()` returns a Decision with every top-level key. Rooms are
placeholders (state `model_unavailable`) until checks/safety/validation/night/fixes land.
"""
from __future__ import annotations

import re

from .config import ENGINE_VERSION, load_config
from .model import FitResult, fit, simulate
from .timeutil import format_ts, parse_ts

__all__ = ["run", "simulate", "fit", "FitResult", "load_config", "ENGINE_VERSION"]

_SLEEPERS = {"elderly", "baby", "adult", "none"}
_LABELS = {"real", "simulated", "mixed"}
LIMITATIONS = [
    "One-zone model: ignores sun, cooking and body heat.",
    "Range includes model fit uncertainty, not forecast error.",
    "Cannot detect carbon monoxide.",
]
PLACEHOLDER_MESSAGE = "Prediction unavailable for this room (engine not finished yet)."


def _home_id(home: dict) -> str:
    hid = str(home.get("home_id") or "unknown")
    return hid if re.fullmatch(r"[a-z0-9_]+", hid) else "unknown"


def _placeholder_room(room: dict) -> dict:
    sleeper = room.get("sleeper")
    return {
        "room_id": str(room.get("room_id") or "unknown"),
        "name": str(room.get("name") or room.get("room_id") or "Room"),
        "sleeper": sleeper if sleeper in _SLEEPERS else "none",
        "state": "model_unavailable",
        "state_message": PLACEHOLDER_MESSAGE,
        "model": None,
        "validation": None,
        "tonight": None,
        "fixes": None,
        "evidence_request": None,
    }


def _assemble(req: dict, cfg: dict) -> dict:
    home = req.get("home") if isinstance(req.get("home"), dict) else {}
    rooms_in = [r for r in (home.get("rooms") or []) if isinstance(r, dict)]
    readings = req.get("readings") if isinstance(req.get("readings"), dict) else {}
    now = parse_ts(req.get("now"))
    label = home.get("data_label")
    decision = {
        "engine_version": ENGINE_VERSION,
        "home_id": _home_id(home),
        # Deterministic: the run timestamp is the request's `now`, not the wall clock.
        "run_ts": format_ts(now) if now else "",
        "data_label": label if label in _LABELS else "real",
        "safety": {"status": "ok", "rules_fired": [], "warnings": [], "recommend_co_alarm": False},
        "rooms": [_placeholder_room(r) for r in rooms_in],
        "alert": {"send": False, "room_id": None, "level": "none", "facts": {}},
        "trace": {
            "readings_used": {
                str(r.get("room_id")): len(readings.get(r.get("room_id")) or [])
                for r in rooms_in
            },
            "forecast_source": str(req.get("forecast_source") or "open-meteo"),
            "rules_fired": [],
            "fixes_considered": [],
            "fixes_rejected": [],
            "thresholds": {
                "min_readings": cfg["MIN_READINGS"],
                "min_span_h": cfg["MIN_SPAN_H"],
                "rmse_max_c": cfg["RMSE_MAX_C"],
                "cold_flag_c": cfg["COLD_FLAG_C"],
            },
            "limitations": list(LIMITATIONS),
        },
    }
    if req.get("forecast_fetched_at"):
        decision["trace"]["forecast_fetched_at"] = str(req["forecast_fetched_at"])
    return decision


def run(request: dict) -> dict:
    """EngineRequest -> Decision. Never raises on bad input."""
    req = request if isinstance(request, dict) else {}
    try:
        cfg = load_config(req.get("config_overrides"))
        return _assemble(req, cfg)
    except Exception:  # last-resort guard: always return a contract-shaped Decision
        cfg = load_config()
        return _assemble({}, cfg)
