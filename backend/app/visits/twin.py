"""Patient Digital Health Twin snapshot builder and visit diff engine (Module 06)."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from ml.patterns import detect_early_risk_patterns
from ml.reliability import evaluate_data_reliability
from ml.temporal import TRACKED_TEMPORAL_MEASURES, compute_temporal_summary

TWIN_TRACKED_FIELDS: list[str] = [
    "bmi",
    "height_cm",
    "weight_kg",
    "systolic_bp",
    "diastolic_bp",
    "heart_rate",
    "respiratory_rate",
    "body_temperature",
    "oxygen_saturation",
    "fasting_glucose",
    "hba1c",
    "total_cholesterol",
    "ldl_cholesterol",
    "hdl_cholesterol",
    "triglycerides",
    "creatinine",
    "insulin",
    "chest_pain_type",
    "exercise_angina",
    "st_depression",
]


def visit_to_clinical_dict(patient: Any, visit: Any) -> dict[str, Any]:
    """Merge patient baseline attributes with a visit's measurements."""
    return {
        "visit_id": getattr(visit, "id", None),
        "visit_date": str(getattr(visit, "visit_date", "")),
        "age": float(patient.age),
        "sex": int(patient.sex),
        "smoking_status": int(patient.smoking_status),
        "family_history_cvd": int(patient.family_history_cvd),
        "family_history_diabetes": int(patient.family_history_diabetes),
        "pregnancies": int(patient.pregnancies),
        "bmi": visit.bmi,
        "height_cm": getattr(visit, "height_cm", None),
        "weight_kg": getattr(visit, "weight_kg", None),
        "systolic_bp": visit.systolic_bp,
        "diastolic_bp": visit.diastolic_bp,
        "heart_rate": visit.heart_rate,
        "respiratory_rate": getattr(visit, "respiratory_rate", None),
        "body_temperature": getattr(visit, "body_temperature", None),
        "oxygen_saturation": getattr(visit, "oxygen_saturation", None),
        "fasting_glucose": visit.fasting_glucose,
        "hba1c": visit.hba1c,
        "total_cholesterol": visit.total_cholesterol,
        "ldl_cholesterol": visit.ldl_cholesterol,
        "hdl_cholesterol": visit.hdl_cholesterol,
        "triglycerides": visit.triglycerides,
        "creatinine": visit.creatinine,
        "insulin": visit.insulin,
        "chest_pain_type": visit.chest_pain_type,
        "exercise_angina": visit.exercise_angina,
        "st_depression": visit.st_depression,
    }


def build_digital_twin_snapshot(
    patient: Any,
    chronological_visits: Sequence[Any],
    risk_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build structured JSON Digital Health Twin for the latest visit in `chronological_visits`."""
    clinical_timeline = [visit_to_clinical_dict(patient, v) for v in chronological_visits]
    latest = clinical_timeline[-1]
    temporal = compute_temporal_summary(clinical_timeline)
    reliability = evaluate_data_reliability(latest)
    patterns = detect_early_risk_patterns(clinical_timeline)

    return {
        "schema_version": "twin-v1",
        "patient": {
            "id": patient.id,
            "external_code": patient.external_code,
            "age": patient.age,
            "sex": "Male" if patient.sex == 1 else "Female",
            "smoking_status": patient.smoking_status,
            "family_history_cvd": bool(patient.family_history_cvd),
            "family_history_diabetes": bool(patient.family_history_diabetes),
        },
        "visit": {
            "visit_id": latest.get("visit_id"),
            "visit_date": latest.get("visit_date"),
            "visit_number": len(clinical_timeline),
        },
        "vitals_and_labs": {k: latest.get(k) for k in TWIN_TRACKED_FIELDS},
        "temporal_dynamics": {
            "visit_count": int(temporal["visit_count"]),
            "measures": {
                col: {
                    "slope": temporal[f"{col}_slope"],
                    "rolling_mean": None
                    if temporal[f"{col}_rolling_mean"] != temporal[f"{col}_rolling_mean"]
                    else temporal[f"{col}_rolling_mean"],
                    "std": temporal[f"{col}_std"],
                }
                for col in TRACKED_TEMPORAL_MEASURES
            },
        },
        "reliability": reliability.to_dict(),
        "early_risk_patterns": patterns.to_dict(),
        "risk_summary": risk_summary or {},
    }


def compute_twin_diff(
    twin_before: Mapping[str, Any],
    twin_after: Mapping[str, Any],
) -> dict[str, Any]:
    """Compute field-level delta between two visit Digital Health Twin snapshots."""
    v_before = twin_before.get("vitals_and_labs", {})
    v_after = twin_after.get("vitals_and_labs", {})

    changes: list[dict[str, Any]] = []
    for field in TWIN_TRACKED_FIELDS:
        old_val = v_before.get(field)
        new_val = v_after.get(field)
        if old_val == new_val:
            continue
        delta: float | None = None
        if isinstance(old_val, (int, float)) and isinstance(new_val, (int, float)):
            delta = round(float(new_val) - float(old_val), 3)
        changes.append(
            {
                "field": field,
                "before": old_val,
                "after": new_val,
                "delta": delta,
                "direction": (
                    "increased"
                    if delta is not None and delta > 0
                    else "decreased"
                    if delta is not None and delta < 0
                    else "changed"
                ),
            }
        )

    rel_before = twin_before.get("reliability", {}).get("score")
    rel_after = twin_after.get("reliability", {}).get("score")
    return {
        "from_visit": twin_before.get("visit", {}),
        "to_visit": twin_after.get("visit", {}),
        "changed_field_count": len(changes),
        "changes": changes,
        "reliability_delta": (
            round(float(rel_after) - float(rel_before), 1)
            if rel_before is not None and rel_after is not None
            else None
        ),
    }
