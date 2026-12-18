"""Clinical Outcome Tracking & Live Validation Metrics API router."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sqlalchemy.orm import Session

from app.audit.models import PredictionAudit
from app.audit.service import log_audit_event
from app.auth.dependencies import get_current_user, require_roles, verify_patient_access
from app.auth.models import User
from app.core.database import get_db
from app.outcomes.models import ClinicalOutcome
from app.patients.models import Patient

router = APIRouter(prefix="/outcomes", tags=["Clinical Outcomes"])


class OutcomeCreateRequest(BaseModel):
    audit_id: int
    follow_up_date: date
    outcome_status: Literal["event_occurred", "no_event", "lost_to_follow_up", "pending"]
    target_disease: Literal["cardiovascular", "diabetes"] = "cardiovascular"
    clinician_assessment: str = Field(..., min_length=3, max_length=2000)
    supporting_observations: str | None = Field(default=None, max_length=2000)
    follow_up_notes: str | None = Field(default=None, max_length=2000)


class OutcomeResponse(BaseModel):
    id: int
    audit_id: int
    patient_id: int
    recorded_by_email: str
    follow_up_date: date
    outcome_status: str
    target_disease: str
    observed_positive: bool | None
    clinician_assessment: str
    supporting_observations: str | None
    follow_up_notes: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.get("", response_model=list[OutcomeResponse])
def list_outcomes(
    patient_id: int | None = Query(default=None),
    outcome_status: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "researcher")),
) -> list[OutcomeResponse]:
    query = db.query(ClinicalOutcome)
    if patient_id is not None:
        if current_user.role != "researcher":
            verify_patient_access(db, current_user, patient_id)
        query = query.filter(ClinicalOutcome.patient_id == patient_id)
    elif current_user.role in {"doctor", "admin"} and current_user.organization_id is not None:
        org_patient_ids = [
            p.id
            for p in db.query(Patient.id)
            .filter(Patient.organization_id == current_user.organization_id)
            .all()
        ]
        query = query.filter(ClinicalOutcome.patient_id.in_(org_patient_ids))

    if outcome_status:
        query = query.filter(ClinicalOutcome.outcome_status == outcome_status)

    rows = query.order_by(ClinicalOutcome.follow_up_date.desc(), ClinicalOutcome.id.desc()).limit(limit).all()
    return [OutcomeResponse.model_validate(r) for r in rows]


@router.post("", response_model=OutcomeResponse, status_code=status.HTTP_201_CREATED)
def record_outcome(
    payload: OutcomeCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> OutcomeResponse:
    """Record an observed clinical outcome without interpreting missing follow-up as negative."""
    audit = db.query(PredictionAudit).filter(PredictionAudit.id == payload.audit_id).first()
    if audit is None or audit.patient_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Linked patient prediction audit not found.",
        )
    verify_patient_access(db, current_user, audit.patient_id)

    observed_pos: bool | None = None
    if payload.outcome_status == "event_occurred":
        observed_pos = True
    elif payload.outcome_status == "no_event":
        observed_pos = False
    # For "lost_to_follow_up" or "pending", observed_positive remains None!

    row = ClinicalOutcome(
        audit_id=audit.id,
        patient_id=audit.patient_id,
        recorded_by_id=current_user.id,
        recorded_by_email=current_user.email,
        follow_up_date=payload.follow_up_date,
        outcome_status=payload.outcome_status,
        target_disease=payload.target_disease,
        observed_positive=observed_pos,
        clinician_assessment=payload.clinician_assessment,
        supporting_observations=payload.supporting_observations,
        follow_up_notes=payload.follow_up_notes,
    )
    db.add(row)
    log_audit_event(
        db,
        user=current_user,
        action_type="outcome_recorded",
        resource_type="clinical_outcome",
        resource_id=audit.id,
        patient_id=audit.patient_id,
        ip_address=request.client.host if request.client else None,
        details={
            "outcome_status": payload.outcome_status,
            "target_disease": payload.target_disease,
        },
        commit=False,
    )
    db.commit()
    db.refresh(row)
    return OutcomeResponse.model_validate(row)


@router.get("/performance")
def compute_outcome_performance(
    target_disease: str = Query(default="cardiovascular", pattern="^(cardiovascular|diabetes)$"),
    threshold: float = Query(default=0.30, ge=0.05, le=0.95),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "researcher")),
) -> dict[str, Any]:
    """Compare predicted probabilities against resolved clinical outcomes (excludes pending/lost)."""
    outcomes = (
        db.query(ClinicalOutcome)
        .filter(ClinicalOutcome.target_disease == target_disease)
        .all()
    )
    if current_user.role in {"doctor", "admin"} and current_user.organization_id is not None:
        org_pids = {
            p.id
            for p in db.query(Patient.id)
            .filter(Patient.organization_id == current_user.organization_id)
            .all()
        }
        outcomes = [o for o in outcomes if o.patient_id in org_pids]

    pending_or_lost = sum(1 for o in outcomes if o.observed_positive is None)
    resolved_pairs: list[tuple[float, int]] = []
    for o in outcomes:
        if o.observed_positive is None:
            continue
        audit = db.query(PredictionAudit).filter(PredictionAudit.id == o.audit_id).first()
        if audit is None:
            continue
        prob = (
            audit.cvd_probability if target_disease == "cardiovascular" else audit.diabetes_probability
        )
        if prob is not None:
            resolved_pairs.append((float(prob), int(o.observed_positive)))

    if not resolved_pairs:
        return {
            "target_disease": target_disease,
            "total_outcomes": len(outcomes),
            "resolved_count": 0,
            "pending_or_lost_count": pending_or_lost,
            "note": "No resolved outcomes with model probabilities yet. Missing/pending follow-up is never treated as negative.",
            "metrics": None,
        }

    y_prob = np.array([p[0] for p in resolved_pairs], dtype=float)
    y_true = np.array([p[1] for p in resolved_pairs], dtype=int)
    y_pred = (y_prob >= threshold).astype(int)

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1])
    sensitivity = float(recall_score(y_true, y_pred, zero_division=0))
    specificity = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0
    precision = float(precision_score(y_true, y_pred, zero_division=0))
    brier = float(brier_score_loss(y_true, y_prob))
    has_both_classes = len(np.unique(y_true)) == 2
    auroc = round(float(roc_auc_score(y_true, y_prob)), 4) if has_both_classes else None
    auprc = round(float(average_precision_score(y_true, y_prob)), 4) if has_both_classes else None

    return {
        "target_disease": target_disease,
        "threshold": threshold,
        "total_outcomes": len(outcomes),
        "resolved_count": len(resolved_pairs),
        "pending_or_lost_count": pending_or_lost,
        "note": "Missing or lost-to-follow-up cases are excluded from negative counts.",
        "metrics": {
            "sensitivity": round(sensitivity, 4),
            "recall": round(sensitivity, 4),
            "specificity": round(specificity, 4),
            "precision": round(precision, 4),
            "auroc": auroc,
            "auprc": auprc,
            "brier_score": round(brier, 4),
            "mean_predicted_risk": round(float(np.mean(y_prob)), 4),
            "observed_event_rate": round(float(np.mean(y_true)), 4),
            "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        },
    }
