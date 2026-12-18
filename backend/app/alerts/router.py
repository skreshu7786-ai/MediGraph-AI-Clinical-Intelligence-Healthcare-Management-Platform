"""Clinical Alerts management API router."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.alerts.models import ClinicalAlert
from app.alerts.service import transition_alert
from app.audit.service import log_audit_event
from app.auth.dependencies import get_current_user, require_roles, verify_patient_access
from app.auth.models import User
from app.core.database import get_db
from app.patients.models import Patient

router = APIRouter(prefix="/alerts", tags=["Clinical Alerts"])


class AlertHistoryItem(BaseModel):
    id: int
    alert_id: int
    actor_email: str
    action: str
    comment: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClinicalAlertResponse(BaseModel):
    id: int
    patient_id: int
    patient_name: str | None = None
    visit_id: int | None
    audit_id: int | None
    assigned_doctor_id: int | None
    organization_id: int | None
    alert_type: str
    severity: str
    status: str
    title: str
    message: str
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    resolution_notes: str | None
    escalation_level: int = 0
    escalated_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    history: list[AlertHistoryItem] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class AlertActionRequest(BaseModel):
    comment: str | None = Field(default=None, max_length=1000)


class AlertCreateRequest(BaseModel):
    patient_id: int
    alert_type: Literal[
        "worsening_trend",
        "missing_measurements",
        "high_risk_review",
        "data_quality",
        "pending_review",
        "abnormal_vital",
        "missed_follow_up",
    ]
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    title: str = Field(..., min_length=3, max_length=200)
    message: str = Field(..., min_length=3, max_length=2000)


def _to_alert_response(db: Session, alert: ClinicalAlert) -> ClinicalAlertResponse:
    pat = db.query(Patient).filter(Patient.id == alert.patient_id).first()
    return ClinicalAlertResponse(
        id=alert.id,
        patient_id=alert.patient_id,
        patient_name=pat.full_name if pat else None,
        visit_id=alert.visit_id,
        audit_id=alert.audit_id,
        assigned_doctor_id=alert.assigned_doctor_id,
        organization_id=alert.organization_id,
        alert_type=alert.alert_type,
        severity=alert.severity,
        status=alert.status,
        title=alert.title,
        message=alert.message,
        acknowledged_at=alert.acknowledged_at,
        resolved_at=alert.resolved_at,
        resolution_notes=alert.resolution_notes,
        escalation_level=alert.escalation_level or 0,
        escalated_at=alert.escalated_at,
        created_at=alert.created_at,
        updated_at=alert.updated_at,
        history=[AlertHistoryItem.model_validate(h) for h in alert.history],
    )


@router.get("", response_model=list[ClinicalAlertResponse], summary="List authorized clinical alerts")
def list_alerts(
    status_filter: str | None = Query(default=None, alias="status"),
    severity: str | None = Query(default=None),
    alert_type: str | None = Query(default=None),
    patient_id: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> list[ClinicalAlertResponse]:
    """List alerts scoped by organization and doctor assignment."""
    query = db.query(ClinicalAlert)
    if current_user.role == "admin" and current_user.organization_id is not None:
        query = query.filter(ClinicalAlert.organization_id == current_user.organization_id)
    elif current_user.role == "doctor":
        if current_user.organization_id is not None:
            query = query.filter(ClinicalAlert.organization_id == current_user.organization_id)
        query = query.filter(
            (ClinicalAlert.assigned_doctor_id == current_user.id)
            | (ClinicalAlert.assigned_doctor_id.is_(None))
        )

    if status_filter:
        query = query.filter(ClinicalAlert.status == status_filter)
    if severity:
        query = query.filter(ClinicalAlert.severity == severity)
    if alert_type:
        query = query.filter(ClinicalAlert.alert_type == alert_type)
    if patient_id is not None:
        verify_patient_access(db, current_user, patient_id)
        query = query.filter(ClinicalAlert.patient_id == patient_id)

    rows = query.order_by(ClinicalAlert.created_at.desc(), ClinicalAlert.id.desc()).limit(limit).all()
    return [_to_alert_response(db, r) for r in rows]


@router.post(
    "",
    response_model=ClinicalAlertResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a manual clinical alert",
)
def create_manual_alert(
    payload: AlertCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> ClinicalAlertResponse:
    patient = verify_patient_access(db, current_user, payload.patient_id)
    from app.alerts.service import create_alert_if_not_duplicate

    alert = create_alert_if_not_duplicate(
        db,
        patient=patient,
        alert_type=payload.alert_type,
        severity=payload.severity,
        dedup_key=f"manual:{patient.id}:{payload.alert_type}:{payload.title[:40]}",
        title=payload.title,
        message=payload.message,
        actor_email=current_user.email,
    )
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active identical alert already exists for this patient.",
        )
    log_audit_event(
        db,
        user=current_user,
        action_type="alert_created",
        resource_type="clinical_alert",
        resource_id=alert.id,
        patient_id=patient.id,
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    db.commit()
    db.refresh(alert)
    return _to_alert_response(db, alert)


@router.post("/{alert_id}/acknowledge", response_model=ClinicalAlertResponse)
def acknowledge_alert(
    alert_id: int,
    payload: AlertActionRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> ClinicalAlertResponse:
    alert = db.query(ClinicalAlert).filter(ClinicalAlert.id == alert_id).first()
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    verify_patient_access(db, current_user, alert.patient_id)
    transition_alert(db, alert=alert, action="acknowledged", actor=current_user, comment=payload.comment)
    log_audit_event(
        db,
        user=current_user,
        action_type="alert_acknowledged",
        resource_type="clinical_alert",
        resource_id=alert.id,
        patient_id=alert.patient_id,
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    db.commit()
    db.refresh(alert)
    return _to_alert_response(db, alert)


@router.post("/{alert_id}/resolve", response_model=ClinicalAlertResponse)
def resolve_alert(
    alert_id: int,
    payload: AlertActionRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> ClinicalAlertResponse:
    alert = db.query(ClinicalAlert).filter(ClinicalAlert.id == alert_id).first()
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    verify_patient_access(db, current_user, alert.patient_id)
    transition_alert(db, alert=alert, action="resolved", actor=current_user, comment=payload.comment)
    log_audit_event(
        db,
        user=current_user,
        action_type="alert_resolved",
        resource_type="clinical_alert",
        resource_id=alert.id,
        patient_id=alert.patient_id,
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    db.commit()
    db.refresh(alert)
    return _to_alert_response(db, alert)


@router.post("/{alert_id}/comment", response_model=ClinicalAlertResponse)
def comment_on_alert(
    alert_id: int,
    payload: AlertActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> ClinicalAlertResponse:
    if not payload.comment or not payload.comment.strip():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Comment is required.")
    alert = db.query(ClinicalAlert).filter(ClinicalAlert.id == alert_id).first()
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    verify_patient_access(db, current_user, alert.patient_id)
    transition_alert(db, alert=alert, action="commented", actor=current_user, comment=payload.comment.strip())
    db.commit()
    db.refresh(alert)
    return _to_alert_response(db, alert)


@router.post("/{alert_id}/escalate", response_model=ClinicalAlertResponse)
def escalate_alert(
    alert_id: int,
    payload: AlertActionRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> ClinicalAlertResponse:
    alert = db.query(ClinicalAlert).filter(ClinicalAlert.id == alert_id).first()
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    verify_patient_access(db, current_user, alert.patient_id)
    if alert.status == "resolved":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot escalate a resolved alert.")
    transition_alert(
        db,
        alert=alert,
        action="escalated",
        actor=current_user,
        comment=payload.comment or "Escalated per clinical response policy",
    )
    log_audit_event(
        db,
        user=current_user,
        action_type="alert_escalated",
        resource_type="clinical_alert",
        resource_id=alert.id,
        patient_id=alert.patient_id,
        organization_id=alert.organization_id,
        ip_address=request.client.host if request.client else None,
        details={"escalation_level": alert.escalation_level, "severity": alert.severity},
        commit=False,
    )
    db.commit()
    db.refresh(alert)
    return _to_alert_response(db, alert)


@router.post("/run-escalations")
def run_alert_escalation_sweep(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> dict[str, int]:
    """Escalate unacknowledged high/critical open alerts matching clinical escalation rules."""
    query = db.query(ClinicalAlert).filter(
        ClinicalAlert.status == "open",
        ClinicalAlert.severity.in_(["high", "critical"]),
        ClinicalAlert.escalation_level == 0,
    )
    if current_user.role != "super_admin":
        query = query.filter(ClinicalAlert.organization_id == current_user.organization_id)
    candidates = query.all()
    for al in candidates:
        transition_alert(
            db,
            alert=al,
            action="escalated",
            actor=current_user,
            comment="Automated rule: unacknowledged high/critical open alert escalated to care leads.",
        )
    db.commit()
    return {"escalated_count": len(candidates)}
