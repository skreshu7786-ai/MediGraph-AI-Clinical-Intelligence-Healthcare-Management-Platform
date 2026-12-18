"""Unit tests for early risk pattern detection (Module 07)."""

from ml.patterns import detect_early_risk_patterns


def test_insufficient_visits_does_not_trigger() -> None:
    visits = [
        {"systolic_bp": 120, "fasting_glucose": 95, "bmi": 25.0},
        {"systolic_bp": 130, "fasting_glucose": 110, "bmi": 26.0},
    ]
    report = detect_early_risk_patterns(visits)
    assert report.early_warning_triggered is False
    assert report.worsening_count == 0


def test_three_or_more_worsening_indicators_triggers_alert() -> None:
    visits = [
        {
            "systolic_bp": 122,
            "fasting_glucose": 96,
            "hba1c": 5.5,
            "hdl_cholesterol": 55,
            "bmi": 26.0,
        },
        {
            "systolic_bp": 131,
            "fasting_glucose": 112,
            "hba1c": 5.9,
            "hdl_cholesterol": 50,
            "bmi": 26.0,
        },
        {
            "systolic_bp": 140,
            "fasting_glucose": 128,
            "hba1c": 6.4,
            "hdl_cholesterol": 44,
            "bmi": 26.0,
        },
    ]
    report = detect_early_risk_patterns(visits)
    assert report.early_warning_triggered is True
    assert report.worsening_count == 4
    indicators = {w.indicator for w in report.worsening_indicators}
    assert {"systolic_bp", "fasting_glucose", "hba1c", "hdl_cholesterol"} == indicators


def test_fewer_than_three_worsening_does_not_trigger() -> None:
    visits = [
        {"systolic_bp": 122, "fasting_glucose": 96, "bmi": 27.0},
        {"systolic_bp": 130, "fasting_glucose": 106, "bmi": 26.5},
        {"systolic_bp": 138, "fasting_glucose": 116, "bmi": 26.0},
    ]
    report = detect_early_risk_patterns(visits)
    assert report.early_warning_triggered is False
    assert report.worsening_count == 2
