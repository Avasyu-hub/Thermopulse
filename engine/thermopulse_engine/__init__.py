"""THERMOPULSE engine: EngineRequest -> Decision (docs/CONTRACT.md §4–5).

Orchestration follows docs/ENGINE_SPEC.md §9: safety (S1–S5) first, then per room data
checks, validation and tonight, then fixes (S6) once every room's model is known.
"""
from __future__ import annotations

import re

from .checks import CheckFailure, data_checks
from .config import ENGINE_VERSION, load_config
from .fixes import considered_ids, plan_room, rank_fixes
from .model import FitResult, fit, simulate
from .night import simulate_night
from .safety import SafetyResult, evaluate_safety
from .timeutil import format_ts, parse_ts
from .validate import ValidationResult, model_to_dict, validate

__all__ = [
    "run",
    "simulate",
    "fit",
    "FitResult",
    "data_checks",
    "CheckFailure",
    "validate",
    "ValidationResult",
    "evaluate_safety",
    "simulate_night",
    "SafetyResult",
    "load_config",
    "ENGINE_VERSION",
]

_SLEEPERS = {"elderly", "baby", "adult", "none"}
_LABELS = {"real", "simulated", "mixed"}
LIMITATIONS = [
    "One-zone model: ignores sun, cooking and body heat.",
    "Range includes model fit uncertainty, not forecast error.",
    "Cannot detect carbon monoxide.",
]
PERMITTED_MESSAGE = "Model validated on unseen readings."


def _home_id(home: dict) -> str:
    hid = str(home.get("home_id") or "unknown")
    return hid if re.fullmatch(r"[a-z0-9_]+", hid) else "unknown"


def _room_base(room: dict) -> dict:
    sleeper = room.get("sleeper")
    return {
        "room_id": str(room.get("room_id") or "unknown"),
        "name": str(room.get("name") or room.get("room_id") or "Room"),
        "sleeper": sleeper if sleeper in _SLEEPERS else "none",
        "state": "model_unavailable",
        "state_message": "",
        "model": None,
        "validation": None,
        "tonight": None,
        "fixes": None,
        "evidence_request": None,
    }


def _refused_room(room: dict, safety: SafetyResult) -> dict:
    """S1–S4: planning_refused; model/validation/tonight/fixes stay None."""
    out = _room_base(room)
    out["state"] = "planning_refused"
    out["state_message"] = safety.room_message[out["room_id"]]
    return out


def _evaluate_room(room: dict, readings: list[dict], outdoor_history: list[dict], cfg: dict,
                   ctx: dict) -> dict:
    out = _room_base(room)

    # C1–C5 data checks.
    check = data_checks(readings, outdoor_history, cfg)
    if check is not None:
        out["state"] = check.state
        out["state_message"] = check.state_message
        out["evidence_request"] = check.evidence_request
        return out

    # Validation: 70/30 split, RMSE check, full refit, post-fit outlier check.
    val = validate(readings, outdoor_history, room, cfg)
    out["validation"] = val.validation
    out["model"] = model_to_dict(val.model, val)
    if val.state is not None:
        out["state"] = val.state
        out["state_message"] = val.state_message
        out["evidence_request"] = val.evidence_request
        return out

    # Tonight (ENGINE_SPEC §6). Without a prediction the room cannot be planned.
    tonight, reason = simulate_night(room, val.model, val.rmse_test_c, readings, outdoor_history,
                                     ctx["forecast"], ctx["night"], ctx["home"], cfg)
    if tonight is None:
        out["state"] = "model_unavailable"
        out["state_message"] = reason
        return out

    # Passed checks, validation and tonight -> planning_permitted (ENGINE_SPEC §9).
    # Fixes are filled later, once every room's model is known (move_to needs them).
    out["state"] = "planning_permitted"
    out["state_message"] = PERMITTED_MESSAGE
    out["tonight"] = tonight
    out["fixes"] = []
    ctx["fits"][out["room_id"]] = (room, val.model, readings)
    return out


def _add_fixes(rooms_in: list[dict], rooms_out: list[dict], outdoor_history: list[dict],
               safety: SafetyResult, cfg: dict, ctx: dict) -> tuple[list[str], list[dict]]:
    """Fill `fixes` for every planning_permitted room (ENGINE_SPEC §7, S6)."""
    plans = {}
    for rid, (room, fit_res, rs) in ctx["fits"].items():
        try:
            plan = plan_room(room, fit_res, rs, outdoor_history, ctx["forecast"], ctx["night"], cfg)
        except Exception:
            plan = None
        if plan is not None:
            plans[rid] = plan
    all_ids = [str(r.get("room_id") or "unknown") for r in rooms_in]
    considered, rejected = [], []
    for out in rooms_out:
        rid = out["room_id"]
        if out["state"] != "planning_permitted":
            continue
        for fid in considered_ids(rid, all_ids):
            if fid not in considered:
                considered.append(fid)
        if rid not in plans:
            continue  # keeps fixes = []
        try:
            fixes, rej = rank_fixes(rid, plans, rooms_in, ctx["home"], safety, ctx["night"],
                                    ctx["forecast"], cfg)
        except Exception:
            continue
        out["fixes"] = fixes
        rejected.extend(rej)
    return considered, rejected


def _assemble(req: dict, cfg: dict) -> dict:
    home = req.get("home") if isinstance(req.get("home"), dict) else {}
    rooms_in = [r for r in (home.get("rooms") or []) if isinstance(r, dict)]
    readings = req.get("readings") if isinstance(req.get("readings"), dict) else {}
    outdoor_history = req.get("outdoor_history") if isinstance(req.get("outdoor_history"), list) else []
    now = parse_ts(req.get("now"))
    ctx = {
        "home": home,
        "forecast": req.get("forecast") if isinstance(req.get("forecast"), list) else [],
        "night": req.get("night") if isinstance(req.get("night"), dict) else {},
        "fits": {},
    }
    label = home.get("data_label")

    # Safety first (ENGINE_SPEC §5, §9): refused/blocked rooms are never fitted.
    safety = evaluate_safety(home)
    rooms_out = []
    for room in rooms_in:
        if safety.room_refused(str(room.get("room_id") or "unknown")):
            rooms_out.append(_refused_room(room, safety))
            continue
        rid = str(room.get("room_id") or "")
        rs = readings.get(rid)
        rs_list = rs if isinstance(rs, list) else []
        try:
            rooms_out.append(_evaluate_room(room, rs_list, outdoor_history, cfg, ctx))
        except Exception:  # one bad room must not wipe the others
            out = _room_base(room)
            out["state_message"] = "Prediction unavailable for this room."
            rooms_out.append(out)

    considered, rejected = _add_fixes(rooms_in, rooms_out, outdoor_history, safety, cfg, ctx)

    decision = {
        "engine_version": ENGINE_VERSION,
        "home_id": _home_id(home),
        # Deterministic: the run timestamp is the request's `now`, not the wall clock.
        "run_ts": format_ts(now) if now else "",
        "data_label": label if label in _LABELS else "real",
        "safety": safety.to_dict(),
        "rooms": rooms_out,
        "alert": {"send": False, "room_id": None, "level": "none", "facts": {}},
        "trace": {
            "readings_used": {
                str(r.get("room_id")): len(readings.get(r.get("room_id")) or [])
                if isinstance(readings.get(r.get("room_id")), list) else 0
                for r in rooms_in
            },
            "forecast_source": str(req.get("forecast_source") or "open-meteo"),
            "rules_fired": [dict(r) for r in safety.rules_fired],
            "fixes_considered": considered,
            "fixes_rejected": rejected,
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
