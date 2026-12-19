#!/usr/bin/env python3
"""Generate schema-valid MOCK data for THERMOPULSE day-1 development.

Writes to data-mock/:
  homes.json                      list for the home switcher
  home_<id>.json                  home configs (CONTRACT §2)
  readings_<id>.csv               simulated sensor readings (CONTRACT §1a)
  request_<id>.json               EngineRequest (CONTRACT §4)  -> input for M1's engine tests
  decision_<id>.json              MOCK Decision (CONTRACT §5)  -> input for M3's UI and M4's explainer

IMPORTANT: decision_*.json are produced here from the TRUE simulation parameters, not by the
real engine. They exist only so the UI and explainer can be built before the engine is ready.
Every value is labelled data_label = "simulated". Replace with real engine output as soon as M1.9 is done.

Usage:  python scripts/make_mock_data.py   (Python 3.12, numpy)
"""
from __future__ import annotations

import csv
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

IST = timezone(timedelta(hours=5, minutes=30))
OUT = Path(__file__).resolve().parent.parent / "data-mock"
RNG = np.random.default_rng(42)

LOG_START = datetime(2026, 12, 18, 21, 0, tzinfo=IST)   # mock "last night"
LOG_END = datetime(2026, 12, 19, 8, 0, tzinfo=IST)
NOW = datetime(2026, 12, 19, 19, 0, tzinfo=IST)          # evening run
NIGHT_END = datetime(2026, 12, 20, 8, 0, tzinfo=IST)
STEP = timedelta(minutes=5)

CITIES = {
    "kolkata": {"lat": 22.5726, "lon": 88.3639, "tmin": 13.0, "tmax": 25.0},
    "delhi": {"lat": 28.6139, "lon": 77.2090, "tmin": 6.0, "tmax": 19.0},
}


def iso(t: datetime) -> str:
    return t.isoformat(timespec="seconds")


def outdoor(t: datetime, city: str) -> float:
    """Smooth daily cycle: minimum ~06:00, maximum ~14:00 (simple sinusoid, mock only)."""
    c = CITIES[city]
    h = t.hour + t.minute / 60
    phase = math.cos((h - 14.0) / 24.0 * 2 * math.pi)  # 1 at 14:00, -1 at 02:00
    # skew so the minimum sits nearer 06:00
    phase = math.cos((h - 14.0) / 24.0 * 2 * math.pi + 0.35 * math.sin((h - 14.0) / 24.0 * 2 * math.pi))
    mid, amp = (c["tmax"] + c["tmin"]) / 2, (c["tmax"] - c["tmin"]) / 2
    return round(mid + amp * phase, 2)


def hourly(city: str, start: datetime, end: datetime) -> list[dict]:
    t = start.replace(minute=0, second=0)
    out = []
    while t <= end:
        out.append({"ts": iso(t), "temp_c": outdoor(t, city)})
        t += timedelta(hours=1)
    return out


def simulate(t0: datetime, t1: datetime, step: timedelta, temp0: float, k: float, g: float,
             city: str, heater_on_fn) -> tuple[list[datetime], np.ndarray, list[int]]:
    ts, temps, hs = [], [], []
    t, T = t0, temp0
    dt_h = step.total_seconds() / 3600
    while t <= t1:
        h = 1 if heater_on_fn(t) else 0
        ts.append(t); temps.append(T); hs.append(h)
        tout = outdoor(t, city)
        teq = tout + (g * h / k if k > 0 else 0)
        T = teq + (T - teq) * math.exp(-k * dt_h)
        t += step
    return ts, np.array(temps), hs


def heater_window(start_hm: str | None, end_hm: str | None):
    if not start_hm or not end_hm:
        return lambda t: False
    sh, sm = map(int, start_hm.split(":")); eh, em = map(int, end_hm.split(":"))
    def f(t: datetime) -> bool:
        m = t.hour * 60 + t.minute
        return sh * 60 + sm <= m < eh * 60 + em
    return f


# ---------------------------------------------------------------------------------------------
# Home definitions
# ---------------------------------------------------------------------------------------------
def room(room_id, name, sleeper, htype="none", vented=None, power=None, runs_until=None, windows=1):
    return {"room_id": room_id, "name": name, "sleeper": sleeper,
            "heater": {"type": htype, "vented": vented, "power_w": power, "runs_until": runs_until},
            "window_count": windows}


HOMES = {
    "home_demo_real": {
        "display_name": "Our room, Kolkata (mock until real log arrives)", "city": "kolkata",
        "rooms": [room("bedroom", "Bedroom", "elderly", "electric", None, 1000, "21:00", 1),
                  room("inner_room", "Inner room", "none", windows=0)],
        "truth": {"bedroom": {"k": 0.22, "g": 3.0, "T0": 21.5, "heater": ("21:00", "22:00")},
                  "inner_room": {"k": 0.11, "g": 0.0, "T0": 22.5, "heater": (None, None)}},
        "co_alarm": False, "scenario": "clean",
    },
    "home_demo_delhi": {
        "display_name": "Dadi's home, Delhi (room models from our room, Delhi forecast)", "city": "delhi",
        "rooms": [room("bedroom", "Bedroom", "elderly", "electric", None, 1000, "21:00", 1),
                  room("inner_room", "Inner room", "none", windows=0)],
        "truth": {"bedroom": {"k": 0.22, "g": 3.0, "T0": 19.0, "heater": ("21:00", "22:00")},
                  "inner_room": {"k": 0.11, "g": 0.0, "T0": 19.5, "heater": (None, None)}},
        "co_alarm": False, "scenario": "clean",
    },
    "home_demo_sensor": {
        "display_name": "Test home: sensor next to heater (simulated)", "city": "delhi",
        "rooms": [room("bedroom", "Bedroom", "elderly", "electric", None, 1500, "23:00", 1)],
        "truth": {"bedroom": {"k": 0.25, "g": 4.0, "T0": 16.0, "heater": ("21:00", "23:00")}},
        "co_alarm": False, "scenario": "jumpy",
    },
    "home_demo_angithi": {
        "display_name": "Test home: charcoal heater indoors (simulated)", "city": "delhi",
        "rooms": [room("bedroom", "Bedroom", "elderly", "charcoal", False, None, None, 1)],
        "truth": {"bedroom": {"k": 0.25, "g": 0.0, "T0": 15.0, "heater": (None, None)}},
        "co_alarm": False, "scenario": "clean",
    },
    "home_demo_vent": {
        "display_name": "Test home: gas heater, venting unknown (simulated)", "city": "delhi",
        "rooms": [room("bedroom", "Bedroom", "elderly", "gas", None, None, None, 1)],
        "truth": {"bedroom": {"k": 0.25, "g": 0.0, "T0": 15.0, "heater": (None, None)}},
        "co_alarm": False, "scenario": "clean",
    },
}

W_CHARCOAL = ("An indoor charcoal heater (angithi) can produce carbon monoxide, which has no smell and can kill "
              "during sleep. Charcoal-burning heaters should never be used indoors, even with a window open. "
              "THERMOPULSE will not plan around this setup. Please switch to a safer heat source.")
W_VENT_UNKNOWN = ("Is this heater vented to the outside through a flue or chimney? We need to know before giving "
                  "any advice for this room.")
W_CO_ALARM = ("There is a fuel-burning heater in this home. A certified carbon monoxide alarm is strongly "
              "recommended.")
LIMITATIONS = ["One-zone model: ignores sun, cooking and body heat.",
               "Range includes model fit uncertainty, not forecast error.",
               "Cannot detect carbon monoxide."]
THRESHOLDS = {"min_readings": 24, "min_span_h": 2, "rmse_max_c": 1.0, "cold_flag_c": 18.0}
ALERT_LEVEL = 16.0
BUDGET = 2000


def r2(x): return None if x is None else round(float(x), 2)


def r1(x): return None if x is None else round(float(x), 1)


# ---------------------------------------------------------------------------------------------
def build_home(home_id: str, spec: dict) -> dict:
    c = CITIES[spec["city"]]
    return {"home_id": home_id, "display_name": spec["display_name"], "lat": c["lat"], "lon": c["lon"],
            "timezone": "Asia/Kolkata", "caregiver_email": "caregiver@example.com",
            "alert_level_c": ALERT_LEVEL, "budget_inr": BUDGET, "co_alarm_present": spec["co_alarm"],
            "rooms": spec["rooms"], "is_demo": True, "data_label": "simulated"}


def make_readings(spec: dict) -> dict[str, list[dict]]:
    out = {}
    for rid, tr in spec["truth"].items():
        hfn = heater_window(*tr["heater"])
        ts, temps, hs = simulate(LOG_START, LOG_END, STEP, tr["T0"], tr["k"], tr["g"], spec["city"], hfn)
        noisy = temps + RNG.normal(0, 0.1, len(temps))
        if spec["scenario"] == "jumpy":   # sensor beside the heater: spikes while heater cycles
            for i in range(len(noisy)):
                if hs[i] and i % 3 == 0:
                    noisy[i] += RNG.uniform(2.5, 4.0)
        noisy = np.round(noisy, 1)        # DHT22 resolution
        out[rid] = [{"ts": iso(t), "temp_c": float(v), "rh_pct": float(round(55 + RNG.normal(0, 2), 1)),
                     "heater_on": int(h)} for t, v, h in zip(ts, noisy, hs)]
    return out


def tonight_series(spec, rid, k, g, start_temp, runs_until):
    hfn = heater_window("19:00", runs_until) if (g > 0 and runs_until) else (lambda t: False)
    ts, temps, _ = simulate(NOW, NIGHT_END, timedelta(minutes=10), start_temp, k, g, spec["city"], hfn)
    return ts, temps


def first_below(ts, temps, level):
    for t, v in zip(ts, temps):
        if v < level:
            return iso(t)
    return None


def mock_decision(home_id: str, spec: dict, home: dict, readings: dict) -> dict:
    rooms_out, rules, warnings = [], [], []
    status, recommend_co = "ok", False
    fuel = {"gas", "kerosene", "charcoal", "wood"}
    if any(r["heater"]["type"] in fuel for r in home["rooms"]) and not home["co_alarm_present"]:
        recommend_co = True
        rules.append({"rule": "S5", "room_id": None})
    permitted = {}
    for rm in home["rooms"]:
        rid, ht = rm["room_id"], rm["heater"]["type"]
        base = {"room_id": rid, "name": rm["name"], "sleeper": rm["sleeper"], "model": None,
                "validation": None, "tonight": None, "fixes": None, "evidence_request": None}
        if ht == "charcoal":
            status = "refused"; rules.append({"rule": "S1", "room_id": rid}); warnings.append(W_CHARCOAL)
            rooms_out.append({**base, "state": "planning_refused", "state_message": W_CHARCOAL}); continue
        if ht in {"gas", "kerosene", "wood"} and rm["heater"]["vented"] is None:
            status = "blocked" if status == "ok" else status
            rules.append({"rule": "S3", "room_id": rid}); warnings.append(W_VENT_UNKNOWN)
            rooms_out.append({**base, "state": "planning_refused", "state_message": W_VENT_UNKNOWN}); continue
        if spec["scenario"] == "jumpy":
            rooms_out.append({**base, "state": "inconsistent_readings",
                              "state_message": "Readings jump suddenly while the heater runs.",
                              "evidence_request": {"what": "Move the sensor to chest height on an inside wall, away from the heater, windows and sunlight.",
                                                   "why": "Readings jumped by more than 2 °C within minutes several times, which a room does not do."}})
            continue
        tr = spec["truth"][rid]
        rs = readings[rid]
        n = len(rs); n_train = int(n * 0.7)
        meas = np.array([x["temp_c"] for x in rs])
        # mock "validation": truth simulation from first test point (+ tiny noise) vs measured
        hfn = heater_window(*tr["heater"])
        t_split = datetime.fromisoformat(rs[n_train]["ts"])
        vts, vpred, _ = simulate(t_split, LOG_END, STEP, meas[n_train], tr["k"], tr["g"], spec["city"], hfn)
        vpred = vpred[: n - n_train]
        rmse = float(np.sqrt(np.mean((vpred - meas[n_train:]) ** 2)))
        k, g = tr["k"], tr["g"]
        model = {"k_per_h": r2(k), "k_range": [r2(k * 0.9), r2(k * 1.1)], "g_c_per_h": r2(g),
                 "has_heater_term": g > 0, "n_train": n_train, "n_test": n - n_train,
                 "rmse_test_c": r2(rmse), "fit_start": rs[0]["ts"], "fit_end": rs[-1]["ts"]}
        validation = {"ts": [iso(t) for t in vts[: n - n_train]], "measured_c": [r2(v) for v in meas[n_train:]],
                      "predicted_c": [r2(v) for v in vpred]}
        start_temp = tr["T0"] if home_id == "home_demo_delhi" else float(meas[-1])
        ts, central = tonight_series(spec, rid, k, g, start_temp, rm["heater"]["runs_until"])
        _, lo = tonight_series(spec, rid, k * 1.1, g, start_temp, rm["heater"]["runs_until"])
        _, hi = tonight_series(spec, rid, k * 0.9, g, start_temp, rm["heater"]["runs_until"])
        lo, hi = lo - rmse, hi + rmse
        imin = int(np.argmin(central))
        tonight = {"ts": [iso(t) for t in ts], "predicted_c": [r2(v) for v in central],
                   "lower_c": [r2(v) for v in lo], "upper_c": [r2(v) for v in hi],
                   "min_c": r2(central[imin]), "min_range_c": [r2(lo.min()), r2(hi.min())],
                   "min_ts": iso(ts[imin]), "below_alert_from": first_below(ts, central, ALERT_LEVEL),
                   "below_18_from": first_below(ts, central, 18.0),
                   "hours_below_18": r1(sum(1 for v in central if v < 18.0) * 10 / 60)}
        permitted[rid] = {"k": k, "g": g, "start": start_temp, "rm": rm, "min": float(central[imin])}
        rooms_out.append({**base, "state": "planning_permitted", "state_message": "Prediction available.",
                          "model": model, "validation": validation, "tonight": tonight})

    # fixes (mock, same catalogue as ENGINE_SPEC §7)
    rejected = []
    for r in rooms_out:
        if r["state"] != "planning_permitted":
            continue
        me = permitted[r["room_id"]]
        cands = []
        for oid, other in permitted.items():
            if oid == r["room_id"]:
                continue
            _, oc = tonight_series(spec, oid, other["k"], other["g"], other["start"], other["rm"]["heater"]["runs_until"])
            cands.append(("move_to:" + oid, f"Sleep in the {other['rm']['name']} tonight", 0, float(oc.min()),
                          "measured", f"Uses the {other['rm']['name']}'s own learned model."))
        for fid, label, cost, factor in [("heavy_curtain", "Thick curtain on the window", 250, 0.90),
                                         ("door_draft_strip", "Draft strip under the door", 150, 0.92),
                                         ("curtain_plus_strip", "Thick curtain + door draft strip", 400, 0.90 * 0.92),
                                         ("window_film", "Clear plastic sheet over the window", 200, 0.88)]:
            if fid in ("heavy_curtain", "window_film", "curtain_plus_strip") and me["rm"]["window_count"] < 1:
                continue
            _, fc = tonight_series(spec, r["room_id"], me["k"] * factor, me["g"], me["start"], me["rm"]["heater"]["runs_until"])
            pct = round((1 - factor) * 100)
            cands.append((fid, label, cost, float(fc.min()), "assumed",
                          f"Assumed {pct}% lower cooling rate (team estimate, not measured)."))
        if me["g"] > 0 and me["rm"]["heater"]["runs_until"]:
            hh, mm = map(int, me["rm"]["heater"]["runs_until"].split(":"))
            later = f"{(hh + 1) % 24:02d}:{mm:02d}"
            _, pc = tonight_series(spec, r["room_id"], me["k"], me["g"], me["start"], later)
            cost = round((me["rm"]["heater"]["power_w"] or 1000) / 1000 * 1 * 8)
            cands.append(("preheat_1h", "Run the electric heater 1 hour longer", cost, float(pc.min()),
                          "measured", "Uses the heater effect learned from your readings; electricity at ₹8/kWh (assumed)."))
        fixes = []
        for fid, label, cost, fmin, ev, ass in cands:
            gain = fmin - me["min"]
            if gain < 0.2 or cost > BUDGET:
                continue
            fixes.append({"fix_id": fid, "label": label, "cost_inr": cost, "min_c": r2(fmin), "gain_c": r2(gain),
                          "gain_per_100inr": None if cost == 0 else r2(gain / cost * 100), "evidence": ev,
                          "assumption": ass})
        fixes.sort(key=lambda f: (0 if f["cost_inr"] == 0 else 1,
                                  -(f["gain_c"] if f["cost_inr"] == 0 else f["gain_per_100inr"])))
        r["fixes"] = fixes[:4]

    # alert
    alert = {"send": False, "room_id": None, "level": "none", "facts": {}}
    refused = [r for r in rooms_out if r["state"] == "planning_refused" and r["state_message"] == W_CHARCOAL]
    perm = [r for r in rooms_out if r["state"] == "planning_permitted"]
    if refused:
        r = refused[0]
        alert = {"send": True, "room_id": r["room_id"], "level": "safety", "facts": {"room_name": r["name"]}}
    elif perm:
        r = min(perm, key=lambda x: x["tonight"]["min_c"])
        t = r["tonight"]
        if t["min_c"] < ALERT_LEVEL:
            top = r["fixes"][0] if r["fixes"] else None
            alert = {"send": True, "room_id": r["room_id"], "level": "warning", "facts": {
                "room_name": r["name"], "min_c": r1(t["min_c"]), "min_range_c": [r1(x) for x in t["min_range_c"]],
                "min_time_local": t["min_ts"][11:16],
                "below_alert_from_local": t["below_alert_from"][11:16] if t["below_alert_from"] else None,
                "alert_level_c": ALERT_LEVEL,
                "top_fix_label": top["label"] if top else None, "top_fix_min_c": r1(top["min_c"]) if top else None,
                "top_fix_cost_inr": top["cost_inr"] if top else None}}
    if recommend_co:
        warnings.append(W_CO_ALARM)
    return {
        "engine_version": "mock-0.0.0", "home_id": home_id, "run_ts": iso(NOW), "data_label": "simulated",
        "safety": {"status": status, "rules_fired": rules, "warnings": warnings, "recommend_co_alarm": recommend_co},
        "rooms": rooms_out, "alert": alert,
        "trace": {"readings_used": {k: len(v) for k, v in readings.items()}, "forecast_source": "mock",
                  "forecast_fetched_at": iso(NOW), "rules_fired": rules,
                  "fixes_considered": ["move_to:*", "heavy_curtain", "door_draft_strip", "curtain_plus_strip",
                                       "window_film", "preheat_1h"],
                  "fixes_rejected": rejected, "thresholds": THRESHOLDS, "limitations": LIMITATIONS},
    }


def main() -> None:
    OUT.mkdir(exist_ok=True)
    index = []
    for hid, spec in HOMES.items():
        home = build_home(hid, spec)
        readings = make_readings(spec)
        (OUT / f"home_{hid}.json").write_text(json.dumps(home, indent=2), encoding="utf-8")
        with open(OUT / f"readings_{hid}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["ts", "room_id", "temp_c", "rh_pct", "heater_on"])
            for rid, rs in readings.items():
                for x in rs:
                    w.writerow([x["ts"], rid, x["temp_c"], x["rh_pct"], x["heater_on"]])
        request = {"now": iso(NOW), "home": home,
                   "readings": {rid: [{"ts": x["ts"], "temp_c": x["temp_c"], "heater_on": x["heater_on"]} for x in rs]
                                for rid, rs in readings.items()},
                   "outdoor_history": hourly(spec["city"], LOG_START - timedelta(hours=1), NOW),
                   "forecast": hourly(spec["city"], NOW, NIGHT_END),
                   "night": {"start": iso(NOW), "end": iso(NIGHT_END)}, "config_overrides": {}}
        (OUT / f"request_{hid}.json").write_text(json.dumps(request, indent=1), encoding="utf-8")
        decision = mock_decision(hid, spec, home, readings)
        (OUT / f"decision_{hid}.json").write_text(json.dumps(decision, indent=1, ensure_ascii=False), encoding="utf-8")
        index.append({"home_id": hid, "display_name": home["display_name"], "is_demo": True, "data_label": "simulated"})
        states = ", ".join(f"{r['room_id']}={r['state']}" for r in decision["rooms"])
        mins = ", ".join(f"{r['room_id']} min {r['tonight']['min_c']} °C" for r in decision["rooms"] if r["tonight"])
        print(f"{hid}: safety={decision['safety']['status']} | {states} | {mins} | alert={decision['alert']['level']}")
    (OUT / "homes.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
