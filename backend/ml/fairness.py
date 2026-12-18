"""Fairness auditing module powered by Fairlearn with Wilson confidence intervals."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from fairlearn.metrics import MetricFrame, false_negative_rate, false_positive_rate, selection_rate
from sklearn.metrics import confusion_matrix, precision_score, recall_score


def assign_age_band(age: float | None) -> str:
    """Bucket numeric age into standardized clinical fairness bands."""
    if age is None or (isinstance(age, float) and math.isnan(age)):
        return "Unknown"
    if age < 45:
        return "<45"
    if age < 65:
        return "45-64"
    return "65+"


def wilson_ci(successes: int, total: int, z: float = 1.96) -> dict[str, float | None]:
    """Compute 95% Wilson score confidence interval for a binomial proportion."""
    if total <= 0:
        return {"lower": None, "upper": None}
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return {
        "lower": round(max(0.0, center - half), 4),
        "upper": round(min(1.0, center + half), 4),
    }


def _expected_calibration_error(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 5) -> float:
    if len(y_true) == 0:
        return 0.0
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (y_prob >= lo) & (y_prob <= hi if i == n_bins - 1 else y_prob < hi)
        if np.any(mask):
            acc = float(np.mean(y_true[mask]))
            conf = float(np.mean(y_prob[mask]))
            ece += (np.sum(mask) / n) * abs(acc - conf)
    return round(float(ece), 4)


def _specificity(yt: np.ndarray, yp: np.ndarray) -> float:
    cm = confusion_matrix(yt, yp, labels=[0, 1])
    tn, fp = int(cm[0, 0]), int(cm[0, 1])
    return float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0


def evaluate_subgroup_fairness(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    sex_series: pd.Series,
    age_series: pd.Series,
    threshold: float = 0.50,
    min_reliable_sample_size: int = 30,
) -> dict[str, Any]:
    """Compute Fairlearn MetricFrame metrics, Wilson CIs, and small-sample warnings."""
    y_true_arr = np.asarray(y_true, dtype=int)
    y_prob_arr = np.asarray(y_prob, dtype=float)
    y_pred_arr = (y_prob_arr >= threshold).astype(int)

    def _map_sex(val: Any) -> str:
        if pd.isna(val):
            return "Unknown"
        try:
            iv = int(val)
        except (TypeError, ValueError):
            return "Unknown"
        return {0: "Female", 1: "Male"}.get(iv, "Unknown")

    sex_labels = sex_series.apply(_map_sex).astype(str)
    age_bands = pd.to_numeric(age_series, errors="coerce").apply(assign_age_band).astype(str)

    metrics = {
        "recall": lambda yt, yp: recall_score(yt, yp, zero_division=0),
        "specificity": _specificity,
        "false_negative_rate": false_negative_rate,
        "false_positive_rate": false_positive_rate,
        "precision": lambda yt, yp: precision_score(yt, yp, zero_division=0),
        "selection_rate": selection_rate,
    }

    small_sample_warnings: list[str] = []

    def _summarize_axis(sensitive: pd.Series, axis_name: str) -> dict[str, Any]:
        mf = MetricFrame(
            metrics=metrics,
            y_true=y_true_arr,
            y_pred=y_pred_arr,
            sensitive_features=sensitive,
        )
        by_group: dict[str, dict[str, Any]] = {}
        for grp in mf.by_group.index:
            mask = sensitive.to_numpy() == grp
            grp_row = mf.by_group.loc[grp]
            cnt = int(np.sum(mask))
            yt_g = y_true_arr[mask]
            yp_g = y_pred_arr[mask]
            pos_total = int(np.sum(yt_g == 1))
            neg_total = int(np.sum(yt_g == 0))
            tp = int(np.sum((yt_g == 1) & (yp_g == 1)))
            tn = int(np.sum((yt_g == 0) & (yp_g == 0)))
            fn = int(np.sum((yt_g == 1) & (yp_g == 0)))
            fp = int(np.sum((yt_g == 0) & (yp_g == 1)))

            if cnt < min_reliable_sample_size:
                small_sample_warnings.append(
                    f"{axis_name} subgroup '{grp}' has small sample size (n={cnt} < {min_reliable_sample_size}); interpret estimates cautiously."
                )

            by_group[str(grp)] = {
                "count": cnt,
                "positive_count": pos_total,
                "negative_count": neg_total,
                "small_sample_warning": cnt < min_reliable_sample_size,
                "positive_prevalence": round(float(np.mean(yt_g)), 4) if cnt > 0 else 0.0,
                "sensitivity": round(float(grp_row["recall"]), 4),
                "recall": round(float(grp_row["recall"]), 4),
                "specificity": round(float(grp_row["specificity"]), 4),
                "false_negative_rate": round(float(grp_row["false_negative_rate"]), 4),
                "false_positive_rate": round(float(grp_row["false_positive_rate"]), 4),
                "precision": round(float(grp_row["precision"]), 4),
                "selection_rate": round(float(grp_row["selection_rate"]), 4),
                "calibration_ece": _expected_calibration_error(yt_g, y_prob_arr[mask]),
                "confidence_intervals_95": {
                    "sensitivity": wilson_ci(tp, pos_total),
                    "specificity": wilson_ci(tn, neg_total),
                    "false_negative_rate": wilson_ci(fn, pos_total),
                    "false_positive_rate": wilson_ci(fp, neg_total),
                },
            }

        diffs = mf.difference()
        ratios = mf.ratio()
        return {
            "overall": {k: round(float(v), 4) for k, v in mf.overall.items()},
            "overall_calibration_ece": _expected_calibration_error(y_true_arr, y_prob_arr),
            "by_group": by_group,
            "max_difference": {k: round(float(v), 4) for k, v in diffs.items()},
            "min_max_ratio": {k: round(float(v), 4) for k, v in ratios.items()},
        }

    sex_audit = _summarize_axis(sex_labels, "Sex")
    age_audit = _summarize_axis(age_bands, "Age")

    fnr_gap_sex = sex_audit["max_difference"]["false_negative_rate"]
    fnr_gap_age = age_audit["max_difference"]["false_negative_rate"]
    fpr_gap_sex = sex_audit["max_difference"]["false_positive_rate"]
    fpr_gap_age = age_audit["max_difference"]["false_positive_rate"]

    alerts: list[str] = []
    if fnr_gap_sex > 0.10:
        alerts.append(f"False-negative rate gap across sex is {fnr_gap_sex:.2%} (>10% review threshold).")
    if fnr_gap_age > 0.10:
        alerts.append(f"False-negative rate gap across age bands is {fnr_gap_age:.2%} (>10% review threshold).")
    if fpr_gap_sex > 0.10:
        alerts.append(f"False-positive rate gap across sex is {fpr_gap_sex:.2%} (>10% review threshold).")
    if fpr_gap_age > 0.10:
        alerts.append(f"False-positive rate gap across age bands is {fpr_gap_age:.2%} (>10% review threshold).")

    return {
        "threshold": threshold,
        "by_sex": sex_audit,
        "by_age_band": age_audit,
        "fairness_alerts": alerts,
        "small_sample_warnings": small_sample_warnings,
        "bias_disclaimer": (
            "Subgroup fairness metrics describe error parity on the evaluated dataset only and do not "
            "establish absence of clinical or systemic bias."
        ),
    }
