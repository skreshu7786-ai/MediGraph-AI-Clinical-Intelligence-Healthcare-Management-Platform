"""Counterfactual sensitivity intelligence (Module 03).

Demonstrates how the trained model's predicted probability changes as one
clinical input varies across a plausible physiological grid while holding other
inputs constant. Framed strictly as model behavior exploration, NOT treatment advice.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

from ml.temporal import build_feature_dataframe

COUNTERFACTUAL_NOTICE = (
    "Model behavior simulation only — shows how model output varies with a single "
    "input while holding other factors constant. Not medical or treatment advice."
)

SWEEP_GRIDS: dict[str, dict[str, Any]] = {
    "systolic_bp": {"label": "Systolic BP (mmHg)", "min": 95.0, "max": 195.0, "steps": 11, "unit": "mmHg"},
    "fasting_glucose": {"label": "Fasting Glucose (mg/dL)", "min": 75.0, "max": 240.0, "steps": 12, "unit": "mg/dL"},
    "hba1c": {"label": "HbA1c (%)", "min": 4.8, "max": 11.0, "steps": 11, "unit": "%"},
    "bmi": {"label": "BMI (kg/m²)", "min": 19.0, "max": 45.0, "steps": 11, "unit": "kg/m²"},
    "ldl_cholesterol": {"label": "LDL Cholesterol (mg/dL)", "min": 55.0, "max": 225.0, "steps": 11, "unit": "mg/dL"},
}


def compute_counterfactual_sweep(
    calibrated_model: Any,
    current_visit: Mapping[str, Any],
    prior_visits: Sequence[Mapping[str, Any]] | None = None,
    features_to_sweep: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Evaluate predicted probability curves across 1D input sweeps.

    Args:
        calibrated_model: Fitted calibrated classifier supporting `predict_proba`.
        current_visit: Current or what-if visit dictionary.
        prior_visits: Optional chronological prior visits for temporal recalculation.
        features_to_sweep: Subset of sweepable features (defaults to key cardiometabolic markers).

    Returns:
        Dictionary with safety notice and per-feature sweep curves.
    """
    selected = list(features_to_sweep or ["systolic_bp", "fasting_glucose", "hba1c", "bmi", "ldl_cholesterol"])
    sweeps: list[dict[str, Any]] = []

    base_df, _ = build_feature_dataframe(current_visit, prior_visits)
    base_prob = float(calibrated_model.predict_proba(base_df)[0, 1])

    for feat in selected:
        spec = SWEEP_GRIDS.get(feat)
        if spec is None:
            continue
        grid = np.linspace(spec["min"], spec["max"], spec["steps"])
        batch_rows: list[pd.DataFrame] = []
        clean_grid = [round(float(x), 2) for x in grid]

        for val in clean_grid:
            modified_visit = dict(current_visit)
            modified_visit[feat] = val
            row_df, _ = build_feature_dataframe(modified_visit, prior_visits)
            batch_rows.append(row_df)

        batch_df = pd.concat(batch_rows, ignore_index=True)
        probs = calibrated_model.predict_proba(batch_df)[:, 1]
        points = [
            {"value": v, "predicted_probability": round(float(p), 4)}
            for v, p in zip(clean_grid, probs)
        ]

        current_val = current_visit.get(feat)
        min_point = min(points, key=lambda pt: pt["predicted_probability"])
        sweeps.append(
            {
                "feature": feat,
                "label": spec["label"],
                "unit": spec["unit"],
                "current_value": None if current_val is None else round(float(current_val), 2),
                "baseline_probability": round(base_prob, 4),
                "min_observed_probability": min_point["predicted_probability"],
                "min_observed_value": min_point["value"],
                "max_delta_from_baseline": round(min_point["predicted_probability"] - base_prob, 4),
                "points": points,
            }
        )

    return {
        "notice": COUNTERFACTUAL_NOTICE,
        "baseline_probability": round(base_prob, 4),
        "sweeps": sweeps,
    }
