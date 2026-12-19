import json
from datetime import datetime, timedelta

import numpy as np

from thermopulse_engine import run
from thermopulse_engine.checks import MSG_C1, MSG_C2, MSG_C3, MSG_C4, MSG_C5, data_checks
from thermopulse_engine.timeutil import IST, format_ts
from thermopulse_engine.validate import validate


def test_checks(synthetic, data_mock):
    # C1: 10 readings -> insufficient_readings
    readings, outdoor = synthetic(k=0.22, hours=11.0, seed=1)
    fail_c1 = data_checks(readings[:10], outdoor)
    assert fail_c1 is not None
    assert fail_c1.check_id == "C1"
    assert fail_c1.state == "insufficient_readings"
    assert fail_c1.evidence_request is not None
    assert fail_c1.evidence_request["what"] == MSG_C1

    # C2: gaps > 30 min summing to > 25% of span -> insufficient_readings
    gapped = readings[:15] + readings[-15:]
    fail_c2 = data_checks(gapped, outdoor)
    assert fail_c2 is not None
    assert fail_c2.check_id == "C2"
    assert fail_c2.state == "insufficient_readings"
    assert fail_c2.evidence_request["what"] == MSG_C2

    # C3: impossible temperature outside (-10, 50) -> inconsistent_readings
    bad_temp = [dict(r) for r in readings]
    bad_temp[5]["temp_c"] = 65.0
    fail_c3 = data_checks(bad_temp, outdoor)
    assert fail_c3 is not None
    assert fail_c3.check_id == "C3"
    assert fail_c3.state == "inconsistent_readings"
    assert fail_c3.evidence_request["what"] == MSG_C3

    # C4: sensor-near-heater mock -> inconsistent_readings (both directly and via run())
    sensor_req = json.loads((data_mock / "request_home_demo_sensor.json").read_text(encoding="utf-8"))
    bedroom_rs = sensor_req["readings"]["bedroom"]
    fail_c4 = data_checks(bedroom_rs, sensor_req["outdoor_history"])
    assert fail_c4 is not None
    assert fail_c4.check_id == "C4"
    assert fail_c4.state == "inconsistent_readings"
    assert fail_c4.evidence_request["what"] == MSG_C4

    dec = run(sensor_req)
    assert dec["rooms"][0]["room_id"] == "bedroom"
    assert dec["rooms"][0]["state"] == "inconsistent_readings"
    assert dec["rooms"][0]["evidence_request"] is not None

    # C5: missing outdoor history -> model_unavailable
    fail_c5 = data_checks(readings, [])
    assert fail_c5 is not None
    assert fail_c5.check_id == "C5"
    assert fail_c5.state == "model_unavailable"
    assert fail_c5.state_message == MSG_C5
    assert fail_c5.evidence_request is None


def test_checks_s8_no_heating_removal():
    # None of the evidence request messages should ask to turn off heating.
    for msg in (MSG_C1, MSG_C2, MSG_C3, MSG_C4):
        low = msg.lower()
        assert "turn off" not in low
        assert "switch off" not in low
        assert "without heat" not in low


def test_validation_pass_fail(synthetic):
    # Clean synthetic data -> passes validation with RMSE < 0.3 °C.
    readings, outdoor = synthetic(k=0.25, g=3.0, heater_hours=[(21, 22)], noise=0.1, seed=11)
    val = validate(readings, outdoor)
    assert val.state is None, val.state_message
    assert val.rmse_test_c is not None and val.rmse_test_c < 0.3
    assert val.n_train + val.n_test == len(readings)
    assert val.validation is not None
    assert len(val.validation["ts"]) == val.n_test
    assert len(val.validation["measured_c"]) == val.n_test
    assert len(val.validation["predicted_c"]) == val.n_test
    assert val.model is not None and val.model.ok

    # Random walk data -> RMSE > 1.0 °C -> model_unavailable.
    start = datetime(2026, 12, 18, 21, 0, tzinfo=IST)
    n = 133
    rng = np.random.default_rng(123)
    temps = 20.0 + np.cumsum(rng.normal(0.0, 0.7, n))
    rw_readings = [
        {"ts": format_ts(start + timedelta(minutes=5 * i)), "temp_c": float(temps[i]), "heater_on": 0}
        for i in range(n)
    ]
    rw_outdoor = [
        {"ts": format_ts(start + timedelta(hours=h - 1)), "temp_c": 10.0}
        for h in range(14)
    ]
    val_rw = validate(rw_readings, rw_outdoor)
    assert val_rw.state == "model_unavailable"
    assert "above the 1.0 °C limit" in val_rw.state_message or val_rw.rmse_test_c is None
    assert val_rw.model is not None


def test_validation_post_fit_outliers(synthetic):
    # Inject > 5% moderate spikes (small enough to pass C4 jump check? No, test directly via validate()).
    readings, outdoor = synthetic(k=0.25, noise=0.05, seed=5)
    spiky = [dict(r) for r in readings]
    # 10 outliers out of 133 (~7.5%), placed in the train portion so test RMSE stays low.
    for idx in range(5, 55, 5):
        spiky[idx]["temp_c"] += 1.5
    val = validate(spiky, outdoor)
    assert val.state == "inconsistent_readings"
    assert val.evidence_request is not None
    assert val.outlier_fraction is not None and val.outlier_fraction > 0.05
