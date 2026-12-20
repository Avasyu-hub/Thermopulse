"""Local development server for the real THERMOPULSE backend (no AWS account needed).

Wires all 8 routes of backend/api/handler.py -> common/pipeline.py ->
thermopulse_engine -> explainer -> live Open-Meteo weather, backed by a local
SQLite database (data/local_thermopulse.db) instead of DynamoDB.

Usage:
    python scripts/local_api.py
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

# Minimal boto3 stub so backend/common/ddb.py and pipeline.py import cleanly without AWS SDK
if "boto3" not in sys.modules:
    boto3_mod = types.ModuleType("boto3")
    boto3_mod.resource = lambda *a, **kw: None
    boto3_mod.client = lambda *a, **kw: None
    cond_mod = types.ModuleType("boto3.dynamodb.conditions")
    cond_mod.Key = lambda *a, **kw: None
    ddb_mod = types.ModuleType("boto3.dynamodb")
    ddb_mod.conditions = cond_mod
    sys.modules["boto3"] = boto3_mod
    sys.modules["boto3.dynamodb"] = ddb_mod
    sys.modules["boto3.dynamodb.conditions"] = cond_mod

os.environ.setdefault("TP_TOKEN", "local-dev-token")

from common import ddb, openmeteo, pipeline, timeutil  # noqa: E402
from api import handler as api_handler  # noqa: E402

DB_PATH = ROOT / "data" / "local_thermopulse.db"
MOCK_DIR = ROOT / "data-mock"


# ---- SQLite adapter implementing backend/common/ddb.py interface --------

def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))
    con.execute("CREATE TABLE IF NOT EXISTS homes (home_id TEXT PRIMARY KEY, doc TEXT NOT NULL)")
    con.execute(
        "CREATE TABLE IF NOT EXISTS readings ("
        "room_key TEXT NOT NULL, ts TEXT NOT NULL, temp_c REAL NOT NULL, "
        "heater_on INTEGER NOT NULL, source TEXT NOT NULL, rh_pct REAL, "
        "PRIMARY KEY (room_key, ts))"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS results ("
        "home_id TEXT NOT NULL, run_ts TEXT NOT NULL, doc TEXT NOT NULL, "
        "PRIMARY KEY (home_id, run_ts))"
    )
    con.commit()
    return con


def _get_home(home_id: str):
    with _conn() as c:
        row = c.execute("SELECT doc FROM homes WHERE home_id = ?", (home_id,)).fetchone()
        return json.loads(row[0]) if row else None


def _put_home(home: dict):
    with _conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO homes (home_id, doc) VALUES (?, ?)",
            (home["home_id"], json.dumps(home)),
        )


def _list_homes():
    with _conn() as c:
        rows = c.execute("SELECT doc FROM homes").fetchall()
        return [json.loads(r[0]) for r in rows]


def _put_readings(home_id: str, room_id: str, source: str, readings: list[dict]) -> int:
    rk = ddb.room_key(home_id, room_id)
    rows = []
    for r in readings:
        rows.append((
            rk,
            timeutil.to_ist_iso(r["ts"]),
            round(float(r["temp_c"]), 2),
            int(r.get("heater_on") or 0),
            source,
            round(float(r["rh_pct"]), 2) if r.get("rh_pct") is not None else None,
        ))
    with _conn() as c:
        c.executemany(
            "INSERT OR REPLACE INTO readings (room_key, ts, temp_c, heater_on, source, rh_pct) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )
    return len(rows)


def _get_readings(home_id: str, room_id: str, since_iso: str | None = None):
    rk = ddb.room_key(home_id, room_id)
    with _conn() as c:
        if since_iso:
            rows = c.execute(
                "SELECT ts, temp_c, heater_on, source, rh_pct FROM readings "
                "WHERE room_key = ? AND ts >= ? ORDER BY ts ASC",
                (rk, since_iso),
            ).fetchall()
        else:
            rows = c.execute(
                "SELECT ts, temp_c, heater_on, source, rh_pct FROM readings "
                "WHERE room_key = ? ORDER BY ts ASC",
                (rk,),
            ).fetchall()
    out = []
    for ts, temp_c, heater_on, source, rh_pct in rows:
        item = {"ts": ts, "temp_c": temp_c, "heater_on": heater_on, "source": source}
        if rh_pct is not None:
            item["rh_pct"] = rh_pct
        out.append(item)
    return out


def _put_result(item: dict):
    with _conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO results (home_id, run_ts, doc) VALUES (?, ?, ?)",
            (item["home_id"], item["run_ts"], json.dumps(item)),
        )


def _latest_result(home_id: str):
    with _conn() as c:
        row = c.execute(
            "SELECT doc FROM results WHERE home_id = ? ORDER BY run_ts DESC LIMIT 1",
            (home_id,),
        ).fetchone()
        return json.loads(row[0]) if row else None


# Monkeypatch common.ddb to use our local SQLite store
ddb.get_home = _get_home
ddb.put_home = _put_home
ddb.list_homes = _list_homes
ddb.put_readings = _put_readings
ddb.get_readings = _get_readings
ddb.put_result = _put_result
ddb.latest_result = _latest_result


def seed_initial_data():
    """Seed demo homes + a live Open-Meteo home if the local DB is empty."""
    existing = {h["home_id"] for h in _list_homes()}
    now = timeutil.now_ist()

    for home_path in sorted(MOCK_DIR.glob("home_*.json")):
        home = json.loads(home_path.read_text(encoding="utf-8"))
        hid = home["home_id"]
        if hid in existing:
            continue
        _put_home(home)
        req_path = MOCK_DIR / f"request_{hid}.json"
        if req_path.exists():
            req = pipeline.shift_request_to_today(json.loads(req_path.read_text(encoding="utf-8")), now)
            for room_id, rows in (req.get("readings") or {}).items():
                if rows:
                    _put_readings(hid, room_id, "simulated", rows)
        pipeline.run_home(hid, explain=True, send_alert=False, now=now)
        print(f"Seeded & ran {hid}")

    # Also seed a non-demo home that uses LIVE Open-Meteo weather on every run
    live_id = "home_live_delhi"
    if live_id not in existing:
        delhi_home = json.loads((MOCK_DIR / "home_home_demo_delhi.json").read_text(encoding="utf-8"))
        delhi_home["home_id"] = live_id
        delhi_home["display_name"] = "Dadi's home, Delhi (Live Open-Meteo)"
        delhi_home["is_demo"] = False
        delhi_home["data_label"] = "simulated"
        _put_home(delhi_home)

        try:
            from datetime import timedelta
            from thermopulse_engine.model import simulate
            hist, _ = openmeteo.fetch(delhi_home["lat"], delhi_home["lon"], now=now)
            # Build physically consistent 5-minute readings over the past 24 h from live outdoor weather
            start = (now - timedelta(hours=24)).replace(second=0, microsecond=0)
            start = start - timedelta(minutes=start.minute % 5)
            n_steps = int((now - start).total_seconds() // 300) + 1
            t_grid = [start + timedelta(minutes=5 * i) for i in range(n_steps)]
            out_pairs = [(timeutil.parse_ts(p["ts"]), float(p["temp_c"])) for p in hist]

            def _interp_out(dt):
                for idx in range(len(out_pairs) - 1):
                    t0, v0 = out_pairs[idx]
                    t1, v1 = out_pairs[idx + 1]
                    if t0 <= dt <= t1:
                        frac = (dt - t0).total_seconds() / max(1.0, (t1 - t0).total_seconds())
                        return v0 + frac * (v1 - v0)
                return out_pairs[-1][1] if dt >= out_pairs[-1][0] else out_pairs[0][1]

            t_out_arr = [_interp_out(dt) for dt in t_grid]
            dt_h = [5.0 / 60.0] * max(0, n_steps - 1)
            heater_arr = [1 if (19 <= dt.hour < 21) else 0 for dt in t_grid]
            bed_temps = simulate(22.0, dt_h, t_out_arr, heater_arr, k=0.22, g=2.5)
            inner_temps = simulate(23.0, dt_h, t_out_arr, [0] * n_steps, k=0.14, g=0.0)

            _put_readings(live_id, "bedroom", "simulated", [
                {"ts": timeutil.iso(dt), "temp_c": round(float(tc), 2), "heater_on": h}
                for dt, tc, h in zip(t_grid, bed_temps, heater_arr)
            ])
            _put_readings(live_id, "inner_room", "simulated", [
                {"ts": timeutil.iso(dt), "temp_c": round(float(tc), 2), "heater_on": 0}
                for dt, tc in zip(t_grid, inner_temps)
            ])
            pipeline.run_home(live_id, explain=True, send_alert=False, now=now)
            print(f"Seeded & ran {live_id} (live Open-Meteo)")
        except Exception as exc:
            print(f"Note: initial live Open-Meteo run for {live_id} failed ({exc}); can be run from UI.")


# ---- HTTP Server bridging to backend/api/handler.py ---------------------

def _match_route(method: str, path: str):
    parts = [p for p in path.strip("/").split("/") if p]
    if method == "GET" and parts == ["health"]:
        return "GET /health", {}
    if method == "GET" and parts == ["homes"]:
        return "GET /homes", {}
    if method == "POST" and parts == ["homes"]:
        return "POST /homes", {}
    if method == "POST" and parts == ["readings"]:
        return "POST /readings", {}
    if len(parts) == 2 and parts[0] == "homes" and method == "GET":
        return "GET /homes/{home_id}", {"home_id": parts[1]}
    if len(parts) == 3 and parts[0] == "homes":
        if method == "GET" and parts[2] == "readings":
            return "GET /homes/{home_id}/readings", {"home_id": parts[1]}
        if method == "POST" and parts[2] == "run":
            return "POST /homes/{home_id}/run", {"home_id": parts[1]}
        if method == "GET" and parts[2] == "latest":
            return "GET /homes/{home_id}/latest", {"home_id": parts[1]}
    return f"{method} {path}", {}


class Handler(BaseHTTPRequestHandler):
    def _send_cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, x-tp-token")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors()
        self.end_headers()

    def _dispatch(self, method: str):
        parsed = urlparse(self.path)
        route_key, path_params = _match_route(method, parsed.path)
        qs = {k: v[0] for k, v in parse_qs(parsed.query).items() if v}
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode("utf-8") if length > 0 else None
        headers = {k.lower(): v for k, v in self.headers.items()}

        event = {
            "routeKey": route_key,
            "pathParameters": path_params,
            "queryStringParameters": qs,
            "headers": headers,
            "body": body,
            "isBase64Encoded": False,
        }
        resp = api_handler.lambda_handler(event, None)
        status = int(resp.get("statusCode", 500))
        payload = resp.get("body", "{}").encode("utf-8")

        self.send_response(status)
        self._send_cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def log_message(self, fmt, *args):
        print(f"[API] {self.address_string()} - {fmt % args}")


if __name__ == "__main__":
    seed_initial_data()
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"THERMOPULSE local backend listening on http://127.0.0.1:{port}")
    server.serve_forever()
