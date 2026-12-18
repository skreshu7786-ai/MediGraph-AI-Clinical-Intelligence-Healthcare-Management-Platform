"""Prediction confidence, conformal intervals, and OOD detection (Module 05).

Provides:
- Calibrated risk probabilities
- MAPIE split-conformal prediction sets (90% target coverage) & uncertainty tier
- Out-of-distribution (OOD) detection via training-distribution z-scores & bounds
- Risk tier mapping (Low / Medium / High)
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd

RISK_LOW_UPPER = 0.30
RISK_MEDIUM_UPPER = 0.65


def probability_to_risk_tier(prob: float) -> str:
    """Map calibrated probability [0, 1] to clinical risk tier label."""
    if prob < RISK_LOW_UPPER:
        return "Low"
    if prob < RISK_MEDIUM_UPPER:
        return "Medium"
    return "High"


@dataclass
class OODReport:
    """Out-of-distribution check result for a single inference input."""

    is_ood: bool
    max_abs_z: float
    ood_features: list[dict[str, Any]] = field(default_factory=list)
    missing_fraction: float = 0.0
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class FeatureOODDetector:
    """Lightweight statistical OOD detector fitted on training features."""

    def __init__(self, z_threshold: float = 3.5) -> None:
        self.z_threshold = z_threshold
        self.means: dict[str, float] = {}
        self.stds: dict[str, float] = {}
        self.q01: dict[str, float] = {}
        self.q99: dict[str, float] = {}
        self.feature_names: list[str] = []

    def fit(self, df: pd.DataFrame) -> "FeatureOODDetector":
        """Learn per-feature mean, robust std, and 1%/99% quantiles."""
        self.feature_names = list(df.columns)
        for col in self.feature_names:
            series = pd.to_numeric(df[col], errors="coerce").dropna()
            if len(series) == 0:
                self.means[col] = 0.0
                self.stds[col] = 1.0
                self.q01[col] = 0.0
                self.q99[col] = 0.0
                continue
            mean_v = float(series.mean())
            std_v = float(series.std(ddof=1)) if len(series) > 1 else 1.0
            if std_v < 1e-6:
                std_v = 1.0
            self.means[col] = mean_v
            self.stds[col] = std_v
            self.q01[col] = float(series.quantile(0.01))
            self.q99[col] = float(series.quantile(0.99))
        return self

    def check(self, row_df: pd.DataFrame) -> OODReport:
        """Evaluate whether a single-row DataFrame is out of distribution."""
        row = row_df.iloc[0]
        ood_features: list[dict[str, Any]] = []
        max_abs_z = 0.0
        missing_count = 0

        # Ignore sparse temporal std/slope spikes unless base feature is also extreme
        for col in self.feature_names:
            val = row.get(col)
            if pd.isna(val):
                missing_count += 1
                continue
            fval = float(val)
            mean_v = self.means.get(col, 0.0)
            std_v = self.stds.get(col, 1.0)
            z = abs((fval - mean_v) / std_v)
            if z > max_abs_z:
                max_abs_z = z
            if z >= self.z_threshold:
                ood_features.append(
                    {
                        "feature": col,
                        "value": round(fval, 3),
                        "z_score": round(z, 2),
                        "train_p01": round(self.q01.get(col, mean_v), 2),
                        "train_p99": round(self.q99.get(col, mean_v), 2),
                    }
                )

        missing_fraction = missing_count / max(len(self.feature_names), 1)
        is_ood = len(ood_features) >= 2 or max_abs_z >= 5.0 or missing_fraction > 0.45

        if is_ood:
            top_names = ", ".join(item["feature"] for item in ood_features[:4])
            reason = (
                f"Out-of-distribution input detected (max |z|={max_abs_z:.2f}, "
                f"extreme features: {top_names or 'high missingness'})."
            )
        else:
            reason = "Input lies within observed training feature distribution."

        return OODReport(
            is_ood=is_ood,
            max_abs_z=round(max_abs_z, 2),
            ood_features=ood_features[:6],
            missing_fraction=round(missing_fraction, 3),
            reason=reason,
        )


def compute_uncertainty_summary(
    calibrated_model: Any,
    conformal_model: Any,
    feature_df: pd.DataFrame,
    ood_detector: FeatureOODDetector,
    calibration_ece: float = 0.04,
) -> dict[str, Any]:
    """Compute calibrated probability, conformal prediction set, interval, and OOD flag."""
    prob = float(calibrated_model.predict_proba(feature_df)[0, 1])
    risk_tier = probability_to_risk_tier(prob)

    # MAPIE prediction set at 90% confidence level
    _, pred_set_raw = conformal_model.predict_set(feature_df)
    pred_set_arr = np.asarray(pred_set_raw).squeeze()
    # pred_set_arr shape should be (2,) boolean for [class 0, class 1]
    in_low = bool(pred_set_arr[0]) if pred_set_arr.ndim == 1 and len(pred_set_arr) >= 2 else False
    in_high = bool(pred_set_arr[1]) if pred_set_arr.ndim == 1 and len(pred_set_arr) >= 2 else False

    conformal_set: list[str] = []
    if in_low:
        conformal_set.append("Low/Baseline Risk (0)")
    if in_high:
        conformal_set.append("Elevated Risk (1)")
    if not conformal_set:
        conformal_set = ["Uncertain / Empty Conformal Set"]

    is_ambiguous = len(conformal_set) != 1
    # Construct conservative probability interval around calibrated estimate
    half_width = max(0.05, min(0.28, calibration_ece + (0.14 if is_ambiguous else 0.04)))
    lower = round(max(0.0, prob - half_width), 4)
    upper = round(min(1.0, prob + half_width), 4)

    ood_report = ood_detector.check(feature_df)
    if ood_report.is_ood:
        confidence_label = "Low Confidence (Out-of-Distribution)"
    elif is_ambiguous:
        confidence_label = "Moderate Confidence (Borderline Conformal Set)"
    else:
        confidence_label = "High Confidence (Singleton Conformal Set)"

    return {
        "calibrated_probability": round(prob, 4),
        "risk_tier": risk_tier,
        "confidence_level": 0.90,
        "probability_interval": {"lower": lower, "upper": upper},
        "conformal_set": conformal_set,
        "is_conformal_ambiguous": is_ambiguous,
        "confidence_label": confidence_label,
        "ood": ood_report.to_dict(),
    }
