"""Flat Visit, Vitals, Laboratory, Reliability, and Temporal Intelligence endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, verify_patient_access
from app.auth.models import User
from app.core.config import get_settings
from app.core.database import get_db
from app.visits.models import Visit
from app.visits.schemas import VisitResponse
from app.visits.twin import visit_to_clinical_dict
from ml.patterns import detect_early_risk_patterns
from ml.reliability import evaluate_data_reliability
from ml.temporal import TRACKED_TEMPORAL_MEASURES, compute_temporal_summary

visits_flat_router = APIRouter(prefix="/visits", tags=["Visits"])
vitals_router = APIRouter(prefix="/vitals", tags=["Vitals"])
lab_router = APIRouter(prefix="/laboratory", tags=["Laboratory"])
reliability_router = APIRouter(prefix="/reliability", tags=["Data Reliability"])
temporal_router = APIRouter(prefix="/temporal", tags=["Temporal Intelligence"])


@visits_flat_router.get("/{visit_id}", response_model=VisitResponse)
def get_visit_by_id(
    visit_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VisitResponse:
    visit = db.query(Visit).filter(Visit.id == visit_id).first()
    if visit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found.")
    verify_patient_access(db, current_user, visit.patient_id)
    return VisitResponse.model_validate(visit)


@vitals_router.get("/{patient_id}")
def get_patient_vitals(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    verify_patient_access(db, current_user, patient_id)
    visits = (
        db.query(Visit)
        .filter(Visit.patient_id == patient_id)
        .order_by(Visit.visit_date.asc(), Visit.id.asc())
        .all()
    )
    return [
        {
            "visit_id": v.id,
            "visit_date": str(v.visit_date),
            "systolic_bp": v.systolic_bp,
            "diastolic_bp": v.diastolic_bp,
            "heart_rate": v.heart_rate,
            "respiratory_rate": v.respiratory_rate,
            "body_temperature": v.body_temperature,
            "oxygen_saturation": v.oxygen_saturation,
            "height_cm": v.height_cm,
            "weight_kg": v.weight_kg,
            "bmi": v.bmi,
        }
        for v in visits
    ]


@lab_router.get("/{patient_id}")
def get_patient_labs(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    verify_patient_access(db, current_user, patient_id)
    visits = (
        db.query(Visit)
        .filter(Visit.patient_id == patient_id)
        .order_by(Visit.visit_date.asc(), Visit.id.asc())
        .all()
    )
    return [
        {
            "visit_id": v.id,
            "visit_date": str(v.visit_date),
            "fasting_glucose": v.fasting_glucose,
            "hba1c": v.hba1c,
            "total_cholesterol": v.total_cholesterol,
            "ldl_cholesterol": v.ldl_cholesterol,
            "hdl_cholesterol": v.hdl_cholesterol,
            "triglycerides": v.triglycerides,
            "creatinine": v.creatinine,
            "insulin": v.insulin,
        }
        for v in visits
    ]


@reliability_router.post("/evaluate")
def evaluate_payload_reliability(
    payload: dict[str, Any],
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Independent clinical data quality & reliability assessment."""
    settings = get_settings()
    report = evaluate_data_reliability(
        payload, fail_safe_threshold=settings.RELIABILITY_FAIL_SAFE_THRESHOLD
    )
    res = report.to_dict()
    res["recommendation"] = (
        "Acceptable for AI risk estimation."
        if report.is_safe_to_predict
        else "Clinician review required: verify flagged missing or contradictory measurements before using risk estimates."
    )
    return res


@temporal_router.get("/analyze/{patient_id}")
def analyze_patient_temporal_trends(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Compute longitudinal rates of change, missing periods, and early-warning trends."""
    patient = verify_patient_access(db, current_user, patient_id)
    visits = (
        db.query(Visit)
        .filter(Visit.patient_id == patient_id)
        .order_by(Visit.visit_date.asc(), Visit.id.asc())
        .all()
    )
    if not visits:
        return {
            "patient_id": patient_id,
            "visit_count": 0,
            "measures": {},
            "early_risk_patterns": detect_early_risk_patterns([]).to_dict(),
            "data_confidence": "insufficient_history",
        }

    timeline = [visit_to_clinical_dict(patient, v) for v in visits]
    summary = compute_temporal_summary(timeline)
    patterns = detect_early_risk_patterns(timeline).to_dict()

    measures: dict[str, Any] = {}
    for col in TRACKED_TEMPORAL_MEASURES:
        vals = [v.get(col) for v in timeline]
        non_null = [x for x in vals if x is not None]
        rm = summary[f"{col}_rolling_mean"]
        prev_val = non_null[-2] if len(non_null) >= 2 else None
        curr_val = non_null[-1] if non_null else None
        delta = round(float(curr_val) - float(prev_val), 3) if curr_val is not None and prev_val is not None else None
        measures[col] = {
            "current": curr_val,
            "previous": prev_val,
            "delta_from_previous": delta,
            "slope": summary[f"{col}_slope"],
            "rolling_mean": None if rm != rm else rm,
            "std": summary[f"{col}_std"],
            "observed_visits": len(non_null),
            "missing_visits": len(vals) - len(non_null),
        }

    # Check visit date gaps > 180 days
    long_gaps: list[dict[str, Any]] = []
    for i in range(1, len(visits)):
        gap_days = (visits[i].visit_date - visits[i - 1].visit_date).days
        if gap_days > 180:
            long_gaps.append(
                {
                    "from_date": str(visits[i - 1].visit_date),
                    "to_date": str(visits[i].visit_date),
                    "gap_days": gap_days,
                }
            )

    confidence = "high" if len(visits) >= 3 else "moderate" if len(visits) == 2 else "low"
    return {
        "patient_id": patient_id,
        "visit_count": len(visits),
        "measures": measures,
        "long_measurement_gaps": long_gaps,
        "early_risk_patterns": patterns,
        "data_confidence": confidence,
        "disclaimer": "Trends support clinical monitoring and do not imply diagnostic certainty.",
    }
