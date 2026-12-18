"""Engine defaults (docs/ENGINE_SPEC.md §1).

Thresholds are starting values to tune. `request["config_overrides"]` may override
any of them (tests and demo only) through `load_config()`.
"""
from __future__ import annotations

import numpy as np

ENGINE_VERSION = "0.1.0"

MIN_READINGS = 24
MIN_SPAN_H = 2.0
MAX_GAP_FRACTION = 0.25
TEMP_VALID_RANGE_C = (-10.0, 50.0)
JUMP_C = 2.0
JUMP_MAX_COUNT = 3
OUTLIER_SIGMA = 3.0
OUTLIER_MAX_FRACTION = 0.05
MIN_INDOOR_OUTDOOR_DIFF_C = 2.0
TRAIN_FRACTION = 0.70
RMSE_MAX_C = 1.0
# 400 values, log-spaced 0.01 -> 2.0 per hour
K_GRID = tuple(float(x) for x in np.geomspace(0.01, 2.0, 400))
# 0.0 -> 15.0 °C/h, step 0.1 (151 values)
G_GRID = tuple(round(i * 0.1, 1) for i in range(151))
HEATER_TERM_MIN_FRACTION = 0.05
NIGHT_STEP_MIN = 10
COLD_FLAG_C = 18.0           # WHO Housing and health guidelines (2018)
DEFAULT_ALERT_LEVEL_C = 16.0  # team assumption; home config overrides
MIN_FIX_GAIN_C = 0.2
TARIFF_INR_PER_KWH = 8

DEFAULTS: dict = {
    "ENGINE_VERSION": ENGINE_VERSION,
    "MIN_READINGS": MIN_READINGS,
    "MIN_SPAN_H": MIN_SPAN_H,
    "MAX_GAP_FRACTION": MAX_GAP_FRACTION,
    "TEMP_VALID_RANGE_C": TEMP_VALID_RANGE_C,
    "JUMP_C": JUMP_C,
    "JUMP_MAX_COUNT": JUMP_MAX_COUNT,
    "OUTLIER_SIGMA": OUTLIER_SIGMA,
    "OUTLIER_MAX_FRACTION": OUTLIER_MAX_FRACTION,
    "MIN_INDOOR_OUTDOOR_DIFF_C": MIN_INDOOR_OUTDOOR_DIFF_C,
    "TRAIN_FRACTION": TRAIN_FRACTION,
    "RMSE_MAX_C": RMSE_MAX_C,
    "K_GRID": K_GRID,
    "G_GRID": G_GRID,
    "HEATER_TERM_MIN_FRACTION": HEATER_TERM_MIN_FRACTION,
    "NIGHT_STEP_MIN": NIGHT_STEP_MIN,
    "COLD_FLAG_C": COLD_FLAG_C,
    "DEFAULT_ALERT_LEVEL_C": DEFAULT_ALERT_LEVEL_C,
    "MIN_FIX_GAIN_C": MIN_FIX_GAIN_C,
    "TARIFF_INR_PER_KWH": TARIFF_INR_PER_KWH,
}

_SEQUENCE_KEYS = {"TEMP_VALID_RANGE_C", "K_GRID", "G_GRID"}


def load_config(overrides: dict | None = None) -> dict:
    """Return a fresh config dict: DEFAULTS with `overrides` applied.

    Keys are matched case-insensitively against the names above; unknown keys and
    values that cannot be converted are ignored (the engine never raises on bad input).
    """
    cfg = dict(DEFAULTS)
    if not isinstance(overrides, dict):
        return cfg
    for key, value in overrides.items():
        name = str(key).upper()
        if name not in DEFAULTS or name == "ENGINE_VERSION":
            continue
        try:
            if name in _SEQUENCE_KEYS:
                value = tuple(float(v) for v in value)
                if not value:
                    continue
            elif isinstance(DEFAULTS[name], bool):
                value = bool(value)
            elif isinstance(DEFAULTS[name], int):
                value = int(value)
            elif isinstance(DEFAULTS[name], float):
                value = float(value)
        except (TypeError, ValueError):
            continue
        cfg[name] = value
    return cfg
