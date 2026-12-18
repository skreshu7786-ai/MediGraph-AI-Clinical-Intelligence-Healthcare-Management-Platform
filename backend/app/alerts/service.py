"""Clinical alert creation (with deduplication), acknowledgement, and resolution service."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.admin.models import Notification
from app.alerts.models import AlertHistory, ClinicalAlert
from app.auth.models import User
from app.patients.models import Patient


def create_alert_if_not_duplicate(
    db: Session,
    *,
    patient: Patient,
    alert_type: str,
    severity: str,
    dedup_key: str,
    title: str,
    message: str,
    visit_id: int | None = None,
    audit_id: int | None = None,
    actor_email: str = "system@medigraph.local",
) -> ClinicalAlert | None:
    """Create a ClinicalAlert if no open/acknowledged alert with the same `dedup_key` exists."""
    existing = (
        db.query(ClinicalAlert)
        .filter(
            ClinicalAlert.patient_id == patient.id,
            ClinicalAlert.dedup_key == dedup_key,
            ClinicalAlert.status.in_(["open", "acknowledged"]),
        )
        .first()
    )
    if existing is not None:
        return None

    alert = ClinicalAlert(
        patient_id=patient.id,
        visit_id=visit_id,
        audit_id=audit_id,
        assigned_doctor_id=patient.assigned_doctor_id,
        organization_id=patient.organization_id,
        alert_type=alert_type,
        severity=severity,
        status="open",
        dedup_key=dedup_key,
        title=title,
        message=message,
    )
    db.add(alert)
    db.flush()

    db.add(
        AlertHistory(
            alert_id=alert.id,
            actor_id=None,
            actor_email=actor_email,
            action="created",
            comment=title,
        )
    )
    if patient.assigned_doctor_id:
        db.add(
            Notification(
                user_id=patient.assigned_doctor_id,
                alert_id=alert.id,
                title=title,
                message=message,
            )
        )
    return alert


def evaluate_and_trigger_visit_alerts(
    db: Session,
    *,
    patient: Patient,
    visit_id: int,
    reliability_dict: dict,
    patterns_dict: dict,
    actor: User | None = None,
) -> list[ClinicalAlert]:
    """Trigger deduplicated alerts for low data reliability, missing labs, or worsening trends."""
    created: list[ClinicalAlert] = []
    actor_email = actor.email if actor else "system@medigraph.local"

    if not reliability_dict.get("is_safe_to_predict", True):
        al = create_alert_if_not_duplicate(
            db,
            patient=patient,
            visit_id=visit_id,
            alert_type="data_quality",
            severity="high" if reliability_dict.get("critical_contradiction") else "medium",
            dedup_key=f"data_quality:{patient.id}:visit_{visit_id}",
            title=f"Low Data Reliability ({reliability_dict.get('score')}/100) for {patient.full_name}",
            message=reliability_dict.get("summary", "Verify contradictory or missing measurements."),
            actor_email=actor_email,
        )
        if al:
            created.append(al)

    missing_fields = reliability_dict.get("missing_fields") or []
    if len(missing_fields) >= 3:
        al = create_alert_if_not_duplicate(
            db,
            patient=patient,
            visit_id=visit_id,
            alert_type="missing_measurements",
            severity="medium",
            dedup_key=f"missing_measurements:{patient.id}:visit_{visit_id}",
            title=f"Incomplete Clinical Panel ({len(missing_fields)} missing fields)",
            message=f"Missing measurements: {', '.join(missing_fields[:6])}.",
            actor_email=actor_email,
        )
        if al:
            created.append(al)

    if patterns_dict.get("early_warning_triggered"):
        al = create_alert_if_not_duplicate(
            db,
            patient=patient,
            visit_id=visit_id,
            alert_type="worsening_trend",
            severity="high",
            dedup_key=f"worsening_trend:{patient.id}:visit_{visit_id}",
            title=f"Early Multi-Indicator Deterioration ({patterns_dict.get('worsening_count')} markers)",
            message=patterns_dict.get("summary", "Consecutive worsening detected across visits."),
            actor_email=actor_email,
        )
        if al:
            created.append(al)

    return created


def evaluate_and_trigger_prediction_alerts(
    db: Session,
    *,
    patient: Patient,
    audit_id: int,
    visit_id: int | None,
    overall_tier: str | None,
    actor: User,
) -> list[ClinicalAlert]:
    """Create high-priority clinical review alert when risk tier is High."""
    created: list[ClinicalAlert] = []
    if overall_tier == "High":
        al = create_alert_if_not_duplicate(
            db,
            patient=patient,
            visit_id=visit_id,
            audit_id=audit_id,
            alert_type="high_risk_review",
            severity="critical",
            dedup_key=f"high_risk_review:{patient.id}:audit_{audit_id}",
            title=f"High-Risk Assessment Review Required — {patient.full_name}",
            message=(
                f"Risk Assessment #{audit_id} classified overall risk tier as High. "
                "Decision support only — clinician review and confirmation required."
            ),
            actor_email=actor.email,
        )
        if al:
            created.append(al)
    return created


def transition_alert(
    db: Session,
    *,
    alert: ClinicalAlert,
    action: str,
    actor: User,
    comment: str | None = None,
) -> ClinicalAlert:
    """Acknowledge, resolve, or comment on a ClinicalAlert with full AlertHistory."""
    now = datetime.now(timezone.utc)
    if action == "acknowledged":
        alert.status = "acknowledged"
        alert.acknowledged_by_id = actor.id
        alert.acknowledged_at = now
    elif action == "resolved":
        alert.status = "resolved"
        alert.resolved_by_id = actor.id
        alert.resolved_at = now
        if comment:
            alert.resolution_notes = comment
    elif action == "escalated":
        alert.escalation_level = (alert.escalation_level or 0) + 1
        alert.escalated_at = now
        if alert.severity in {"low", "medium"}:
            alert.severity = "high"
        elif alert.severity == "high":
            alert.severity = "critical"
        admin_users = (
            db.query(User)
            .filter(
                User.is_active.is_(True),
                User.role.in_(["super_admin", "admin"]),
                (User.organization_id == alert.organization_id) | (User.role == "super_admin"),
            )
            .all()
        )
        for adm in admin_users:
            db.add(
                Notification(
                    user_id=adm.id,
                    alert_id=alert.id,
                    title=f"[ESCALATED L{alert.escalation_level}] {alert.title}",
                    message=comment or alert.message,
                )
            )

    db.add(
        AlertHistory(
            alert_id=alert.id,
            actor_id=actor.id,
            actor_email=actor.email,
            action=action,
            comment=comment,
        )
    )
    return alert
