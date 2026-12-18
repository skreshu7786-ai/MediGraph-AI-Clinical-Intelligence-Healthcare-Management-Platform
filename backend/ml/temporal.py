"""Temporal Health Intelligence feature extraction (Module 01).

Computes per-measure linear slope, rolling mean (window=3), and variability
(sample standard deviation) across a patient's chronological visits so model
inference uses longitudinal dynamics in addition to point-in-time values.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

TRACKED_TEMPORAL_MEASURES: list[str] = [
    "systolic_bp",
    "diastolic_bp",
    "heart_rate",
    "bmi",
    "fasting_glucose",
    "hba1c",
    "ldl_cholesterol",
]

BASE_MODEL_FEATURES: list[str] = [
    "age",
    "sex",
    "bmi",
    "systolic_bp",
    "diastolic_bp",
    "heart_rate",
    "fasting_glucose",
    "hba1c",
    "total_cholesterol",
    "ldl_cholesterol",
    "hdl_cholesterol",
    "triglycerides",
    "creatinine",
    "smoking_status",
    "family_history_cvd",
    "family_history_diabetes",
    "chest_pain_type",
    "exercise_angina",
    "st_depression",
    "pregnancies",
    "insulin",
    "visit_count",
]


def get_model_feature_names() -> list[str]:
    """Return canonical ordered feature list shared by training and inference."""
    temporal_cols: list[str] = []
    for col in TRACKED_TEMPORAL_MEASURES:
        temporal_cols.extend([f"{col}_slope", f"{col}_rolling_mean", f"{col}_std"])
    return BASE_MODEL_FEATURES + temporal_cols


def _safe_float(val: Any) -> float:
    if val is None or isinstance(val, bool):
        return float(int(val)) if isinstance(val, bool) else float("nan")
    try:
        return float(val)
    except (TypeError, ValueError):
        return float("nan")


def compute_temporal_summary(
    visits: Sequence[Mapping[str, Any]],
    rolling_window: int = 3,
) -> dict[str, float]:
    """Compute slope, rolling mean, and std for each tracked measure across visits.

    Args:
        visits: Chronologically ordered sequence of visit mappings (oldest -> newest).
        rolling_window: Number of recent valid visits included in rolling mean.

    Returns:
        Dictionary containing `<measure>_slope`, `<measure>_rolling_mean`,
        `<measure>_std`, and `visit_count`.
    """
    n_visits = len(visits)
    result: dict[str, float] = {"visit_count": float(max(n_visits, 1))}

    for col in TRACKED_TEMPORAL_MEASURES:
        series = np.array([_safe_float(v.get(col)) for v in visits], dtype=float)
        valid_idx = np.where(~np.isnan(series))[0]
        valid_vals = series[valid_idx]

        if len(valid_vals) == 0:
            result[f"{col}_slope"] = 0.0
            result[f"{col}_rolling_mean"] = float("nan")
            result[f"{col}_std"] = 0.0
            continue

        recent = valid_vals[-rolling_window:]
        result[f"{col}_rolling_mean"] = round(float(np.mean(recent)), 2)

        if len(valid_vals) >= 2:
            result[f"{col}_std"] = round(float(np.std(valid_vals, ddof=1)), 3)
            x = valid_idx.astype(float)
            x_centered = x - x.mean()
            denom = float(np.sum(x_centered ** 2))
            slope = (
                float(np.sum(x_centered * (valid_vals - valid_vals.mean())) / denom)
                if denom > 0.0
                else 0.0
            )
            result[f"{col}_slope"] = round(slope, 4)
        else:
            result[f"{col}_std"] = 0.0
            result[f"{col}_slope"] = 0.0

    return result


def build_feature_dataframe(
    current_visit: Mapping[str, Any],
    prior_visits: Sequence[Mapping[str, Any]] | None = None,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Build a single-row model feature DataFrame with temporal dynamics.

    Args:
        current_visit: Latest or what-if clinical snapshot.
        prior_visits: Optional earlier chronological visits for this patient.

    Returns:
        Tuple of (single-row DataFrame in canonical feature order, temporal summary dict).
    """
    timeline = list(prior_visits or []) + [current_visit]
    temporal = compute_temporal_summary(timeline)

    row: dict[str, float] = {}
    for col in BASE_MODEL_FEATURES:
        if col == "visit_count":
            row[col] = temporal["visit_count"]
        else:
            row[col] = _safe_float(current_visit.get(col))

    for col in TRACKED_TEMPORAL_MEASURES:
        row[f"{col}_slope"] = temporal[f"{col}_slope"]
        row[f"{col}_rolling_mean"] = temporal[f"{col}_rolling_mean"]
        row[f"{col}_std"] = temporal[f"{col}_std"]

    ordered_cols = get_model_feature_names()
    return pd.DataFrame([[row[c] for c in ordered_cols]], columns=ordered_cols), temporal
