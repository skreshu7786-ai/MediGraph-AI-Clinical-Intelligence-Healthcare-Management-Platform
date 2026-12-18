"""Explainable AI (SHAP) module for MediGraph AI (Core Module 7).

Computes per-prediction SHAP feature attributions using TreeExplainer on the
underlying XGBoost classifier (or linear fallback) and formats top risk-driving
and risk-protective features for clinicians.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd
import shap

FEATURE_LABELS: dict[str, str] = {
    "age": "Age (years)",
    "sex": "Biological Sex",
    "bmi": "Body Mass Index (BMI)",
    "systolic_bp": "Systolic Blood Pressure",
    "diastolic_bp": "Diastolic Blood Pressure",
    "heart_rate": "Resting Heart Rate",
    "fasting_glucose": "Fasting Glucose",
    "hba1c": "HbA1c (%)",
    "total_cholesterol": "Total Cholesterol",
    "ldl_cholesterol": "LDL Cholesterol",
    "hdl_cholesterol": "HDL Cholesterol",
    "triglycerides": "Triglycerides",
    "creatinine": "Serum Creatinine",
    "smoking_status": "Smoking Status",
    "family_history_cvd": "Family History (CVD)",
    "family_history_diabetes": "Family History (Diabetes)",
    "chest_pain_type": "Chest Pain Type",
    "exercise_angina": "Exercise-Induced Angina",
    "st_depression": "ST Depression (Oldpeak)",
    "pregnancies": "Prior Pregnancies",
    "insulin": "Fasting Insulin",
    "visit_count": "Prior Visit Count",
    "systolic_bp_slope": "Systolic BP Trend Slope",
    "systolic_bp_rolling_mean": "Systolic BP 3-Visit Mean",
    "systolic_bp_std": "Systolic BP Variability",
    "diastolic_bp_slope": "Diastolic BP Trend Slope",
    "diastolic_bp_rolling_mean": "Diastolic BP 3-Visit Mean",
    "diastolic_bp_std": "Diastolic BP Variability",
    "heart_rate_slope": "Heart Rate Trend Slope",
    "heart_rate_rolling_mean": "Heart Rate 3-Visit Mean",
    "heart_rate_std": "Heart Rate Variability",
    "bmi_slope": "BMI Trend Slope",
    "bmi_rolling_mean": "BMI 3-Visit Mean",
    "bmi_std": "BMI Variability",
    "fasting_glucose_slope": "Fasting Glucose Trend Slope",
    "fasting_glucose_rolling_mean": "Fasting Glucose 3-Visit Mean",
    "fasting_glucose_std": "Fasting Glucose Variability",
    "hba1c_slope": "HbA1c Trend Slope",
    "hba1c_rolling_mean": "HbA1c 3-Visit Mean",
    "hba1c_std": "HbA1c Variability",
    "ldl_cholesterol_slope": "LDL Trend Slope",
    "ldl_cholesterol_rolling_mean": "LDL 3-Visit Mean",
    "ldl_cholesterol_std": "LDL Variability",
}


@dataclass
class ShapContribution:
    """Single feature attribution item."""

    feature: str
    label: str
    value: float | None
    shap_value: float
    abs_shap: float
    impact_direction: str  # "increases_risk" | "decreases_risk"


def explain_single_prediction(
    pipeline_model: Any,
    feature_df: pd.DataFrame,
    top_k: int = 8,
) -> dict[str, Any]:
    """Compute SHAP attributions for a single-row feature DataFrame.

    Expects `pipeline_model` to be a scikit-learn Pipeline containing an
    `'imputer'` step and `'clf'` (XGBClassifier) step.
    """
    imputer = pipeline_model.named_steps["imputer"]
    clf = pipeline_model.named_steps["clf"]
    transformed = imputer.transform(feature_df)

    explainer = shap.TreeExplainer(clf)
    shap_vals = explainer.shap_values(transformed)
    if isinstance(shap_vals, list):
        # Binary list [class0, class1]
        row_shap = np.asarray(shap_vals[1][0], dtype=float)
        base_val = (
            float(explainer.expected_value[1])
            if isinstance(explainer.expected_value, (list, np.ndarray))
            else float(explainer.expected_value)
        )
    else:
        arr = np.asarray(shap_vals, dtype=float)
        row_shap = arr[0, :, 1] if arr.ndim == 3 else arr[0]
        exp_v = explainer.expected_value
        base_val = float(exp_v[1]) if isinstance(exp_v, (list, np.ndarray)) and len(np.atleast_1d(exp_v)) > 1 else float(np.atleast_1d(exp_v)[0])

    raw_row = feature_df.iloc[0]
    contributions: list[ShapContribution] = []
    for idx, col in enumerate(feature_df.columns):
        sv = float(row_shap[idx])
        raw_val = raw_row[col]
        clean_val = None if pd.isna(raw_val) else round(float(raw_val), 3)
        contributions.append(
            ShapContribution(
                feature=col,
                label=FEATURE_LABELS.get(col, col),
                value=clean_val,
                shap_value=round(sv, 4),
                abs_shap=round(abs(sv), 4),
                impact_direction="increases_risk" if sv >= 0 else "decreases_risk",
            )
        )

    contributions.sort(key=lambda c: c.abs_shap, reverse=True)
    top_items = [asdict(c) for c in contributions[:top_k]]
    return {
        "base_value": round(base_val, 4),
        "top_contributions": top_items,
    }
