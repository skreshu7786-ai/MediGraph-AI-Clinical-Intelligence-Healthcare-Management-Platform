"""Clinical risk prediction & explainability API router."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.alerts.service import evaluate_and_trigger_prediction_alerts
from app.audit.models import PredictionAudit
from app.audit.schemas import PredictionAuditResponse
from app.audit.service import log_audit_event
from app.auth.dependencies import get_current_user, require_roles, verify_patient_access
from app.auth.models import User
from app.core.database import get_db
from app.predict.models import ModelVersion
from app.predict.schemas import DISCLAIMER, PredictRequest, PredictResponse
from app.predict.service import run_clinical_prediction
from app.visits.models import Visit
from app.visits.twin import visit_to_clinical_dict

router = APIRouter(prefix="/predict", tags=["Clinical Risk Prediction"])
predictions_router = APIRouter(prefix="/predictions", tags=["Clinical Risk Prediction"])
explanations_router = APIRouter(prefix="/explanations", tags=["Explainable AI"])

MODEL_LIMITATIONS = [
    "Trained on harmonized UCI Heart Disease, Pima Indians Diabetes, and synthetic longitudinal cohorts; requires local clinical validation before autonomous care use.",
    "Probability estimates indicate statistical association, not a clinical diagnosis.",
    "SHAP feature attributions reflect model behavior and do not establish causal treatment effects.",
]


@router.post(
    "",
    response_model=PredictResponse,
    summary="Run reliability-gated disease risk prediction, XAI, uncertainty, counterfactuals & graph",
)
def predict_risk(
    payload: PredictRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "doctor", "admin")),
) -> PredictResponse:
    """Evaluate patient or what-if clinical snapshot and persist an append-only audit record."""
    prior_visits: list[dict[str, Any]] = []
    target_visit: Visit | None = None
    current_visit: dict[str, Any] = {}
    patient = None

    if payload.patient_id is not None:
        patient = verify_patient_access(db, current_user, payload.patient_id)
        visits = (
            db.query(Visit)
            .filter(Visit.patient_id == payload.patient_id)
            .order_by(Visit.visit_date.asc(), Visit.id.asc())
            .all()
        )
        if payload.visit_id is not None:
            target_visit = next((v for v in visits if v.id == payload.visit_id), None)
            if target_visit is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Visit not found for this patient.",
                )
            idx = visits.index(target_visit)
            prior_visits = [visit_to_clinical_dict(patient, v) for v in visits[:idx]]
            current_visit = visit_to_clinical_dict(patient, target_visit)
        elif visits:
            target_visit = visits[-1]
            prior_visits = [visit_to_clinical_dict(patient, v) for v in visits[:-1]]
            current_visit = visit_to_clinical_dict(patient, target_visit)
        else:
            current_visit = {
                "age": float(patient.age),
                "sex": int(patient.sex),
                "smoking_status": int(patient.smoking_status),
                "family_history_cvd": int(patient.family_history_cvd),
                "family_history_diabetes": int(patient.family_history_diabetes),
                "pregnancies": int(patient.pregnancies),
            }
    elif payload.clinical_inputs is not None:
        current_visit = dict(payload.clinical_inputs)
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either `patient_id` or `clinical_inputs`.",
        )

    is_what_if = False
    if payload.clinical_inputs and payload.patient_id is not None:
        current_visit.update(payload.clinical_inputs)
    if payload.what_if_overrides:
        is_what_if = True
        current_visit.update(payload.what_if_overrides)

    active_models = (
        db.query(ModelVersion)
        .filter(ModelVersion.is_active.is_(True), ModelVersion.status == "approved")
        .order_by(ModelVersion.id.desc())
        .all()
    )
    active_overrides: dict[str, dict[str, Any]] = {}
    for mv in active_models:
        if mv.disease not in active_overrides:
            active_overrides[mv.disease] = {
                "version": mv.version,
                "artifact_path": mv.artifact_path,
                "thresholds_json": mv.thresholds_json,
            }

    result = run_clinical_prediction(
        current_visit=current_visit,
        prior_visits=prior_visits,
        force_predict=payload.force_predict,
        include_counterfactuals=payload.include_counterfactuals,
        include_graph=payload.include_graph,
        graph_hops=payload.graph_hops,
        active_model_overrides=active_overrides or None,
    )

    preds = result.get("predictions") or {}
    cvd = preds.get("cardiovascular") or {}
    dm = preds.get("diabetes") or {}
    is_ood = bool(
        (cvd.get("ood") or {}).get("is_ood") or (dm.get("ood") or {}).get("is_ood")
    )
    early_warn = bool((result.get("early_risk_patterns") or {}).get("early_warning_triggered"))
    mv_map = result.get("model_versions") or {}
    cvd_ver = mv_map.get("cardiovascular") or active_overrides.get("cardiovascular", {}).get("version") or "cardiovascular-xgb-v1.0"
    dm_ver = mv_map.get("diabetes") or active_overrides.get("diabetes", {}).get("version") or "diabetes-xgb-v1.0"
    model_version = f"{cvd_ver}|{dm_ver}"
    limitations = list(MODEL_LIMITATIONS)
    if is_ood:
        limitations.append("Input flagged as out-of-distribution relative to training cohorts.")
    if not result["reliability"]["is_safe_to_predict"]:
        limitations.append("Data reliability below safety threshold; verify flagged measurements.")

    now_iso = datetime.now(timezone.utc).isoformat()
    audit = PredictionAudit(
        patient_id=payload.patient_id,
        visit_id=target_visit.id if target_visit else None,
        clinician_email=current_user.email,
        status=result["status"],
        overall_risk_tier=result.get("overall_risk_tier"),
        cvd_probability=cvd.get("calibrated_probability"),
        diabetes_probability=dm.get("calibrated_probability"),
        reliability_score=float(result["reliability"]["score"]),
        is_ood=is_ood,
        early_warning_triggered=early_warn,
        is_what_if_simulation=is_what_if,
        model_name="MediGraph Dual-Risk XGBoost",
        model_version=model_version,
        data_quality_status=result["reliability"]["tier"],
        review_status="pending",
        limitations_json=limitations,
        input_snapshot_json=current_visit,
        explanation_json={
            "generated_at": now_iso,
            "model_version": model_version,
            "warnings": result["warnings"],
            "decision_support_insights": result["decision_support_insights"],
            "cvd_top_shap": (result.get("explanations") or {}).get("cardiovascular", {}).get("top_contributions", []),
            "diabetes_top_shap": (result.get("explanations") or {}).get("diabetes", {}).get("top_contributions", []),
        },
    )
    db.add(audit)
    db.flush()

    if patient is not None and not is_what_if and result["status"] == "completed":
        evaluate_and_trigger_prediction_alerts(
            db,
            patient=patient,
            audit_id=audit.id,
            visit_id=target_visit.id if target_visit else None,
            overall_tier=result.get("overall_risk_tier"),
            actor=current_user,
        )

    if target_visit is not None and not is_what_if and result["status"] == "completed":
        twin_copy = dict(target_visit.digital_twin_json or {})
        twin_copy["risk_summary"] = {
            "overall_tier": result["overall_risk_tier"],
            "cvd_probability": cvd.get("calibrated_probability"),
            "cvd_tier": cvd.get("risk_tier"),
            "diabetes_probability": dm.get("calibrated_probability"),
            "diabetes_tier": dm.get("risk_tier"),
            "audit_id": audit.id,
        }
        target_visit.digital_twin_json = twin_copy

    log_audit_event(
        db,
        user=current_user,
        action_type="prediction_run",
        resource_type="prediction_audit",
        resource_id=audit.id,
        patient_id=payload.patient_id,
        ip_address=request.client.host if request.client else None,
        details={
            "status": result["status"],
            "overall_risk_tier": result.get("overall_risk_tier"),
            "is_what_if": is_what_if,
        },
        commit=False,
    )
    db.commit()
    db.refresh(audit)

    return PredictResponse(
        audit_id=audit.id,
        status=result["status"],
        disclaimer=DISCLAIMER,
        patient_id=payload.patient_id,
        visit_id=target_visit.id if target_visit else None,
        assessment_date=audit.created_at.isoformat(),
        model_name=audit.model_name,
        model_version=audit.model_version,
        data_quality_status=audit.data_quality_status,
        review_status=audit.review_status,
        prediction_limitations=limitations,
        is_what_if_simulation=is_what_if,
        overall_risk_tier=result.get("overall_risk_tier"),
        reliability=result["reliability"],
        warnings=result["warnings"],
        temporal_summary=result.get("temporal_summary"),
        early_risk_patterns=result.get("early_risk_patterns"),
        predictions=result.get("predictions"),
        explanations=result.get("explanations"),
        counterfactuals=result.get("counterfactuals"),
        knowledge_graph=result.get("knowledge_graph"),
        decision_support_insights=result["decision_support_insights"],
    )


@predictions_router.post("", response_model=PredictResponse)
def predict_risk_v1(
    payload: PredictRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "doctor", "admin")),
) -> PredictResponse:
    return predict_risk(payload=payload, request=request, db=db, current_user=current_user)


@predictions_router.get("", response_model=list[PredictionAuditResponse])
def list_predictions(
    patient_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> list[PredictionAuditResponse]:
    query = db.query(PredictionAudit)
    if patient_id is not None:
        verify_patient_access(db, current_user, patient_id)
        query = query.filter(PredictionAudit.patient_id == patient_id)
    elif current_user.role == "doctor":
        query = query.filter(PredictionAudit.clinician_email == current_user.email)
    rows = query.order_by(PredictionAudit.created_at.desc()).limit(limit).all()
    return [PredictionAuditResponse.model_validate(r) for r in rows]


@explanations_router.get("/{audit_id}")
def get_prediction_explanation(
    audit_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    audit = db.query(PredictionAudit).filter(PredictionAudit.id == audit_id).first()
    if audit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    if audit.patient_id is not None:
        verify_patient_access(db, current_user, audit.patient_id)
    exp = audit.explanation_json or {}
    return {
        "audit_id": audit.id,
        "patient_id": audit.patient_id,
        "model_name": audit.model_name,
        "model_version": audit.model_version,
        "explanation_timestamp": exp.get("generated_at") or audit.created_at.isoformat(),
        "limitations": audit.limitations_json or MODEL_LIMITATIONS,
        "cardiovascular_shap": exp.get("cvd_top_shap", []),
        "diabetes_shap": exp.get("diabetes_top_shap", []),
        "decision_support_insights": exp.get("decision_support_insights", []),
        "disclaimer": "Feature importance reflects statistical model contribution, not causal proof.",
    }
