"""Administration Console, User Provisioning, Model Governance, and System Health API router."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.admin.models import Notification, SystemSetting
from app.alerts.models import ClinicalAlert
from app.audit.models import AuditEvent, PredictionAudit
from app.audit.service import log_audit_event, verify_audit_chain
from app.auth.dependencies import get_current_user, require_roles
from app.auth.models import LoginAttempt, User
from app.auth.rbac import get_permissions_for_role
from app.auth.schemas import UserResponse
from app.core.config import get_settings
from app.core.database import get_db
from app.core.neo4j_client import get_graph_service
from app.core.security import hash_password
from app.orgs.models import Organization
from app.outcomes.models import ClinicalOutcome
from app.patients.models import Patient, PatientAssignment
from app.predict.models import ModelEvaluation, ModelVersion
from app.reports.models import PatientDocument
from app.visits.models import Visit

admin_router = APIRouter(prefix="/admin", tags=["Administration"])
users_router = APIRouter(prefix="/users", tags=["User Management"])


class AdminUserCreateRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["super_admin", "admin", "doctor", "researcher", "patient"] = "doctor"
    organization_id: int | None = None
    clinic_id: int | None = None


class AdminUserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    role: Literal["super_admin", "admin", "doctor", "researcher", "patient"] | None = None
    organization_id: int | None = None
    clinic_id: int | None = None
    is_active: bool | None = None


class AssignmentRequest(BaseModel):
    patient_id: int
    doctor_id: int
    is_primary: bool = True


class SettingUpdateRequest(BaseModel):
    value: str
    value_type: Literal["string", "float", "int", "bool"] = "string"
    description: str | None = None


class ModelStatusUpdateRequest(BaseModel):
    status: Literal["draft", "validated", "approved", "retired"]
    is_active: bool | None = None
    notes: str | None = None


def _user_out(u: User) -> UserResponse:
    return UserResponse(
        id=u.id,
        email=u.email,
        full_name=u.full_name,
        role=u.role,
        organization_id=u.organization_id,
        clinic_id=u.clinic_id,
        is_active=u.is_active,
        last_login_at=u.last_login_at,
        created_at=u.created_at,
        permissions=get_permissions_for_role(u.role),
    )


@users_router.get("", response_model=list[UserResponse])
def list_all_users(
    role: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin")),
) -> list[UserResponse]:
    query = db.query(User)
    if current_user.role != "super_admin":
        if current_user.organization_id is not None:
            query = query.filter(User.organization_id == current_user.organization_id)
        else:
            query = query.filter(User.organization_id.is_(None))
    if role:
        query = query.filter(User.role == role)
    return [_user_out(u) for u in query.order_by(User.id.asc()).all()]


@users_router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def provision_user(
    payload: AdminUserCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin")),
) -> UserResponse:
    if payload.role == "super_admin" and current_user.role != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only super_admin can provision another super_admin.",
        )
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered.")

    org_id = payload.organization_id
    if current_user.role != "super_admin":
        org_id = current_user.organization_id

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        organization_id=org_id,
        clinic_id=payload.clinic_id,
    )
    db.add(user)
    db.flush()
    log_audit_event(
        db,
        user=current_user,
        action_type="admin_user_created",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
        details={"created_email": user.email, "role": user.role},
        commit=False,
    )
    db.commit()
    db.refresh(user)
    return _user_out(user)


@users_router.patch("/{user_id}", response_model=UserResponse)
def update_user_account(
    user_id: int,
    payload: AdminUserUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin")),
) -> UserResponse:
    target = db.query(User).filter(User.id == user_id).first()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if current_user.role != "super_admin" and target.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")
    if payload.role == "super_admin" and current_user.role != "super_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot promote to super_admin.")

    changes = payload.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(target, k, v)
    log_audit_event(
        db,
        user=current_user,
        action_type="admin_user_updated",
        resource_type="user",
        resource_id=target.id,
        ip_address=request.client.host if request.client else None,
        details=changes,
        commit=False,
    )
    db.commit()
    db.refresh(target)
    return _user_out(target)


@admin_router.post("/assignments")
def assign_doctor_to_patient(
    payload: AssignmentRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin")),
) -> dict[str, Any]:
    patient = db.query(Patient).filter(Patient.id == payload.patient_id).first()
    doctor = db.query(User).filter(User.id == payload.doctor_id, User.role == "doctor").first()
    if patient is None or doctor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient or doctor not found.")
    if current_user.role != "super_admin" and patient.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization assignment denied.")

    existing = (
        db.query(PatientAssignment)
        .filter(
            PatientAssignment.patient_id == patient.id,
            PatientAssignment.doctor_id == doctor.id,
        )
        .first()
    )
    if existing is None:
        existing = PatientAssignment(
            patient_id=patient.id,
            doctor_id=doctor.id,
            assigned_by_id=current_user.id,
            is_primary=payload.is_primary,
            is_active=True,
        )
        db.add(existing)
    else:
        existing.is_active = True
        existing.is_primary = payload.is_primary

    if payload.is_primary:
        patient.assigned_doctor_id = doctor.id

    log_audit_event(
        db,
        user=current_user,
        action_type="patient_assigned",
        resource_type="patient_assignment",
        resource_id=patient.id,
        patient_id=patient.id,
        ip_address=request.client.host if request.client else None,
        details={"doctor_id": doctor.id, "doctor_email": doctor.email},
        commit=False,
    )
    db.commit()
    return {"status": "assigned", "patient_id": patient.id, "doctor_id": doctor.id}


@admin_router.get("/models")
def list_model_versions(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("super_admin", "admin", "doctor", "researcher")),
) -> list[dict[str, Any]]:
    models = db.query(ModelVersion).order_by(ModelVersion.disease.asc(), ModelVersion.id.desc()).all()
    out: list[dict[str, Any]] = []
    for m in models:
        evals = [
            {
                "id": e.id,
                "dataset_name": e.dataset_name,
                "split_name": e.split_name,
                "sample_size": e.sample_size,
                "auroc": e.auroc,
                "auprc": e.auprc,
                "sensitivity": e.sensitivity,
                "specificity": e.specificity,
                "precision": e.precision,
                "f1": e.f1,
                "brier_score": e.brier_score,
                "calibration_ece": e.calibration_ece,
                "conformal_coverage": e.conformal_coverage,
                "created_at": e.created_at.isoformat(),
            }
            for e in m.evaluations
        ]
        out.append(
            {
                "id": m.id,
                "disease": m.disease,
                "version": m.version,
                "algorithm": m.algorithm,
                "artifact_path": m.artifact_path,
                "status": m.status,
                "is_active": m.is_active,
                "thresholds_json": m.thresholds_json,
                "training_dataset": m.training_dataset,
                "notes": m.notes,
                "approved_at": m.approved_at.isoformat() if m.approved_at else None,
                "created_at": m.created_at.isoformat(),
                "evaluations": evals,
            }
        )
    return out


@admin_router.patch("/models/{model_id}")
def update_model_governance(
    model_id: int,
    payload: ModelStatusUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin")),
) -> dict[str, Any]:
    mv = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    if mv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model version not found.")
    mv.status = payload.status
    if payload.notes is not None:
        mv.notes = payload.notes
    if payload.status == "approved":
        mv.approved_by_id = current_user.id
        mv.approved_at = datetime.now(timezone.utc)
    if payload.is_active is not None:
        if payload.is_active:
            if mv.status != "approved":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Only approved model versions can be activated.",
                )
            db.query(ModelVersion).filter(
                ModelVersion.disease == mv.disease, ModelVersion.id != mv.id
            ).update({"is_active": False})
        mv.is_active = payload.is_active

    log_audit_event(
        db,
        user=current_user,
        action_type="model_governance_updated",
        resource_type="model_version",
        resource_id=mv.id,
        ip_address=request.client.host if request.client else None,
        details={"version": mv.version, "status": mv.status, "is_active": mv.is_active},
        commit=False,
    )
    db.commit()
    return {"id": mv.id, "version": mv.version, "status": mv.status, "is_active": mv.is_active}


@admin_router.get("/security-events")
def get_security_events(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin")),
) -> dict[str, Any]:
    attempts = db.query(LoginAttempt).order_by(LoginAttempt.created_at.desc()).limit(limit).all()
    ev_query = db.query(AuditEvent)
    if current_user.role != "super_admin":
        if current_user.organization_id is not None:
            ev_query = ev_query.filter(AuditEvent.organization_id == current_user.organization_id)
        else:
            ev_query = ev_query.filter(AuditEvent.user_id == current_user.id)
    events = ev_query.order_by(AuditEvent.id.desc()).limit(limit).all()
    chain_status = verify_audit_chain(db)

    return {
        "audit_chain_integrity": chain_status,
        "login_attempts": [
            {
                "id": a.id,
                "email": a.email,
                "success": a.success,
                "ip_address": a.ip_address,
                "reason": a.reason,
                "created_at": a.created_at.isoformat(),
            }
            for a in attempts
        ],
        "audit_events": [
            {
                "id": e.id,
                "user_email": e.user_email,
                "action_type": e.action_type,
                "resource_type": e.resource_type,
                "resource_id": e.resource_id,
                "patient_id": e.patient_id,
                "ip_address": e.ip_address,
                "details": e.details_json,
                "event_hash": e.event_hash[:16] + "...",
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ],
    }


@admin_router.get("/settings")
def list_system_settings(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("super_admin", "admin")),
) -> list[dict[str, Any]]:
    rows = db.query(SystemSetting).order_by(SystemSetting.key.asc()).all()
    return [
        {
            "key": r.key,
            "value": r.value,
            "value_type": r.value_type,
            "description": r.description,
            "updated_at": r.updated_at.isoformat(),
        }
        for r in rows
    ]


@admin_router.put("/settings/{key}")
def upsert_system_setting(
    key: str,
    payload: SettingUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin")),
) -> dict[str, Any]:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if row is None:
        row = SystemSetting(
            key=key,
            value=payload.value,
            value_type=payload.value_type,
            description=payload.description,
            updated_by_id=current_user.id,
        )
        db.add(row)
    else:
        row.value = payload.value
        row.value_type = payload.value_type
        if payload.description is not None:
            row.description = payload.description
        row.updated_by_id = current_user.id
    log_audit_event(
        db,
        user=current_user,
        action_type="setting_updated",
        resource_type="system_setting",
        resource_id=key,
        ip_address=request.client.host if request.client else None,
        details={"value": payload.value},
        commit=False,
    )
    db.commit()
    return {"key": row.key, "value": row.value, "value_type": row.value_type}


@admin_router.get("/system-health")
def system_health_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin")),
) -> dict[str, Any]:
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    graph_stats = get_graph_service().get_stats()
    if current_user.role == "super_admin":
        counts = {
            "organizations": db.query(Organization).count(),
            "users": db.query(User).count(),
            "patients": db.query(Patient).count(),
            "visits": db.query(Visit).count(),
            "prediction_audits": db.query(PredictionAudit).count(),
            "clinical_alerts": db.query(ClinicalAlert).count(),
            "clinical_outcomes": db.query(ClinicalOutcome).count(),
            "patient_documents": db.query(PatientDocument).count(),
            "audit_events": db.query(AuditEvent).count(),
        }
    else:
        org_id = current_user.organization_id
        org_pat_ids = [
            r[0]
            for r in db.query(Patient.id)
            .filter(Patient.organization_id == org_id if org_id is not None else Patient.organization_id.is_(None))
            .all()
        ]
        counts = {
            "organizations": 1 if org_id is not None else 0,
            "users": db.query(User).filter(User.organization_id == org_id).count(),
            "patients": len(org_pat_ids),
            "visits": db.query(Visit).filter(Visit.patient_id.in_(org_pat_ids)).count() if org_pat_ids else 0,
            "prediction_audits": (
                db.query(PredictionAudit).filter(PredictionAudit.patient_id.in_(org_pat_ids)).count()
                if org_pat_ids
                else 0
            ),
            "clinical_alerts": (
                db.query(ClinicalAlert).filter(ClinicalAlert.organization_id == org_id).count()
                if org_id is not None
                else 0
            ),
            "clinical_outcomes": (
                db.query(ClinicalOutcome).filter(ClinicalOutcome.patient_id.in_(org_pat_ids)).count()
                if org_pat_ids
                else 0
            ),
            "patient_documents": (
                db.query(PatientDocument).filter(PatientDocument.patient_id.in_(org_pat_ids)).count()
                if org_pat_ids
                else 0
            ),
            "audit_events": db.query(AuditEvent).filter(AuditEvent.organization_id == org_id).count(),
        }

    return {
        "database_connected": db_ok,
        "database_dialect": db.bind.dialect.name if db.bind else "unknown",
        "app_env": settings.APP_ENV,
        "knowledge_graph": graph_stats,
        "counts": counts,
    }


@admin_router.get("/notifications")
def list_my_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": n.id,
            "alert_id": n.alert_id,
            "title": n.title,
            "message": n.message,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@admin_router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    n = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if n is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}
