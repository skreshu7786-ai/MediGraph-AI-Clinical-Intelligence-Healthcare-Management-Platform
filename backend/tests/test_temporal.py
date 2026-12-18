"""Unit tests for temporal feature engineering (Module 01)."""

import math
import pytest

from ml.temporal import (
    build_feature_dataframe,
    compute_temporal_summary,
    get_model_feature_names,
)


def test_single_visit_temporal_defaults() -> None:
    visits = [
        {"systolic_bp": 120.0, "fasting_glucose": 95.0, "hba1c": 5.4, "bmi": 24.0}
    ]
    summary = compute_temporal_summary(visits)
    assert summary["visit_count"] == 1.0
    assert summary["systolic_bp_slope"] == 0.0
    assert summary["systolic_bp_rolling_mean"] == 120.0
    assert summary["systolic_bp_std"] == 0.0


def test_multi_visit_slope_rolling_mean_and_std() -> None:
    visits = [
        {"systolic_bp": 120.0, "fasting_glucose": 90.0},
        {"systolic_bp": 130.0, "fasting_glucose": 100.0},
        {"systolic_bp": 140.0, "fasting_glucose": 110.0},
        {"systolic_bp": 150.0, "fasting_glucose": 120.0},
    ]
    summary = compute_temporal_summary(visits, rolling_window=3)
    assert summary["visit_count"] == 4.0
    assert summary["systolic_bp_slope"] == pytest.approx(10.0, rel=1e-3)
    assert summary["systolic_bp_rolling_mean"] == pytest.approx(140.0, rel=1e-3)
    assert summary["systolic_bp_std"] > 12.0


def test_missing_values_handled_explicitly_in_temporal_summary() -> None:
    visits = [
        {"systolic_bp": 120.0, "fasting_glucose": None},
        {"systolic_bp": None, "fasting_glucose": 105.0},
        {"systolic_bp": 130.0, "fasting_glucose": 115.0},
    ]
    summary = compute_temporal_summary(visits)
    assert summary["systolic_bp_slope"] == pytest.approx(5.0, rel=1e-3)
    assert summary["systolic_bp_rolling_mean"] == pytest.approx(125.0, rel=1e-3)
    assert math.isnan(summary["hba1c_rolling_mean"])


def test_build_feature_dataframe_matches_canonical_order() -> None:
    current = {"age": 60, "sex": 1, "systolic_bp": 142, "diastolic_bp": 88}
    prior = [{"age": 60, "sex": 1, "systolic_bp": 132, "diastolic_bp": 84}]
    df, temporal = build_feature_dataframe(current, prior)
    assert list(df.columns) == get_model_feature_names()
    assert len(df) == 1
    assert temporal["visit_count"] == 2.0
    assert df["systolic_bp_slope"].iloc[0] == pytest.approx(10.0, rel=1e-3)
