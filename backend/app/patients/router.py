"""Patient management CRUD router with org/doctor isolation, conditions, allergies, and portal."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.audit.service import log_audit_event
from app.auth.dependencies import (
    get_current_user,
    require_roles,
    scope_patient_query,
    verify_patient_access,
)
from app.auth.models import User
from app.core.database import get_db
from app.patients.models import (
    Allergy,
    ConsentRecord,
    MedicalCondition,
    MedicationRecord,
    Patient,
    PatientAssignment,
)
from app.patients.schemas import (
    AllergyCreate,
    AllergyResponse,
    ConditionCreate,
    ConditionResponse,
    ConsentCreate,
    ConsentResponse,
    MedicationCreate,
    MedicationResponse,
    MedicationUpdate,
    PatientCreate,
    PatientDeactivateRequest,
    PatientResponse,
    PatientUpdate,
)

router = APIRouter(prefix="/patients", tags=["Patients"])


def _to_patient_response(patient: Patient) -> PatientResponse:
    latest_tier: str | None = None
    if patient.visits:
        last_visit = patient.visits[-1]
        if last_visit.digital_twin_json and isinstance(last_visit.digital_twin_json, dict):
            latest_tier = last_visit.digital_twin_json.get("risk_summary", {}).get("overall_tier")
    return PatientResponse(
        id=patient.id,
        external_code=patient.external_code,
        mrn=patient.mrn or patient.external_code,
        full_name=patient.full_name,
        date_of_birth=patient.date_of_birth,
        age=patient.age,
        sex=patient.sex,
        phone=patient.phone,
        email=patient.email,
        address=patient.address,
        emergency_contact_name=patient.emergency_contact_name,
        emergency_contact_phone=patient.emergency_contact_phone,
        smoking_status=patient.smoking_status,
        family_history_cvd=patient.family_history_cvd,
        family_history_diabetes=patient.family_history_diabetes,
        pregnancies=patient.pregnancies,
        notes=patient.notes,
        organization_id=patient.organization_id,
        clinic_id=patient.clinic_id,
        assigned_doctor_id=patient.assigned_doctor_id,
        consent_status=patient.consent_status,
        is_active=patient.is_active,
        deactivated_at=patient.deactivated_at,
        created_at=patient.created_at,
        updated_at=patient.updated_at,
        visit_count=len(patient.visits),
        latest_risk_tier=latest_tier,
    )


@router.get(
    "",
    response_model=list[PatientResponse],
    summary="List authorized patients with search, filter, sort, and pagination",
)
def list_patients(
    search: str | None = Query(default=None, description="Filter by name, MRN, or external_code"),
    risk_tier: str | None = Query(default=None, description="Filter by Low, Medium, High, Unassessed"),
    sex: int | None = Query(default=None, ge=0, le=1),
    include_inactive: bool = Query(default=False),
    sort_by: str = Query(default="id", pattern="^(id|full_name|age|created_at|updated_at)$"),
    sort_dir: str = Query(default="asc", pattern="^(asc|desc)$"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> list[PatientResponse]:
    """Return authorized patient records scoped by organization and assignment."""
    query = scope_patient_query(db.query(Patient), db, current_user)
    if not include_inactive:
        query = query.filter(Patient.is_active.is_(True))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (Patient.full_name.ilike(term))
            | (Patient.external_code.ilike(term))
            | (Patient.mrn.ilike(term))
        )
    if sex is not None:
        query = query.filter(Patient.sex == sex)

    sort_col = getattr(Patient, sort_by, Patient.id)
    query = query.order_by(sort_col.desc() if sort_dir == "desc" else sort_col.asc())
    patients = query.all()
    results = [_to_patient_response(p) for p in patients]
    if risk_tier:
        target = risk_tier.strip()
        results = [
            r
            for r in results
            if (r.latest_risk_tier or "Unassessed").lower() == target.lower()
        ]
    return results[skip : skip + limit]


@router.post(
    "",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new patient record",
)
def create_patient(
    payload: PatientCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> PatientResponse:
    """Register a new patient bound to the clinician's organization and care team."""
    existing = (
        db.query(Patient).filter(Patient.external_code == payload.external_code).first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Patient code '{payload.external_code}' already exists.",
        )

    data = payload.model_dump()
    if not data.get("mrn"):
        data["mrn"] = data["external_code"]

    # Enforce organization scoping for non-super_admin
    if current_user.role != "super_admin":
        data["organization_id"] = current_user.organization_id
        if current_user.clinic_id is not None and data.get("clinic_id") is None:
            data["clinic_id"] = current_user.clinic_id

    if current_user.role == "doctor" and data.get("assigned_doctor_id") is None:
        data["assigned_doctor_id"] = current_user.id

    if data.get("assigned_doctor_id") is not None:
        if current_user.role == "doctor" and data["assigned_doctor_id"] != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators can assign patients to another doctor.",
            )
        target_doc = (
            db.query(User)
            .filter(User.id == data["assigned_doctor_id"], User.role == "doctor", User.is_active.is_(True))
            .first()
        )
        if target_doc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assigned doctor not found or inactive.")
        if (
            current_user.role != "super_admin"
            and target_doc.organization_id != data.get("organization_id")
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot assign a doctor from another organization.",
            )

    patient = Patient(**data)
    db.add(patient)
    db.flush()

    if patient.assigned_doctor_id:
        db.add(
            PatientAssignment(
                patient_id=patient.id,
                doctor_id=patient.assigned_doctor_id,
                assigned_by_id=current_user.id,
                is_primary=True,
                is_active=True,
            )
        )

    db.add(
        ConsentRecord(
            patient_id=patient.id,
            consent_type="clinical_care",
            status=patient.consent_status,
            communication_preference="portal_only",
            recorded_by_id=current_user.id,
            notes="Initial intake consent status",
        )
    )
    log_audit_event(
        db,
        user=current_user,
        action_type="patient_created",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        ip_address=request.client.host if request.client else None,
        details={"external_code": patient.external_code},
        commit=False,
    )
    db.commit()
    db.refresh(patient)
    return _to_patient_response(patient)


@router.get(
    "/{patient_id}",
    response_model=PatientResponse,
    summary="Get an authorized patient by ID",
)
def get_patient(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PatientResponse:
    """Retrieve a single authorized patient record."""
    patient = verify_patient_access(db, current_user, patient_id)
    return _to_patient_response(patient)


@router.patch(
    "/{patient_id}",
    response_model=PatientResponse,
    summary="Update patient demographic or baseline profile",
)
def update_patient(
    patient_id: int,
    payload: PatientUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> PatientResponse:
    """Partially update an authorized patient."""
    patient = verify_patient_access(db, current_user, patient_id)
    changes = payload.model_dump(exclude_unset=True)
    if "assigned_doctor_id" in changes and changes["assigned_doctor_id"] != patient.assigned_doctor_id:
        if current_user.role not in {"super_admin", "admin"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Missing required permission 'patients:assign' to reassign patient.",
            )
        new_doc_id = changes["assigned_doctor_id"]
        if new_doc_id is not None:
            doc = (
                db.query(User)
                .filter(User.id == new_doc_id, User.role == "doctor", User.is_active.is_(True))
                .first()
            )
            if doc is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target doctor not found or inactive.")
            if current_user.role != "super_admin" and doc.organization_id != patient.organization_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cross-organization doctor assignment is forbidden.",
                )
            existing_asgn = (
                db.query(PatientAssignment)
                .filter(PatientAssignment.patient_id == patient.id, PatientAssignment.doctor_id == new_doc_id)
                .first()
            )
            if existing_asgn is None:
                db.add(
                    PatientAssignment(
                        patient_id=patient.id,
                        doctor_id=new_doc_id,
                        assigned_by_id=current_user.id,
                        is_primary=True,
                        is_active=True,
                    )
                )
            else:
                existing_asgn.is_active = True
                existing_asgn.is_primary = True
    for field_name, val in changes.items():
        setattr(patient, field_name, val)

    log_audit_event(
        db,
        user=current_user,
        action_type="patient_updated",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        ip_address=request.client.host if request.client else None,
        details={"updated_fields": sorted(changes.keys())},
        commit=False,
    )
    db.commit()
    db.refresh(patient)
    return _to_patient_response(patient)


@router.post(
    "/{patient_id}/deactivate",
    response_model=PatientResponse,
    summary="Soft-deactivate a patient record per clinical retention policy",
)
def deactivate_patient(
    patient_id: int,
    payload: PatientDeactivateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> PatientResponse:
    patient = verify_patient_access(db, current_user, patient_id, allow_inactive=True)
    patient.is_active = False
    patient.deactivated_at = datetime.now(timezone.utc)
    patient.deactivation_reason = payload.reason
    log_audit_event(
        db,
        user=current_user,
        action_type="patient_deactivated",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        ip_address=request.client.host if request.client else None,
        details={"reason": payload.reason},
        commit=False,
    )
    db.commit()
    db.refresh(patient)
    return _to_patient_response(patient)


@router.post(
    "/{patient_id}/reactivate",
    response_model=PatientResponse,
    summary="Reactivate a soft-deactivated patient record (Admin / Super Admin)",
)
def reactivate_patient(
    patient_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin")),
) -> PatientResponse:
    patient = verify_patient_access(db, current_user, patient_id, allow_inactive=True)
    patient.is_active = True
    patient.deactivated_at = None
    patient.deactivation_reason = None
    log_audit_event(
        db,
        user=current_user,
        action_type="patient_reactivated",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    db.commit()
    db.refresh(patient)
    return _to_patient_response(patient)


@router.delete(
    "/{patient_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Soft-deactivate a patient record (retention-safe delete)",
)
def delete_patient(
    patient_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> Response:
    """Retention-safe soft deactivation instead of irreversible clinical data loss."""
    patient = verify_patient_access(db, current_user, patient_id)
    patient.is_active = False
    patient.deactivated_at = datetime.now(timezone.utc)
    patient.deactivation_reason = "Deactivated via clinical workspace"
    log_audit_event(
        db,
        user=current_user,
        action_type="patient_deactivated",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{patient_id}/conditions", response_model=list[ConditionResponse])
def list_conditions(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ConditionResponse]:
    patient = verify_patient_access(db, current_user, patient_id)
    return [ConditionResponse.model_validate(c) for c in patient.conditions]


@router.post(
    "/{patient_id}/conditions",
    response_model=ConditionResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_condition(
    patient_id: int,
    payload: ConditionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> ConditionResponse:
    verify_patient_access(db, current_user, patient_id)
    cond = MedicalCondition(
        patient_id=patient_id,
        recorded_by_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(cond)
    db.commit()
    db.refresh(cond)
    return ConditionResponse.model_validate(cond)


@router.get("/{patient_id}/allergies", response_model=list[AllergyResponse])
def list_allergies(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AllergyResponse]:
    patient = verify_patient_access(db, current_user, patient_id)
    return [AllergyResponse.model_validate(a) for a in patient.allergies]


@router.post(
    "/{patient_id}/allergies",
    response_model=AllergyResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_allergy(
    patient_id: int,
    payload: AllergyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> AllergyResponse:
    verify_patient_access(db, current_user, patient_id)
    allergy = Allergy(
        patient_id=patient_id,
        recorded_by_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(allergy)
    db.commit()
    db.refresh(allergy)
    return AllergyResponse.model_validate(allergy)


@router.get("/{patient_id}/consent", response_model=list[ConsentResponse])
def list_consents(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ConsentResponse]:
    patient = verify_patient_access(db, current_user, patient_id)
    return [ConsentResponse.model_validate(c) for c in patient.consents]


@router.post(
    "/{patient_id}/consent",
    response_model=ConsentResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_consent(
    patient_id: int,
    payload: ConsentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> ConsentResponse:
    patient = verify_patient_access(db, current_user, patient_id)
    rec = ConsentRecord(
        patient_id=patient_id,
        recorded_by_id=current_user.id,
        **payload.model_dump(),
    )
    if payload.consent_type == "clinical_care":
        patient.consent_status = payload.status
    db.add(rec)
    log_audit_event(
        db,
        user=current_user,
        action_type="consent_updated",
        resource_type="patient",
        resource_id=patient_id,
        patient_id=patient_id,
        ip_address=request.client.host if request.client else None,
        details=payload.model_dump(),
        commit=False,
    )
    db.commit()
    db.refresh(rec)
    return ConsentResponse.model_validate(rec)


_DRUG_CLASS_ALIASES: list[tuple[set[str], set[str]]] = [
    ({"penicillin", "beta-lactam"}, {"penicillin", "amoxicillin", "ampicillin", "piperacillin"}),
    ({"sulfa", "sulfonamide"}, {"sulfamethoxazole", "bactrim", "cotrimoxazole", "furosemide"}),
    ({"nsaid", "aspirin"}, {"ibuprofen", "naproxen", "diclofenac", "aspirin", "ketorolac"}),
    ({"statin"}, {"atorvastatin", "rosuvastatin", "simvastatin", "pravastatin"}),
]


def _check_allergy_conflict(allergies: list[Allergy], med_name: str, generic: str | None) -> str | None:
    targets = {med_name.strip().lower()}
    if generic and generic.strip():
        targets.add(generic.strip().lower())
    matches: list[str] = []
    for al in allergies:
        alg = al.allergen.strip().lower()
        hit = any(alg in t or t in alg for t in targets)
        if not hit:
            for class_terms, drug_terms in _DRUG_CLASS_ALIASES:
                if any(ct in alg for ct in class_terms) and any(
                    any(dt in t for dt in drug_terms) for t in targets
                ):
                    hit = True
                    break
        if hit:
            matches.append(f"{al.allergen} (severity={al.severity}, reaction={al.reaction or 'unspecified'})")
    if not matches:
        return None
    return "Allergy cross-check alert: matches documented allergy " + "; ".join(matches)


@router.get("/{patient_id}/medications", response_model=list[MedicationResponse])
def list_medications(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[MedicationResponse]:
    patient = verify_patient_access(db, current_user, patient_id)
    return [MedicationResponse.model_validate(m) for m in patient.medications]


@router.post(
    "/{patient_id}/medications",
    response_model=MedicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_medication(
    patient_id: int,
    payload: MedicationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> MedicationResponse:
    patient = verify_patient_access(db, current_user, patient_id)
    warning = _check_allergy_conflict(patient.allergies, payload.medication_name, payload.generic_name)
    if warning and not payload.acknowledge_allergy_risk:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{warning}. Set acknowledge_allergy_risk=true after clinical verification to record.",
        )
    data = payload.model_dump(exclude={"acknowledge_allergy_risk"})
    med = MedicationRecord(
        patient_id=patient.id,
        prescribed_by_id=current_user.id,
        prescribed_by_email=current_user.email,
        allergy_warning=warning,
        **data,
    )
    db.add(med)
    db.flush()
    log_audit_event(
        db,
        user=current_user,
        action_type="medication_recorded",
        resource_type="medication",
        resource_id=med.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        ip_address=request.client.host if request.client else None,
        details={"medication": med.medication_name, "dosage": med.dosage, "allergy_warning": warning},
        commit=False,
    )
    db.commit()
    db.refresh(med)
    return MedicationResponse.model_validate(med)


@router.patch("/{patient_id}/medications/{medication_id}", response_model=MedicationResponse)
def update_medication(
    patient_id: int,
    medication_id: int,
    payload: MedicationUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> MedicationResponse:
    patient = verify_patient_access(db, current_user, patient_id)
    med = (
        db.query(MedicationRecord)
        .filter(MedicationRecord.id == medication_id, MedicationRecord.patient_id == patient.id)
        .first()
    )
    if med is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication record not found.")
    changes = payload.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(med, k, v)
    log_audit_event(
        db,
        user=current_user,
        action_type="medication_updated",
        resource_type="medication",
        resource_id=med.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        ip_address=request.client.host if request.client else None,
        details={k: str(v) for k, v in changes.items()},
        commit=False,
    )
    db.commit()
    db.refresh(med)
    return MedicationResponse.model_validate(med)
