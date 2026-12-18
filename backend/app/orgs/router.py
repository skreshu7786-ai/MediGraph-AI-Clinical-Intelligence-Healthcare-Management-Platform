"""Organizations, Clinics, Patient Self-Service Portal, and De-identified Research APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.audit.models import PredictionAudit
from app.audit.service import log_audit_event
from app.auth.dependencies import get_current_user, require_roles
from app.auth.models import User
from app.communications.models import Appointment, SecureMessage
from app.core.database import get_db
from app.orgs.models import Clinic, Organization
from app.patients.models import ConsentRecord, MedicationRecord, Patient
from app.patients.schemas import ConsentCreate, ConsentResponse
from app.reports.models import PatientDocument
from app.visits.models import Visit

orgs_router = APIRouter(prefix="/organizations", tags=["Organizations & Clinics"])
portal_router = APIRouter(prefix="/portal", tags=["Patient Portal"])
research_router = APIRouter(prefix="/research", tags=["Clinical Research"])


class OrgCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    code: str = Field(..., min_length=2, max_length=64)
    org_type: Literal["hospital", "clinic", "research_institute"] = "hospital"
    country: str = Field(default="IN", max_length=64)


class OrgResponse(BaseModel):
    id: int
    name: str
    code: str
    org_type: str
    country: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClinicCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    code: str = Field(..., min_length=2, max_length=64)
    address: str | None = None
    phone: str | None = None


class ClinicResponse(BaseModel):
    id: int
    organization_id: int
    name: str
    code: str
    address: str | None
    phone: str | None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


@orgs_router.get("", response_model=list[OrgResponse])
def list_organizations(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> list[OrgResponse]:
    query = db.query(Organization)
    if current_user.role != "super_admin":
        if current_user.organization_id is not None:
            query = query.filter(Organization.id == current_user.organization_id)
        else:
            query = query.filter(Organization.id == -1)
    return [OrgResponse.model_validate(o) for o in query.order_by(Organization.id.asc()).all()]


@orgs_router.post("", response_model=OrgResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrgCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("super_admin")),
) -> OrgResponse:
    if db.query(Organization).filter(Organization.code == payload.code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Organization code already exists.")
    org = Organization(**payload.model_dump())
    db.add(org)
    db.commit()
    db.refresh(org)
    return OrgResponse.model_validate(org)


@orgs_router.get("/{org_id}/clinics", response_model=list[ClinicResponse])
def list_clinics(
    org_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> list[ClinicResponse]:
    if current_user.role != "super_admin" and current_user.organization_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")
    rows = db.query(Clinic).filter(Clinic.organization_id == org_id).order_by(Clinic.id.asc()).all()
    return [ClinicResponse.model_validate(c) for c in rows]


@orgs_router.post("/{org_id}/clinics", response_model=ClinicResponse, status_code=status.HTTP_201_CREATED)
def create_clinic(
    org_id: int,
    payload: ClinicCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin")),
) -> ClinicResponse:
    if current_user.role != "super_admin" and current_user.organization_id != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
    if db.query(Clinic).filter(Clinic.code == payload.code).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Clinic code already exists.")
    clinic = Clinic(organization_id=org_id, **payload.model_dump())
    db.add(clinic)
    db.commit()
    db.refresh(clinic)
    return ClinicResponse.model_validate(clinic)


@portal_router.get("/me")
def get_patient_portal_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("patient")),
) -> dict[str, Any]:
    """Return authenticated patient's own summary, visits, released reports, and consent."""
    patient = (
        db.query(Patient)
        .filter(Patient.patient_user_id == current_user.id, Patient.is_active.is_(True))
        .first()
    )
    if patient is None:
        return {
            "linked": False,
            "message": "No patient clinical profile is currently linked to this portal account.",
        }

    visits = (
        db.query(Visit)
        .filter(Visit.patient_id == patient.id)
        .order_by(Visit.visit_date.desc())
        .all()
    )
    docs = (
        db.query(PatientDocument)
        .filter(
            PatientDocument.patient_id == patient.id,
            PatientDocument.is_released_to_patient.is_(True),
        )
        .order_by(PatientDocument.created_at.desc())
        .all()
    )
    audits = (
        db.query(PredictionAudit)
        .filter(
            PredictionAudit.patient_id == patient.id,
            PredictionAudit.review_status != "pending",
            PredictionAudit.is_what_if_simulation.is_(False),
        )
        .order_by(PredictionAudit.created_at.desc())
        .limit(5)
        .all()
    )
    consents = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.patient_id == patient.id)
        .order_by(ConsentRecord.created_at.desc())
        .all()
    )
    appointments = (
        db.query(Appointment)
        .filter(Appointment.patient_id == patient.id)
        .order_by(Appointment.scheduled_at.asc())
        .limit(10)
        .all()
    )
    unread_messages = (
        db.query(SecureMessage)
        .filter(
            SecureMessage.patient_id == patient.id,
            SecureMessage.sender_id != current_user.id,
            SecureMessage.is_read.is_(False),
        )
        .count()
    )

    return {
        "linked": True,
        "patient": {
            "id": patient.id,
            "mrn": patient.mrn or patient.external_code,
            "full_name": patient.full_name,
            "age": patient.age,
            "sex": "Male" if patient.sex == 1 else "Female",
            "consent_status": patient.consent_status,
        },
        "visits": [
            {
                "id": v.id,
                "visit_date": str(v.visit_date),
                "systolic_bp": v.systolic_bp,
                "diastolic_bp": v.diastolic_bp,
                "heart_rate": v.heart_rate,
                "fasting_glucose": v.fasting_glucose,
                "hba1c": v.hba1c,
                "bmi": v.bmi,
                "clinician_diagnosis": v.clinician_diagnosis,
                "clinical_notes": v.clinical_notes,
            }
            for v in visits
        ],
        "released_documents": [
            {
                "id": d.id,
                "title": d.title,
                "category": d.category,
                "original_filename": d.original_filename,
                "created_at": d.created_at.isoformat(),
            }
            for d in docs
        ],
        "approved_summaries": [
            {
                "audit_id": a.id,
                "created_at": a.created_at.isoformat(),
                "overall_risk_tier": a.overall_risk_tier,
                "review_status": a.review_status,
                "disclaimer": "Decision support summary reviewed by your clinician. Not an automated diagnosis.",
            }
            for a in audits
        ],
        "consents": [ConsentResponse.model_validate(c) for c in consents],
        "medications": [
            {
                "id": m.id,
                "medication_name": m.medication_name,
                "generic_name": m.generic_name,
                "dosage": m.dosage,
                "frequency": m.frequency,
                "route": m.route,
                "status": m.status,
                "start_date": str(m.start_date),
                "end_date": str(m.end_date) if m.end_date else None,
            }
            for m in patient.medications
        ],
        "appointments": [
            {
                "id": ap.id,
                "scheduled_at": ap.scheduled_at.isoformat(),
                "appointment_type": ap.appointment_type,
                "status": ap.status,
                "reason": ap.reason,
                "follow_up_date": str(ap.follow_up_date) if ap.follow_up_date else None,
            }
            for ap in appointments
        ],
        "unread_messages": unread_messages,
    }


@portal_router.post("/consent", response_model=ConsentResponse, status_code=status.HTTP_201_CREATED)
def update_own_consent(
    payload: ConsentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("patient")),
) -> ConsentResponse:
    patient = (
        db.query(Patient)
        .filter(Patient.patient_user_id == current_user.id, Patient.is_active.is_(True))
        .first()
    )
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked patient profile not found.")
    rec = ConsentRecord(
        patient_id=patient.id,
        recorded_by_id=current_user.id,
        **payload.model_dump(),
    )
    if payload.consent_type == "clinical_care":
        patient.consent_status = payload.status
    db.add(rec)
    log_audit_event(
        db,
        user=current_user,
        action_type="patient_portal_consent_updated",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        ip_address=request.client.host if request.client else None,
        details=payload.model_dump(),
        commit=False,
    )
    db.commit()
    db.refresh(rec)
    return ConsentResponse.model_validate(rec)


@research_router.get("/cohort")
def get_deidentified_research_cohort(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("super_admin", "admin", "researcher")),
) -> dict[str, Any]:
    """Return strictly de-identified clinical research cohort (zero PII fields)."""
    patients = (
        db.query(Patient)
        .filter(Patient.is_active.is_(True), Patient.consent_status == "granted")
        .order_by(Patient.id.asc())
        .all()
    )
    rows: list[dict[str, Any]] = []
    for idx, p in enumerate(patients, start=1):
        age_band = "<45" if p.age < 45 else "45-64" if p.age < 65 else "65+"
        last_v = p.visits[-1] if p.visits else None
        risk = (last_v.digital_twin_json or {}).get("risk_summary", {}) if last_v else {}
        rows.append(
            {
                "subject_alias": f"SUBJ-{idx:04d}",
                "age_band": age_band,
                "sex": "Male" if p.sex == 1 else "Female",
                "smoking_status": p.smoking_status,
                "family_history_cvd": bool(p.family_history_cvd),
                "family_history_diabetes": bool(p.family_history_diabetes),
                "visit_count": len(p.visits),
                "latest_systolic_bp": last_v.systolic_bp if last_v else None,
                "latest_fasting_glucose": last_v.fasting_glucose if last_v else None,
                "latest_hba1c": last_v.hba1c if last_v else None,
                "latest_bmi": last_v.bmi if last_v else None,
                "latest_reliability": last_v.reliability_score if last_v else None,
                "latest_risk_tier": risk.get("overall_tier"),
                "cvd_probability": risk.get("cvd_probability"),
                "diabetes_probability": risk.get("diabetes_probability"),
            }
        )
    return {
        "total_subjects": len(rows),
        "deidentification_policy": "Direct identifiers (name, MRN, DOB, contact, address) stripped; age bucketed into bands.",
        "subjects": rows,
    }
