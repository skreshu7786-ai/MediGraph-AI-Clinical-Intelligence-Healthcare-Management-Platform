"""Visits, Revisions, Vitals, Labs & Patient Digital Health Twin API router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.alerts.service import evaluate_and_trigger_visit_alerts
from app.audit.service import log_audit_event
from app.auth.dependencies import get_current_user, require_roles, verify_patient_access
from app.auth.models import User
from app.core.database import get_db
from app.visits.models import Visit, VisitRevision
from app.visits.schemas import VisitCreate, VisitResponse, VisitRevisionResponse, VisitUpdate
from app.visits.twin import build_digital_twin_snapshot, compute_twin_diff

router = APIRouter(prefix="/patients/{patient_id}/visits", tags=["Visits & Digital Twin"])


def _recompute_bmi_if_needed(data: dict[str, Any]) -> None:
    if data.get("bmi") is None and data.get("height_cm") and data.get("weight_kg"):
        h_m = float(data["height_cm"]) / 100.0
        if h_m > 0:
            data["bmi"] = round(float(data["weight_kg"]) / (h_m * h_m), 2)


@router.get(
    "",
    response_model=list[VisitResponse],
    summary="List chronological visits for an authorized patient",
)
def list_visits(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[VisitResponse]:
    """Return all chronological visits and Digital Health Twin snapshots for a patient."""
    verify_patient_access(db, current_user, patient_id)
    visits = (
        db.query(Visit)
        .filter(Visit.patient_id == patient_id)
        .order_by(Visit.visit_date.asc(), Visit.id.asc())
        .all()
    )
    return [VisitResponse.model_validate(v) for v in visits]


@router.post(
    "",
    response_model=VisitResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a new patient visit and build Digital Health Twin JSON snapshot",
)
def create_visit(
    patient_id: int,
    payload: VisitCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> VisitResponse:
    """Persist a new visit, evaluate reliability & early warnings, and trigger deduplicated alerts."""
    patient = verify_patient_access(db, current_user, patient_id)
    data = payload.model_dump()
    _recompute_bmi_if_needed(data)

    visit = Visit(patient_id=patient_id, doctor_id=current_user.id, **data)
    db.add(visit)
    db.flush()

    chronological = (
        db.query(Visit)
        .filter(Visit.patient_id == patient_id)
        .order_by(Visit.visit_date.asc(), Visit.id.asc())
        .all()
    )
    twin = build_digital_twin_snapshot(patient, chronological)
    visit.reliability_score = float(twin["reliability"]["score"])
    visit.digital_twin_json = twin

    evaluate_and_trigger_visit_alerts(
        db,
        patient=patient,
        visit_id=visit.id,
        reliability_dict=twin["reliability"],
        patterns_dict=twin["early_risk_patterns"],
        actor=current_user,
    )
    log_audit_event(
        db,
        user=current_user,
        action_type="visit_created",
        resource_type="visit",
        resource_id=visit.id,
        patient_id=patient_id,
        ip_address=request.client.host if request.client else None,
        details={"visit_date": str(visit.visit_date), "reliability_score": visit.reliability_score},
        commit=False,
    )

    db.commit()
    db.refresh(visit)
    return VisitResponse.model_validate(visit)


@router.patch(
    "/{visit_id}",
    response_model=VisitResponse,
    summary="Edit an authorized visit while preserving an immutable VisitRevision",
)
def update_visit(
    patient_id: int,
    visit_id: int,
    payload: VisitUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> VisitResponse:
    """Update a visit with traceable immutable revision history."""
    patient = verify_patient_access(db, current_user, patient_id)
    visit = (
        db.query(Visit).filter(Visit.id == visit_id, Visit.patient_id == patient_id).first()
    )
    if visit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found.")

    updates = payload.model_dump(exclude_unset=True)
    reason = updates.pop("change_reason")
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one visit field must be modified.",
        )

    previous_vals: dict[str, Any] = {}
    new_vals: dict[str, Any] = {}
    for field_name, new_val in updates.items():
        old_val = getattr(visit, field_name)
        if old_val != new_val:
            previous_vals[field_name] = str(old_val) if field_name == "visit_date" else old_val
            new_vals[field_name] = str(new_val) if field_name == "visit_date" else new_val
            setattr(visit, field_name, new_val)

    if visit.bmi is None and visit.height_cm and visit.weight_kg:
        h_m = float(visit.height_cm) / 100.0
        if h_m > 0:
            visit.bmi = round(float(visit.weight_kg) / (h_m * h_m), 2)

    if previous_vals:
        db.add(
            VisitRevision(
                visit_id=visit.id,
                editor_id=current_user.id,
                editor_email=current_user.email,
                change_reason=reason,
                previous_values_json=previous_vals,
                new_values_json=new_vals,
            )
        )

    chronological = (
        db.query(Visit)
        .filter(Visit.patient_id == patient_id)
        .order_by(Visit.visit_date.asc(), Visit.id.asc())
        .all()
    )
    idx = chronological.index(visit)
    twin = build_digital_twin_snapshot(patient, chronological[: idx + 1])
    visit.reliability_score = float(twin["reliability"]["score"])
    visit.digital_twin_json = twin

    log_audit_event(
        db,
        user=current_user,
        action_type="visit_revised",
        resource_type="visit",
        resource_id=visit.id,
        patient_id=patient_id,
        ip_address=request.client.host if request.client else None,
        details={"reason": reason, "changed_fields": sorted(new_vals.keys())},
        commit=False,
    )
    db.commit()
    db.refresh(visit)
    return VisitResponse.model_validate(visit)


@router.get(
    "/{visit_id}/revisions",
    response_model=list[VisitRevisionResponse],
    summary="View immutable revision history for a visit",
)
def list_visit_revisions(
    patient_id: int,
    visit_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[VisitRevisionResponse]:
    verify_patient_access(db, current_user, patient_id)
    visit = (
        db.query(Visit).filter(Visit.id == visit_id, Visit.patient_id == patient_id).first()
    )
    if visit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found.")
    return [VisitRevisionResponse.model_validate(r) for r in visit.revisions]


@router.get(
    "/twin/diff",
    summary="Compute Digital Health Twin JSON diff between two visits",
)
def get_twin_diff(
    patient_id: int,
    from_visit_id: int = Query(..., description="Earlier visit ID"),
    to_visit_id: int = Query(..., description="Later visit ID"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Compare two Digital Health Twin snapshots for the same patient."""
    verify_patient_access(db, current_user, patient_id)
    v_from = (
        db.query(Visit)
        .filter(Visit.id == from_visit_id, Visit.patient_id == patient_id)
        .first()
    )
    v_to = (
        db.query(Visit)
        .filter(Visit.id == to_visit_id, Visit.patient_id == patient_id)
        .first()
    )
    if v_from is None or v_to is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or both specified visits were not found for this patient.",
        )
    return compute_twin_diff(v_from.digital_twin_json, v_to.digital_twin_json)
