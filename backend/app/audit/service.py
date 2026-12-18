"""Tamper-evident hash-chained security and clinical AuditEvent service."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.audit.models import AuditEvent
from app.auth.models import User


def _compute_event_hash(
    prev_hash: str,
    created_at_iso: str,
    user_email: str | None,
    action_type: str,
    resource_type: str,
    resource_id: str | None,
    details_json: dict[str, Any],
) -> str:
    canonical = json.dumps(
        {
            "prev_hash": prev_hash,
            "created_at": created_at_iso,
            "user_email": user_email,
            "action_type": action_type,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "details": details_json,
        },
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def log_audit_event(
    db: Session,
    *,
    action_type: str,
    resource_type: str,
    resource_id: str | int | None = None,
    user: User | None = None,
    user_email: str | None = None,
    organization_id: int | None = None,
    patient_id: int | None = None,
    ip_address: str | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = True,
) -> AuditEvent:
    """Append a hash-chained immutable audit event to `audit_events`."""
    latest = db.query(AuditEvent).order_by(AuditEvent.id.desc()).first()
    prev_hash = latest.event_hash if latest else "0" * 64
    now = datetime.now(timezone.utc)
    resolved_email = user.email if user else user_email
    resolved_org = organization_id if organization_id is not None else (user.organization_id if user else None)
    res_id_str = str(resource_id) if resource_id is not None else None
    clean_details = details or {}
    event_hash = _compute_event_hash(
        prev_hash=prev_hash,
        created_at_iso=now.isoformat(),
        user_email=resolved_email,
        action_type=action_type,
        resource_type=resource_type,
        resource_id=res_id_str,
        details_json=clean_details,
    )
    ev = AuditEvent(
        user_id=user.id if user else None,
        user_email=resolved_email,
        organization_id=resolved_org,
        patient_id=patient_id,
        action_type=action_type,
        resource_type=resource_type,
        resource_id=res_id_str,
        ip_address=ip_address,
        details_json=clean_details,
        prev_hash=prev_hash,
        event_hash=event_hash,
        created_at=now,
    )
    db.add(ev)
    if commit:
        db.commit()
        db.refresh(ev)
    else:
        db.flush()
    return ev


def verify_audit_chain(db: Session) -> dict[str, Any]:
    """Verify hash-chain continuity across all persisted `audit_events`."""
    events = db.query(AuditEvent).order_by(AuditEvent.id.asc()).all()
    expected_prev = "0" * 64
    for ev in events:
        if ev.prev_hash != expected_prev:
            return {"valid": False, "checked_events": len(events), "broken_at_id": ev.id}
        recomputed = _compute_event_hash(
            prev_hash=ev.prev_hash,
            created_at_iso=ev.created_at.replace(tzinfo=timezone.utc).isoformat()
            if ev.created_at.tzinfo is None
            else ev.created_at.isoformat(),
            user_email=ev.user_email,
            action_type=ev.action_type,
            resource_type=ev.resource_type,
            resource_id=ev.resource_id,
            details_json=ev.details_json or {},
        )
        if recomputed != ev.event_hash:
            return {"valid": False, "checked_events": len(events), "tampered_at_id": ev.id}
        expected_prev = ev.event_hash
    return {"valid": True, "checked_events": len(events)}
