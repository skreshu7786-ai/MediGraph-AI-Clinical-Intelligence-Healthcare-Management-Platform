"""Append-only Decision Audit, Clinician Feedback & Clinical Dashboard Summary API router."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timezone
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.alerts.models import ClinicalAlert
from app.audit.models import AuditEvent, ClinicianFeedback, PredictionAudit
from app.audit.schemas import (
    ClinicianFeedbackCreate,
    ClinicianFeedbackResponse,
    PredictionAuditResponse,
)
from app.audit.service import log_audit_event
from app.auth.dependencies import (
    get_current_user,
    require_roles,
    scope_patient_query,
    verify_patient_access,
)
from app.auth.models import User
from app.communications.models import Appointment
from app.core.config import get_settings
from app.core.database import get_db
from app.patients.models import Patient
from app.visits.models import Visit

router = APIRouter(prefix="/audit", tags=["Decision Audit & Dashboard"])
dashboard_router = APIRouter(prefix="/dashboard", tags=["Clinical Dashboard"])


@router.get(
    "",
    response_model=list[PredictionAuditResponse],
    summary="List append-only prediction audits with authorization scoping",
)
def list_audits(
    patient_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    risk_tier: str | None = Query(default=None),
    review_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> list[PredictionAuditResponse]:
    """Return authorized prediction audit entries ordered newest-first."""
    query = db.query(PredictionAudit)
    if patient_id is not None:
        verify_patient_access(db, current_user, patient_id)
        query = query.filter(PredictionAudit.patient_id == patient_id)
    elif current_user.role in {"admin", "doctor"}:
        allowed_pids = [
            p.id for p in scope_patient_query(db.query(Patient), db, current_user).all()
        ]
        query = query.filter(
            (PredictionAudit.patient_id.in_(allowed_pids))
            | (PredictionAudit.clinician_email == current_user.email)
        )

    if status_filter:
        query = query.filter(PredictionAudit.status == status_filter)
    if risk_tier:
        query = query.filter(PredictionAudit.overall_risk_tier == risk_tier)
    if review_status:
        query = query.filter(PredictionAudit.review_status == review_status)

    rows = (
        query.order_by(PredictionAudit.created_at.desc(), PredictionAudit.id.desc())
        .limit(limit)
        .all()
    )
    return [PredictionAuditResponse.model_validate(r) for r in rows]


@router.get(
    "/events",
    summary="Search and filter immutable security and clinical audit events",
)
def list_audit_events(
    action_type: str | None = Query(default=None),
    user_email: str | None = Query(default=None),
    patient_id: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> list[dict[str, Any]]:
    query = db.query(AuditEvent)
    if current_user.role != "super_admin":
        if current_user.organization_id is not None:
            query = query.filter(AuditEvent.organization_id == current_user.organization_id)
        else:
            query = query.filter(AuditEvent.user_id == current_user.id)
    if current_user.role == "doctor":
        allowed_pids = [
            p.id for p in scope_patient_query(db.query(Patient), db, current_user).all()
        ]
        query = query.filter(
            (AuditEvent.user_id == current_user.id) | (AuditEvent.patient_id.in_(allowed_pids))
        )
    if action_type:
        query = query.filter(AuditEvent.action_type == action_type)
    if user_email:
        query = query.filter(AuditEvent.user_email.ilike(f"%{user_email.strip()}%"))
    if patient_id is not None:
        verify_patient_access(db, current_user, patient_id)
        query = query.filter(AuditEvent.patient_id == patient_id)

    rows = query.order_by(AuditEvent.id.desc()).limit(limit).all()
    return [
        {
            "id": e.id,
            "user_email": e.user_email,
            "patient_id": e.patient_id,
            "action_type": e.action_type,
            "resource_type": e.resource_type,
            "resource_id": e.resource_id,
            "details": e.details_json,
            "created_at": e.created_at.isoformat(),
        }
        for e in rows
    ]


@dashboard_router.get("/summary")
@router.get(
    "/dashboard/summary",
    summary="Aggregate real-time clinical dashboard metrics across authorized patients, visits, alerts, and audits",
)
def get_dashboard_summary(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None),
    risk_tier: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Calculate live cohort risk distribution, trends, alerts, pending reviews, and clinical activities."""
    if current_user.role == "researcher":
        all_patients = (
            db.query(Patient)
            .filter(Patient.is_active.is_(True), Patient.consent_status == "granted")
            .all()
        )
    elif current_user.role == "patient":
        all_patients = (
            db.query(Patient)
            .filter(Patient.patient_user_id == current_user.id, Patient.is_active.is_(True))
            .all()
        )
    else:
        all_patients = scope_patient_query(db.query(Patient), db, current_user).all()

    active_patients = [p for p in all_patients if p.is_active]
    if search:
        term = search.strip().lower()
        filtered_patients = [
            p
            for p in active_patients
            if term in p.full_name.lower()
            or term in p.external_code.lower()
            or (p.mrn and term in p.mrn.lower())
        ]
    else:
        filtered_patients = active_patients

    patient_ids = [p.id for p in filtered_patients]
    visit_q = db.query(Visit).filter(Visit.patient_id.in_(patient_ids)) if patient_ids else None
    if visit_q is not None:
        if date_from:
            visit_q = visit_q.filter(Visit.visit_date >= date_from)
        if date_to:
            visit_q = visit_q.filter(Visit.visit_date <= date_to)
        visits = visit_q.order_by(Visit.visit_date.asc()).all()
    else:
        visits = []

    audit_q = db.query(PredictionAudit)
    if current_user.role not in {"super_admin", "researcher"}:
        if patient_ids:
            audit_q = audit_q.filter(
                (PredictionAudit.patient_id.in_(patient_ids))
                | (PredictionAudit.clinician_email == current_user.email)
            )
        else:
            audit_q = audit_q.filter(PredictionAudit.clinician_email == current_user.email)
    if date_from:
        audit_q = audit_q.filter(
            PredictionAudit.created_at >= datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc)
        )
    if date_to:
        audit_q = audit_q.filter(
            PredictionAudit.created_at <= datetime.combine(date_to, datetime.max.time(), tzinfo=timezone.utc)
        )
    if risk_tier:
        audit_q = audit_q.filter(PredictionAudit.overall_risk_tier == risk_tier)
    audits = audit_q.order_by(PredictionAudit.created_at.desc(), PredictionAudit.id.desc()).all()

    audit_ids = [a.id for a in audits]
    feedbacks = (
        db.query(ClinicianFeedback).filter(ClinicianFeedback.audit_id.in_(audit_ids)).all()
        if audit_ids
        else []
    )
    risk_distribution = {"Low": 0, "Medium": 0, "High": 0, "Unassessed": 0}
    early_warning_patients: list[dict[str, Any]] = []
    low_reliability_patients: list[dict[str, Any]] = []

    for p in filtered_patients:
        if not p.visits:
            tier = "Unassessed"
            if not risk_tier or risk_tier.lower() == "unassessed":
                risk_distribution["Unassessed"] += 1
            continue
        last_v = p.visits[-1]
        twin = last_v.digital_twin_json or {}
        tier = (twin.get("risk_summary") or {}).get("overall_tier") or "Unassessed"
        if risk_tier and tier.lower() != risk_tier.lower():
            continue
        if tier in risk_distribution:
            risk_distribution[tier] += 1
        else:
            risk_distribution["Unassessed"] += 1

        patterns = twin.get("early_risk_patterns") or {}
        if patterns.get("early_warning_triggered"):
            early_warning_patients.append(
                {
                    "patient_id": p.id,
                    "external_code": p.external_code,
                    "full_name": p.full_name if current_user.role != "researcher" else f"Subject #{p.id}",
                    "worsening_count": patterns.get("worsening_count", 0),
                    "summary": patterns.get("summary", ""),
                }
            )
        if last_v.reliability_score < 50.0:
            low_reliability_patients.append(
                {
                    "patient_id": p.id,
                    "external_code": p.external_code,
                    "full_name": p.full_name if current_user.role != "researcher" else f"Subject #{p.id}",
                    "reliability_score": last_v.reliability_score,
                }
            )

    # Active clinical alerts
    alert_q = db.query(ClinicalAlert).filter(ClinicalAlert.status.in_(["open", "acknowledged"]))
    if patient_ids:
        alert_q = alert_q.filter(ClinicalAlert.patient_id.in_(patient_ids))
    elif current_user.role not in {"super_admin"}:
        alert_q = alert_q.filter(ClinicalAlert.id == -1)
    open_alerts = alert_q.order_by(ClinicalAlert.created_at.desc()).limit(10).all()

    # Registration & Visit trends by YYYY-MM
    reg_counter = Counter(p.created_at.strftime("%Y-%m") for p in filtered_patients)
    visit_counter = Counter(v.visit_date.strftime("%Y-%m") for v in visits)
    all_months = sorted(set(reg_counter.keys()) | set(visit_counter.keys()))
    trends = [
        {"month": m, "registrations": reg_counter.get(m, 0), "visits": visit_counter.get(m, 0)}
        for m in all_months[-12:]
    ]

    # Recent activities
    ev_q = db.query(AuditEvent)
    if current_user.role == "super_admin":
        pass
    elif current_user.role == "researcher":
        ev_q = ev_q.filter(AuditEvent.id == -1)
    elif current_user.role == "patient":
        ev_q = ev_q.filter(
            (AuditEvent.user_id == current_user.id) | (AuditEvent.patient_id.in_(patient_ids or [-1]))
        )
    elif current_user.organization_id is not None:
        ev_q = ev_q.filter(AuditEvent.organization_id == current_user.organization_id)
    else:
        ev_q = ev_q.filter(AuditEvent.user_id == current_user.id)
    recent_events = ev_q.order_by(AuditEvent.id.desc()).limit(10).all()

    pending_reviews = sum(1 for a in audits if a.review_status == "pending")
    high_risk_assessments = sum(1 for a in audits if a.overall_risk_tier == "High")
    medium_risk_assessments = sum(1 for a in audits if a.overall_risk_tier == "Medium")
    low_risk_assessments = sum(1 for a in audits if a.overall_risk_tier == "Low")
    agree_count = sum(1 for f in feedbacks if f.agreement == "agree")
    disagree_count = sum(1 for f in feedbacks if f.agreement == "disagree")

    # Active doctors count scoped to org (or platform for super_admin)
    doc_q = db.query(User).filter(User.role == "doctor", User.is_active.is_(True))
    if current_user.role != "super_admin" and current_user.organization_id is not None:
        doc_q = doc_q.filter(User.organization_id == current_user.organization_id)
    active_doctors = doc_q.count()

    # Disease-specific CVD & Diabetes probability breakdowns
    def _disease_stats(probs: list[float]) -> dict[str, Any]:
        if not probs:
            return {"assessed_count": 0, "avg_probability": None, "high_count": 0, "medium_count": 0, "low_count": 0}
        return {
            "assessed_count": len(probs),
            "avg_probability": round(sum(probs) / len(probs), 4),
            "high_count": sum(1 for x in probs if x >= 0.65),
            "medium_count": sum(1 for x in probs if 0.30 <= x < 0.65),
            "low_count": sum(1 for x in probs if x < 0.30),
        }

    cvd_probs = [float(a.cvd_probability) for a in audits if a.cvd_probability is not None and not a.is_what_if_simulation]
    dm_probs = [float(a.diabetes_probability) for a in audits if a.diabetes_probability is not None and not a.is_what_if_simulation]

    # Follow-up & appointment statistics
    appt_rows = (
        db.query(Appointment).filter(Appointment.patient_id.in_(patient_ids)).all()
        if patient_ids
        else []
    )
    follow_up_stats = {
        "total_appointments": len(appt_rows),
        "requested": sum(1 for ap in appt_rows if ap.status.lower() in {"pending", "requested"}),
        "confirmed": sum(1 for ap in appt_rows if ap.status.lower() == "confirmed"),
        "completed": sum(1 for ap in appt_rows if ap.status.lower() == "completed"),
        "missed": sum(1 for ap in appt_rows if ap.status.lower() == "missed"),
        "rejected": sum(1 for ap in appt_rows if ap.status.lower() == "rejected"),
        "reschedule_requested": sum(1 for ap in appt_rows if ap.status.lower() == "reschedule requested"),
    }

    # Clinical alert status statistics
    all_pat_alerts = (
        db.query(ClinicalAlert).filter(ClinicalAlert.patient_id.in_(patient_ids)).all()
        if patient_ids
        else []
    )
    alert_stats = {
        "open": sum(1 for al in all_pat_alerts if al.status == "open"),
        "acknowledged": sum(1 for al in all_pat_alerts if al.status == "acknowledged"),
        "resolved": sum(1 for al in all_pat_alerts if al.status == "resolved"),
        "escalated": sum(1 for al in all_pat_alerts if (al.escalation_level or 0) > 0),
    }

    # Population biomarker trends by month
    pop_buckets: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for v in visits:
        ym = v.visit_date.strftime("%Y-%m")
        for col in ("systolic_bp", "fasting_glucose", "hba1c", "bmi"):
            val = getattr(v, col, None)
            if val is not None:
                pop_buckets[ym][col].append(float(val))
    population_trends = []
    for ym in sorted(pop_buckets.keys())[-12:]:
        b = pop_buckets[ym]
        population_trends.append(
            {
                "month": ym,
                "avg_systolic_bp": round(sum(b["systolic_bp"]) / len(b["systolic_bp"]), 1) if b["systolic_bp"] else None,
                "avg_glucose": round(sum(b["fasting_glucose"]) / len(b["fasting_glucose"]), 1) if b["fasting_glucose"] else None,
                "avg_hba1c": round(sum(b["hba1c"]) / len(b["hba1c"]), 2) if b["hba1c"] else None,
                "avg_bmi": round(sum(b["bmi"]) / len(b["bmi"]), 1) if b["bmi"] else None,
            }
        )

    # Model evaluation summary (only real metrics from evaluation_report.json)
    model_perf: dict[str, Any] = {}
    eval_path = Path(get_settings().MODEL_DIR) / "evaluation_report.json"
    if eval_path.exists():
        try:
            rep = json.loads(eval_path.read_text(encoding="utf-8"))
            for d_name, d_obj in (rep.get("models") or {}).items():
                m = d_obj.get("metrics") or {}
                model_perf[d_name] = {
                    "model_version": d_obj.get("model_version"),
                    "auroc": m.get("auroc"),
                    "auprc": m.get("auprc"),
                    "brier_score": m.get("brier_score"),
                    "calibration_ece": m.get("calibration_ece"),
                }
        except Exception:
            model_perf = {}

    return {
        "disclaimer": "Decision support only. Not a diagnosis. A clinician makes the final decision.",
        "counts": {
            "patients": len(all_patients),
            "active_patients": len(active_patients),
            "active_doctors": active_doctors,
            "visits": len(visits),
            "prediction_audits": len(audits),
            "high_risk_assessments": high_risk_assessments,
            "medium_risk_assessments": medium_risk_assessments,
            "low_risk_assessments": low_risk_assessments,
            "pending_clinical_reviews": pending_reviews,
            "open_alerts": len(open_alerts),
            "feedback_entries": len(feedbacks),
            "early_warnings_active": len(early_warning_patients),
            "low_reliability_alerts": len(low_reliability_patients),
        },
        "risk_distribution": risk_distribution,
        "cardiovascular_stats": _disease_stats(cvd_probs),
        "diabetes_stats": _disease_stats(dm_probs),
        "follow_up_stats": follow_up_stats,
        "alert_stats": alert_stats,
        "population_trends": population_trends,
        "model_performance_snapshot": model_perf,
        "trends": trends,
        "recent_patients": [
            {
                "id": p.id,
                "external_code": p.external_code,
                "full_name": p.full_name if current_user.role != "researcher" else f"Subject #{p.id}",
                "created_at": p.created_at.isoformat(),
            }
            for p in sorted(filtered_patients, key=lambda x: x.created_at, reverse=True)[:5]
        ],
        "recent_alerts": [
            {
                "id": al.id,
                "patient_id": None if current_user.role == "researcher" else al.patient_id,
                "alert_type": al.alert_type,
                "severity": al.severity,
                "status": al.status,
                "title": f"[{al.alert_type}] De-identified Subject #{al.patient_id}"
                if current_user.role == "researcher"
                else al.title,
                "created_at": al.created_at.isoformat(),
            }
            for al in open_alerts
        ],
        "early_warning_patients": early_warning_patients,
        "low_reliability_patients": low_reliability_patients,
        "feedback_summary": {
            "total": len(feedbacks),
            "agree": agree_count,
            "disagree": disagree_count,
            "uncertain": len(feedbacks) - agree_count - disagree_count,
        },
        "recent_audits": [
            {
                "id": a.id,
                "patient_id": a.patient_id,
                "status": a.status,
                "overall_risk_tier": a.overall_risk_tier,
                "cvd_probability": a.cvd_probability,
                "diabetes_probability": a.diabetes_probability,
                "reliability_score": a.reliability_score,
                "review_status": a.review_status,
                "is_ood": a.is_ood,
                "early_warning_triggered": a.early_warning_triggered,
                "created_at": a.created_at.isoformat(),
            }
            for a in audits[:8]
        ],
        "recent_activities": [
            {
                "id": ev.id,
                "user_email": ev.user_email,
                "action_type": ev.action_type,
                "resource_type": ev.resource_type,
                "resource_id": ev.resource_id,
                "created_at": ev.created_at.isoformat(),
            }
            for ev in recent_events
        ],
    }


@router.get(
    "/{audit_id}",
    response_model=PredictionAuditResponse,
    summary="Inspect a single append-only prediction audit record",
)
def get_audit_detail(
    audit_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> PredictionAuditResponse:
    audit = db.query(PredictionAudit).filter(PredictionAudit.id == audit_id).first()
    if audit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit record not found.")
    if audit.patient_id is not None:
        verify_patient_access(db, current_user, audit.patient_id)
    return PredictionAuditResponse.model_validate(audit)


@router.post(
    "/{audit_id}/feedback",
    response_model=ClinicianFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit append-only clinician feedback & decision record",
)
def submit_clinician_feedback(
    audit_id: int,
    payload: ClinicianFeedbackCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "doctor", "admin")),
) -> ClinicianFeedbackResponse:
    """Append clinician agreement, reasoning, follow-up decision, and observed outcome."""
    audit = db.query(PredictionAudit).filter(PredictionAudit.id == audit_id).first()
    if audit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit record not found.")
    if audit.patient_id is not None:
        verify_patient_access(db, current_user, audit.patient_id)

    entry = ClinicianFeedback(
        audit_id=audit_id,
        clinician_email=current_user.email,
        agreement=payload.agreement,
        clinical_notes=payload.clinical_notes,
        observed_outcome=payload.observed_outcome,
        follow_up_decision=payload.follow_up_decision,
    )
    audit.review_status = (
        "accepted" if payload.agreement == "agree" else "disagreed" if payload.agreement == "disagree" else "reviewed"
    )
    db.add(entry)
    log_audit_event(
        db,
        user=current_user,
        action_type="clinician_feedback_recorded",
        resource_type="prediction_audit",
        resource_id=audit_id,
        patient_id=audit.patient_id,
        ip_address=request.client.host if request.client else None,
        details={"agreement": payload.agreement, "review_status": audit.review_status},
        commit=False,
    )
    db.commit()
    db.refresh(entry)
    return ClinicianFeedbackResponse.model_validate(entry)
