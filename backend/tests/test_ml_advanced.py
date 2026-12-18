"""Unit tests for uncertainty, OOD detection, counterfactuals, and fairness."""

import numpy as np
import pandas as pd

from ml.fairness import evaluate_subgroup_fairness
from ml.temporal import get_model_feature_names
from ml.uncertainty import FeatureOODDetector, probability_to_risk_tier


def test_risk_tier_thresholds() -> None:
    assert probability_to_risk_tier(0.15) == "Low"
    assert probability_to_risk_tier(0.45) == "Medium"
    assert probability_to_risk_tier(0.75) == "High"


def test_ood_detector_flags_extreme_inputs() -> None:
    cols = get_model_feature_names()
    rng = np.random.default_rng(7)
    train_df = pd.DataFrame(rng.normal(100, 10, size=(200, len(cols))), columns=cols)
    detector = FeatureOODDetector(z_threshold=3.5).fit(train_df)

    normal_row = pd.DataFrame([np.full(len(cols), 102.0)], columns=cols)
    assert detector.check(normal_row).is_ood is False

    extreme_row = normal_row.copy()
    extreme_row.loc[0, "systolic_bp"] = 350.0
    extreme_row.loc[0, "fasting_glucose"] = 480.0
    ood_report = detector.check(extreme_row)
    assert ood_report.is_ood is True
    assert ood_report.max_abs_z > 5.0


def test_fairness_auditor_computes_sex_and_age_metrics() -> None:
    y_true = np.array([1, 0, 1, 1, 0, 0, 1, 0, 1, 0, 1, 0])
    y_prob = np.array([0.8, 0.2, 0.7, 0.3, 0.1, 0.4, 0.9, 0.2, 0.6, 0.3, 0.85, 0.15])
    sex = pd.Series([0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1])
    age = pd.Series([35, 42, 55, 68, 70, 30, 50, 66, 40, 72, 58, 38])

    report = evaluate_subgroup_fairness(y_true, y_prob, sex, age)
    assert "Female" in report["by_sex"]["by_group"]
    assert "Male" in report["by_sex"]["by_group"]
    assert set(["<45", "45-64", "65+"]).issubset(report["by_age_band"]["by_group"].keys())
    assert "recall" in report["by_sex"]["overall"]
    assert "specificity" in report["by_sex"]["overall"]
    assert "false_negative_rate" in report["by_sex"]["overall"]
    assert len(report["small_sample_warnings"]) >= 1
    assert "confidence_intervals_95" in report["by_sex"]["by_group"]["Female"]


def test_fairness_handles_missing_demographics() -> None:
    y_true = np.array([1, 0, 1, 0])
    y_prob = np.array([0.7, 0.2, 0.8, 0.3])
    sex = pd.Series([0, None, 1, np.nan])
    age = pd.Series([35, np.nan, 55, None])

    report = evaluate_subgroup_fairness(y_true, y_prob, sex, age)
    assert "Unknown" in report["by_sex"]["by_group"]
    assert "Unknown" in report["by_age_band"]["by_group"]
