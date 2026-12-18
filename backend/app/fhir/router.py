"""HL7 FHIR R4 resource export API router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.audit.models import AuditEvent, PredictionAudit
from app.auth.dependencies import get_current_user, require_roles, verify_patient_access
from app.auth.models import User
from app.core.database import get_db
from app.visits.models import Visit

router = APIRouter(prefix="/fhir", tags=["HL7 FHIR R4 Interoperability"])

LOINC_MAP: dict[str, tuple[str, str, str]] = {
    "systolic_bp": ("8480-6", "Systolic blood pressure", "mmHg"),
    "diastolic_bp": ("8462-4", "Diastolic blood pressure", "mmHg"),
    "heart_rate": ("8867-4", "Heart rate", "/min"),
    "bmi": ("39156-5", "Body mass index (BMI)", "kg/m2"),
    "fasting_glucose": ("1558-6", "Fasting glucose [Mass/volume] in Serum or Plasma", "mg/dL"),
    "hba1c": ("4548-4", "Hemoglobin A1c/Hemoglobin.total in Blood", "%"),
    "ldl_cholesterol": ("13457-7", "Cholesterol in LDL [Mass/volume] in Serum or Plasma", "mg/dL"),
    "hdl_cholesterol": ("2085-9", "Cholesterol in HDL [Mass/volume] in Serum or Plasma", "mg/dL"),
    "creatinine": ("2160-0", "Creatinine [Mass/volume] in Serum or Plasma", "mg/dL"),
}


@router.get("/Patient/{patient_id}")
def fhir_patient(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    p = verify_patient_access(db, current_user, patient_id)
    return {
        "resourceType": "Patient",
        "id": str(p.id),
        "identifier": [
            {"system": "urn:medigraph:mrn", "value": p.mrn or p.external_code},
        ],
        "active": p.is_active,
        "name": [{"use": "official", "text": p.full_name}],
        "gender": "male" if p.sex == 1 else "female",
        "birthDate": str(p.date_of_birth) if p.date_of_birth else None,
        "telecom": ([{"system": "phone", "value": p.phone}] if p.phone else [])
        + ([{"system": "email", "value": p.email}] if p.email else []),
    }


@router.get("/Encounter/{visit_id}")
def fhir_encounter(
    visit_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    v = db.query(Visit).filter(Visit.id == visit_id).first()
    if v is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visit not found.")
    verify_patient_access(db, current_user, v.patient_id)
    return {
        "resourceType": "Encounter",
        "id": str(v.id),
        "status": "finished",
        "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "AMB", "display": "ambulatory"},
        "subject": {"reference": f"Patient/{v.patient_id}"},
        "period": {"start": str(v.visit_date), "end": str(v.visit_date)},
        "participant": (
            [{"individual": {"reference": f"Practitioner/{v.doctor_id}"}}] if v.doctor_id else []
        ),
    }


@router.get("/Observation")
def fhir_observations(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    verify_patient_access(db, current_user, patient_id)
    visits = (
        db.query(Visit)
        .filter(Visit.patient_id == patient_id)
        .order_by(Visit.visit_date.desc())
        .limit(5)
        .all()
    )
    entries: list[dict[str, Any]] = []
    for v in visits:
        for field, (code, display, unit) in LOINC_MAP.items():
            val = getattr(v, field, None)
            if val is None:
                continue
            entries.append(
                {
                    "resource": {
                        "resourceType": "Observation",
                        "id": f"v{v.id}-{field}",
                        "status": "final",
                        "code": {
                            "coding": [{"system": "http://loinc.org", "code": code, "display": display}],
                            "text": display,
                        },
                        "subject": {"reference": f"Patient/{patient_id}"},
                        "encounter": {"reference": f"Encounter/{v.id}"},
                        "effectiveDateTime": str(v.visit_date),
                        "valueQuantity": {"value": val, "unit": unit, "system": "http://unitsofmeasure.org"},
                    }
                }
            )
    return {"resourceType": "Bundle", "type": "searchset", "total": len(entries), "entry": entries}


@router.get("/Condition")
def fhir_conditions(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    p = verify_patient_access(db, current_user, patient_id)
    entries = [
        {
            "resource": {
                "resourceType": "Condition",
                "id": str(c.id),
                "clinicalStatus": {
                    "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": c.status}]
                },
                "code": {
                    "coding": (
                        [{"system": "http://hl7.org/fhir/sid/icd-10", "code": c.icd10_code}]
                        if c.icd10_code
                        else []
                    ),
                    "text": c.condition_name,
                },
                "subject": {"reference": f"Patient/{p.id}"},
                "recordedDate": str(c.diagnosed_date) if c.diagnosed_date else None,
            }
        }
        for c in p.conditions
    ]
    return {"resourceType": "Bundle", "type": "searchset", "total": len(entries), "entry": entries}


@router.get("/DiagnosticReport/{audit_id}")
def fhir_diagnostic_report(
    audit_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    audit = db.query(PredictionAudit).filter(PredictionAudit.id == audit_id).first()
    if audit is None or audit.patient_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    verify_patient_access(db, current_user, audit.patient_id)
    return {
        "resourceType": "DiagnosticReport",
        "id": str(audit.id),
        "status": "preliminary" if audit.review_status == "pending" else "final",
        "code": {"text": "MediGraph AI Cardiometabolic Risk Assessment (Decision Support Only)"},
        "subject": {"reference": f"Patient/{audit.patient_id}"},
        "effectiveDateTime": audit.created_at.isoformat(),
        "conclusion": (
            f"Overall Risk Tier: {audit.overall_risk_tier}; "
            f"CVD={audit.cvd_probability}; Diabetes={audit.diabetes_probability}; "
            f"Data Reliability={audit.reliability_score}/100. Not a diagnosis."
        ),
    }


@router.get("/Practitioner/{user_id}")
def fhir_practitioner(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> dict[str, Any]:
    user = db.query(User).filter(User.id == user_id).first()
    if user is None or user.role not in {"doctor", "admin", "super_admin"}:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Practitioner not found.")
    if current_user.role != "super_admin" and user.organization_id != current_user.organization_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")
    return {
        "resourceType": "Practitioner",
        "id": str(user.id),
        "active": user.is_active,
        "name": [{"text": user.full_name}],
        "telecom": [{"system": "email", "value": user.email}],
    }


@router.get("/AuditEvent")
def fhir_audit_events(
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin")),
) -> dict[str, Any]:
    query = db.query(AuditEvent)
    if current_user.role != "super_admin":
        if current_user.organization_id is not None:
            query = query.filter(AuditEvent.organization_id == current_user.organization_id)
        else:
            query = query.filter(AuditEvent.user_id == current_user.id)
    rows = query.order_by(AuditEvent.id.desc()).limit(min(limit, 200)).all()
    entries = [
        {
            "resource": {
                "resourceType": "AuditEvent",
                "id": str(ev.id),
                "type": {"code": ev.action_type},
                "recorded": ev.created_at.isoformat(),
                "agent": [{"who": {"display": ev.user_email or "system"}, "requestor": True}],
                "entity": [{"what": {"display": f"{ev.resource_type}/{ev.resource_id or ''}"}}],
            }
        }
        for ev in rows
    ]
    return {"resourceType": "Bundle", "type": "searchset", "total": len(entries), "entry": entries}


@router.get("/MedicationRequest")
def fhir_medication_requests(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    p = verify_patient_access(db, current_user, patient_id)
    status_map = {
        "active": "active",
        "completed": "completed",
        "discontinued": "stopped",
        "on_hold": "on-hold",
    }
    entries = [
        {
            "resource": {
                "resourceType": "MedicationRequest",
                "id": str(m.id),
                "status": status_map.get(m.status, "unknown"),
                "intent": "order",
                "medicationCodeableConcept": {
                    "coding": (
                        [{"system": "http://www.nlm.nih.gov/research/umls/rxnorm", "code": m.rxnorm_code, "display": m.medication_name}]
                        if m.rxnorm_code
                        else []
                    ),
                    "text": m.medication_name,
                },
                "subject": {"reference": f"Patient/{p.id}"},
                "authoredOn": str(m.start_date),
                "requester": (
                    {"reference": f"Practitioner/{m.prescribed_by_id}", "display": m.prescribed_by_email}
                    if m.prescribed_by_id
                    else {"display": m.prescribed_by_email}
                ),
                "dosageInstruction": [
                    {
                        "text": f"{m.dosage} {m.frequency} ({m.route})",
                        "route": {"text": m.route},
                    }
                ],
            }
        }
        for m in p.medications
    ]
    return {"resourceType": "Bundle", "type": "searchset", "total": len(entries), "entry": entries}
