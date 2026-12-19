import pytest

from common import ddb, openmeteo, pipeline, timeutil

NOW = timeutil.parse_ts("2026-12-21T11:40:00+05:30")
ROOMS = [{"room_id": "bedroom"}]


def _fixture():
    rows = [{"ts": f"2026-12-19T{h:02d}:{m:02d}:00+05:30", "temp_c": 20.0, "heater_on": 0}
            for h in (15, 16, 17, 18) for m in range(0, 60, 5)]
    return {
        "now": "2026-12-19T19:00:00+05:30", "home": {"home_id": "x"},
        "readings": {"bedroom": rows},
        "outdoor_history": [{"ts": "2026-12-19T18:00:00+05:30", "temp_c": 12.0}],
        "forecast": [{"ts": "2026-12-19T19:00:00+05:30", "temp_c": 11.0}],
        "night": {"start": "2026-12-19T19:00:00+05:30", "end": "2026-12-20T08:00:00+05:30"},
        "config_overrides": {},
    }


class Harness:
    def __init__(self, monkeypatch, home, stored_rows=()):
        self.requests, self.fetch_calls, self.saved = [], 0, []
        monkeypatch.setattr(ddb, "get_home", lambda hid: home)
        monkeypatch.setattr(ddb, "get_readings", lambda h, r, since=None: list(stored_rows))
        monkeypatch.setattr(ddb, "put_result", self.saved.append)
        monkeypatch.setattr(pipeline, "_load_fixture", lambda hid: _fixture())
        monkeypatch.setattr(pipeline, "_engine", {"run": self.engine, "version": "t", "source": "engine"})

        def fetch(lat, lon, now=None):
            self.fetch_calls += 1
            return [{"ts": "2026-12-21T10:00:00+05:30", "temp_c": 13.0}], [{"ts": "2026-12-21T11:00:00+05:30", "temp_c": 12.0}]
        monkeypatch.setattr(openmeteo, "fetch", fetch)

    def engine(self, request):
        self.requests.append(request)
        return {"home_id": request["home"]["home_id"], "run_ts": request["now"], "data_label": request["home"]["data_label"],
                "rooms": [], "alert": {"send": False, "level": "none", "facts": {}},
                "trace": {"forecast_source": "open-meteo", "limitations": []}}


def home(label="simulated", demo=True):
    return {"home_id": "h", "lat": 22.5, "lon": 88.3, "rooms": ROOMS, "is_demo": demo, "data_label": label}


def live_rows(n, source):
    return [{"ts": f"2026-12-21T{h:02d}:{m:02d}:00+05:30", "temp_c": 18.0, "heater_on": 0, "source": source}
            for h in range(6, 6 + n // 12 + 1) for m in range(0, 60, 5)][:n]


def test_simulated_demo_uses_shifted_fixture_and_no_weather_call(monkeypatch):
    h = Harness(monkeypatch, home("simulated"))
    item = pipeline.run_home("h", now=NOW)
    req = h.requests[0]
    assert h.fetch_calls == 0
    assert req["now"] == "2026-12-21T19:00:00+05:30"          # whole-day shift, clock time kept
    assert req["readings"]["bedroom"][0]["ts"].startswith("2026-12-21T15:00")
    assert req["night"]["end"] == "2026-12-22T08:00:00+05:30"
    assert item["trace"]["forecast_source"] == "demo_fixture"
    assert pipeline.FIXTURE_NOTE in item["trace"]["limitations"]
    assert item["data_label"] == "simulated"


def test_real_demo_without_real_readings_falls_back_and_is_labelled_simulated(monkeypatch):
    h = Harness(monkeypatch, home("real"), stored_rows=live_rows(40, "simulated"))  # seeded mock rows do not count
    item = pipeline.run_home("h", now=NOW)
    assert h.fetch_calls == 0
    assert item["data_label"] == "simulated"
    assert pipeline.FIXTURE_REAL_NOTE in item["trace"]["limitations"]


def test_real_demo_goes_live_with_enough_real_readings(monkeypatch):
    rows = live_rows(30, "csv_upload") + live_rows(10, "simulated")
    h = Harness(monkeypatch, home("real"), stored_rows=rows)
    item = pipeline.run_home("h", now=NOW)
    assert h.fetch_calls == 1
    assert len(h.requests[0]["readings"]["bedroom"]) == 30      # simulated rows dropped
    assert item["trace"]["forecast_source"] == "open-meteo"
    assert item["data_label"] == "real"


def test_non_demo_home_is_live(monkeypatch):
    h = Harness(monkeypatch, home("simulated", demo=False))
    pipeline.run_home("h", now=NOW)
    assert h.fetch_calls == 1


def test_shift_is_noop_for_today():
    req = _fixture()
    assert pipeline.shift_request_to_today(req, timeutil.parse_ts("2026-12-19T09:00:00+05:30")) is req
