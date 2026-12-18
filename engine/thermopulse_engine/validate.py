"""Hold-out validation and post-fit outlier check (docs/ENGINE_SPEC.md §3)."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .config import load_config
from .model import FitResult, align, fit_arrays, simulate

MAD_TO_SIGMA = 1.4826


@dataclass
class ValidationResult:
    state: str | None = None
    state_message: str = ""
    evidence_request: dict | None = None
    rmse_test_c: float | None = None
    n_train: int = 0
    n_test: int = 0
    validation: dict | None = None
    model: FitResult | None = None
    outlier_fraction: float | None = None


def model_to_dict(fit_res: FitResult | None, val: ValidationResult | None) -> dict | None:
    """Convert FitResult + ValidationResult to CONTRACT §5 `rooms[].model` dict."""
    if fit_res is None or fit_res.k is None or fit_res.k_range is None or val is None:
        return None
    if val.rmse_test_c is None:
        return None
    return {
        "k_per_h": round(float(fit_res.k), 4),
        "k_range": [round(float(fit_res.k_range[0]), 4), round(float(fit_res.k_range[1]), 4)],
        "g_c_per_h": round(float(fit_res.g or 0.0), 4),
        "has_heater_term": bool(fit_res.has_heater_term),
        "n_train": int(val.n_train),
        "n_test": int(val.n_test),
        "rmse_test_c": round(float(val.rmse_test_c), 4),
        "fit_start": str(fit_res.fit_start or ""),
        "fit_end": str(fit_res.fit_end or ""),
    }


def validate(
    readings: list[dict],
    outdoor_history: list[dict],
    room: dict | None = None,
    cfg: dict | None = None,
) -> ValidationResult:
    """Time-ordered 70/30 split, open-loop test simulation, RMSE check, full refit,
    and post-fit residual outlier check (docs/ENGINE_SPEC.md §3). Never raises.
    """
    cfg = cfg or load_config()
    try:
        ts, temps, tout, heater, dt_h = align(readings, outdoor_history)
    except Exception:
        return ValidationResult(
            state="model_unavailable",
            state_message="Could not align readings for validation.",
        )

    n = temps.size
    split = int(math.floor(float(cfg["TRAIN_FRACTION"]) * n))
    if split < 3 or (n - split) < 1:
        return ValidationResult(
            state="insufficient_readings",
            state_message="Not enough readings to split into train and test windows.",
            n_train=split,
            n_test=max(0, n - split),
        )
    n_train = split
    n_test = n - split

    # Step 2: fit on train only.
    train_fit = fit_arrays(temps[:split], dt_h[: split - 1], tout[:split], heater[:split], cfg)
    train_fit.fit_start, train_fit.fit_end = ts[0], ts[split - 1]
    if not train_fit.ok:
        return ValidationResult(
            state="model_unavailable",
            state_message=train_fit.reject_reason or "Could not fit the room model.",
            n_train=n_train,
            n_test=n_test,
            model=train_fit,
        )

    # Step 3: open-loop simulate the test part starting from the measured first test reading.
    pred_test = simulate(
        temps[split],
        dt_h[split:],
        tout[split:],
        heater[split:],
        train_fit.k,
        train_fit.g,
    )
    measured_test = temps[split:]

    validation = {
        "ts": ts[split:],
        "measured_c": [round(float(x), 2) for x in measured_test],
        "predicted_c": [round(float(x), 2) for x in pred_test],
    }

    # Step 4: RMSE on test window.
    rmse_test_c = float(np.sqrt(np.mean((pred_test - measured_test) ** 2)))
    rmse_max = float(cfg["RMSE_MAX_C"])

    # Step 5: reject if RMSE > RMSE_MAX_C.
    if rmse_test_c > rmse_max:
        return ValidationResult(
            state="model_unavailable",
            state_message=(
                f"Prediction error on unseen readings was {rmse_test_c:.1f} °C, "
                f"above the {rmse_max:.1f} °C limit"
            ),
            rmse_test_c=rmse_test_c,
            n_train=n_train,
            n_test=n_test,
            validation=validation,
            model=train_fit,
        )

    # Step 6: refit on all readings.
    full_fit = fit_arrays(temps, dt_h, tout, heater, cfg)
    full_fit.fit_start, full_fit.fit_end = ts[0], ts[-1]
    if not full_fit.ok:
        return ValidationResult(
            state="model_unavailable",
            state_message=full_fit.reject_reason or "Could not fit the room model.",
            rmse_test_c=rmse_test_c,
            n_train=n_train,
            n_test=n_test,
            validation=validation,
            model=full_fit,
        )

    # Post-fit outlier check: σ = 1.4826 · MAD; > 5% beyond 3σ -> inconsistent_readings.
    pred_full = simulate(temps[0], dt_h, tout, heater, full_fit.k, full_fit.g)
    residuals = pred_full - temps
    med = float(np.median(residuals))
    mad = float(np.median(np.abs(residuals - med)))
    sigma = MAD_TO_SIGMA * mad
    outlier_frac = 0.0
    if sigma > 0.0:
        n_outliers = int(np.sum(np.abs(residuals - med) > float(cfg["OUTLIER_SIGMA"]) * sigma))
        outlier_frac = n_outliers / n
        if outlier_frac > float(cfg["OUTLIER_MAX_FRACTION"]):
            return ValidationResult(
                state="inconsistent_readings",
                state_message=f"Too many outlier readings ({n_outliers} of {n}).",
                evidence_request={
                    "what": (
                        "Readings jump suddenly. Is the sensor near the heater, a window "
                        "or in sunlight? Move it to chest height on an inside wall."
                    ),
                    "why": (
                        f"More than {float(cfg['OUTLIER_MAX_FRACTION']) * 100:.0f}% of readings "
                        f"({n_outliers} of {n}) deviated strongly from the room's cooling curve."
                    ),
                },
                rmse_test_c=rmse_test_c,
                n_train=n_train,
                n_test=n_test,
                validation=validation,
                model=full_fit,
                outlier_fraction=outlier_frac,
            )

    return ValidationResult(
        state=None,
        state_message="Prediction available.",
        rmse_test_c=rmse_test_c,
        n_train=n_train,
        n_test=n_test,
        validation=validation,
        model=full_fit,
        outlier_fraction=outlier_frac,
    )
