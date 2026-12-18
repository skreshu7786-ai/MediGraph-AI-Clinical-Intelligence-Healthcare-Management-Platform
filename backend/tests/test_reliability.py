"""Unit tests for data reliability scoring and fail-safe validation (Module 04)."""

from ml.reliability import evaluate_data_reliability


def _valid_record() -> dict:
    return {
        "age": 54,
        "sex": 1,
        "systolic_bp": 128,
        "diastolic_bp": 80,
        "heart_rate": 74,
        "bmi": 26.4,
        "fasting_glucose": 98,
        "hba1c": 5.5,
        "total_cholesterol": 195,
        "ldl_cholesterol": 115,
        "hdl_cholesterol": 52,
        "creatinine": 0.95,
        "pregnancies": 0,
    }


def test_complete_valid_record_scores_100() -> None:
    report = evaluate_data_reliability(_valid_record())
    assert report.score == 100.0
    assert report.tier == "high"
    assert report.is_safe_to_predict is True
    assert report.critical_contradiction is False
    assert report.issues == []


def test_contradictory_bp_triggers_fail_safe() -> None:
    rec = _valid_record()
    rec["systolic_bp"] = 75
    rec["diastolic_bp"] = 95
    report = evaluate_data_reliability(rec)
    assert report.critical_contradiction is True
    assert report.is_safe_to_predict is False
    assert any(i.code == "contradictory_blood_pressure" for i in report.issues)


def test_missing_many_core_fields_drops_below_threshold() -> None:
    rec = {"age": 52, "sex": 0}
    report = evaluate_data_reliability(rec, fail_safe_threshold=50.0)
    assert report.score < 50.0
    assert report.tier == "low"
    assert report.is_safe_to_predict is False
    assert "systolic_bp" in report.missing_fields
    assert "fasting_glucose" in report.missing_fields


def test_out_of_range_values_reduce_score() -> None:
    rec = _valid_record()
    rec["heart_rate"] = 310
    rec["fasting_glucose"] = 850
    report = evaluate_data_reliability(rec)
    assert report.score <= 50.0
    assert sum(1 for i in report.issues if i.code == "out_of_range") == 2


def test_male_with_pregnancies_triggers_contradiction() -> None:
    rec = _valid_record()
    rec["sex"] = 1
    rec["pregnancies"] = 2
    report = evaluate_data_reliability(rec)
    assert report.critical_contradiction is True
    assert report.is_safe_to_predict is False
