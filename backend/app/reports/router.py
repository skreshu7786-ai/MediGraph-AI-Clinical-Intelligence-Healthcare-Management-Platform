"""Medical Document Upload/Download & Clinical PDF/CSV Reports API router."""

from __future__ import annotations

import csv
import hashlib
import io
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session

from app.audit.models import PredictionAudit
from app.audit.service import log_audit_event
from app.auth.dependencies import get_current_user, require_roles, scope_patient_query, verify_patient_access
from app.auth.models import User
from app.core.config import get_settings
from app.core.database import get_db
from app.outcomes.models import ClinicalOutcome
from app.patients.models import Patient
from app.reports.models import LabExtraction, PatientDocument
from app.reports.ocr_service import (
    evaluate_reference_flags,
    extract_text_from_file,
    parse_lab_biomarkers,
)
from app.visits.models import Visit, VisitRevision
from app.visits.twin import build_digital_twin_snapshot

router = APIRouter(prefix="/reports", tags=["Medical Documents & Reports"])

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".txt", ".csv", ".json"}
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "text/plain",
    "text/csv",
    "application/json",
}
BLOCKED_MAGIC_PREFIXES = (b"MZ", b"\x7fELF", b"#!/", b"<script", b"PK\x03\x04")


class DocumentResponse(BaseModel):
    id: int
    patient_id: int
    visit_id: int | None
    uploaded_by_email: str
    category: str
    title: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    sha256_hash: str
    scan_status: str
    is_released_to_patient: bool
    notes: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


def _scan_file_content(filename: str, content_type: str, data: bytes) -> None:
    settings = get_settings()
    if len(data) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(data) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size ({settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB).",
        )
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported content type '{content_type}'.",
        )
    head = data[:64].lstrip().lower()
    for sig in BLOCKED_MAGIC_PREFIXES:
        if data.startswith(sig) or head.startswith(sig.lower()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File rejected by security scanner (potentially unsafe executable or script signature).",
            )
    if ext == ".pdf" and not data.startswith(b"%PDF"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="PDF file signature validation failed.",
        )


@router.get("/patients/{patient_id}/documents", response_model=list[DocumentResponse])
def list_patient_documents(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DocumentResponse]:
    verify_patient_access(db, current_user, patient_id)
    query = db.query(PatientDocument).filter(PatientDocument.patient_id == patient_id)
    if current_user.role == "patient":
        query = query.filter(PatientDocument.is_released_to_patient.is_(True))
    rows = query.order_by(PatientDocument.created_at.desc()).all()
    return [DocumentResponse.model_validate(r) for r in rows]


@router.post(
    "/patients/{patient_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_patient_document(
    patient_id: int,
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(...),
    category: Literal[
        "lab_report", "medical_document", "prescription", "discharge_summary", "imaging"
    ] = Form("lab_report"),
    visit_id: int | None = Form(None),
    is_released_to_patient: bool = Form(False),
    notes: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> DocumentResponse:
    patient = verify_patient_access(db, current_user, patient_id)
    raw_bytes = await file.read()
    orig_name = Path(file.filename or "document.pdf").name
    content_type = file.content_type or "application/octet-stream"
    _scan_file_content(orig_name, content_type, raw_bytes)

    settings = get_settings()
    upload_dir = Path(settings.UPLOAD_DIR) / f"patient_{patient.id}"
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{Path(orig_name).suffix.lower()}"
    target_path = upload_dir / stored_name
    target_path.write_bytes(raw_bytes)

    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    doc = PatientDocument(
        patient_id=patient.id,
        visit_id=visit_id,
        uploaded_by_id=current_user.id,
        uploaded_by_email=current_user.email,
        category=category,
        title=title.strip()[:200],
        original_filename=orig_name[:255],
        stored_filename=stored_name,
        content_type=content_type,
        file_size_bytes=len(raw_bytes),
        sha256_hash=sha256,
        scan_status="clean",
        is_released_to_patient=is_released_to_patient,
        notes=notes,
    )
    db.add(doc)
    log_audit_event(
        db,
        user=current_user,
        action_type="document_uploaded",
        resource_type="patient_document",
        resource_id=orig_name,
        patient_id=patient.id,
        ip_address=request.client.host if request.client else None,
        details={"category": category, "sha256": sha256, "size": len(raw_bytes)},
        commit=False,
    )
    db.commit()
    db.refresh(doc)
    return DocumentResponse.model_validate(doc)


@router.get("/documents/{document_id}/download")
def download_document(
    document_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(PatientDocument).filter(PatientDocument.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    verify_patient_access(db, current_user, doc.patient_id)
    if current_user.role == "patient" and not doc.is_released_to_patient:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Document has not been released to patient portal.",
        )

    settings = get_settings()
    file_path = Path(settings.UPLOAD_DIR) / f"patient_{doc.patient_id}" / doc.stored_filename
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file missing.")

    log_audit_event(
        db,
        user=current_user,
        action_type="document_downloaded",
        resource_type="patient_document",
        resource_id=doc.id,
        patient_id=doc.patient_id,
        ip_address=request.client.host if request.client else None,
        commit=True,
    )
    return FileResponse(
        path=str(file_path),
        media_type=doc.content_type,
        filename=doc.original_filename,
    )


@router.get("/patients/{patient_id}/summary.pdf")
def download_patient_summary_pdf(
    patient_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate and stream a clinical summary PDF report for an authorized patient."""
    patient = verify_patient_access(db, current_user, patient_id)
    visits = (
        db.query(Visit)
        .filter(Visit.patient_id == patient.id)
        .order_by(Visit.visit_date.desc())
        .limit(10)
        .all()
    )
    audits = (
        db.query(PredictionAudit)
        .filter(PredictionAudit.patient_id == patient.id)
        .order_by(PredictionAudit.created_at.desc())
        .limit(5)
        .all()
    )

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    width, height = letter
    y = height - 48

    def write_line(text: str, bold: bool = False, size: int = 10, gap: int = 15) -> None:
        nonlocal y
        if y < 60:
            c.showPage()
            y = height - 48
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(48, y, text[:105])
        y -= gap

    write_line("MediGraph AI — Clinical Summary Report", bold=True, size=14, gap=18)
    write_line("Notice: Decision support only. Not a diagnosis. A clinician makes the final decision.", size=9, gap=18)
    write_line(f"Patient: {patient.full_name} ({patient.mrn or patient.external_code})", bold=True, size=11)
    write_line(f"Age: {patient.age} | Sex: {'Male' if patient.sex == 1 else 'Female'} | Consent: {patient.consent_status}")
    write_line(f"Total Visits: {len(patient.visits)} | Conditions: {len(patient.conditions)} | Allergies: {len(patient.allergies)}", gap=20)

    write_line("Recent Clinical Visits", bold=True, size=11, gap=16)
    if not visits:
        write_line("No visits recorded.", gap=16)
    for v in visits:
        write_line(
            f"- {v.visit_date}: SBP={v.systolic_bp}/{v.diastolic_bp} mmHg, Glu={v.fasting_glucose}, "
            f"HbA1c={v.hba1c}%, BMI={v.bmi}, Reliability={v.reliability_score}/100"
        )
    y -= 8

    write_line("Recent Risk Assessments & Explanations", bold=True, size=11, gap=16)
    if not audits:
        write_line("No AI risk assessments recorded.", gap=16)
    for a in audits:
        cvd_pct = f"{a.cvd_probability * 100:.1f}%" if a.cvd_probability is not None else "N/A"
        dm_pct = f"{a.diabetes_probability * 100:.1f}%" if a.diabetes_probability is not None else "N/A"
        write_line(
            f"- Audit #{a.id} ({a.created_at.strftime('%Y-%m-%d')}): Tier={a.overall_risk_tier or 'Gated'} | "
            f"CVD={cvd_pct} | Diabetes={dm_pct} | Model={a.model_version}"
        )

    c.save()
    buf.seek(0)
    log_audit_event(
        db,
        user=current_user,
        action_type="report_pdf_exported",
        resource_type="patient",
        resource_id=patient.id,
        patient_id=patient.id,
        ip_address=request.client.host if request.client else None,
        commit=True,
    )
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="patient_{patient.external_code}_summary.pdf"'},
    )


@router.get("/export/cohort.csv")
def export_cohort_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "researcher")),
):
    """Export authorized cohort summary as CSV (de-identified automatically for researchers)."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    if current_user.role == "researcher":
        writer.writerow(["research_id", "age", "sex", "smoking_status", "visit_count", "latest_risk_tier", "latest_reliability"])
        patients = db.query(Patient).filter(Patient.is_active.is_(True), Patient.consent_status == "granted").all()
        for idx, p in enumerate(patients, start=1):
            last_v = p.visits[-1] if p.visits else None
            tier = (last_v.digital_twin_json or {}).get("risk_summary", {}).get("overall_tier") if last_v else None
            writer.writerow([
                f"RES-{idx:04d}",
                p.age,
                "Male" if p.sex == 1 else "Female",
                p.smoking_status,
                len(p.visits),
                tier or "Unassessed",
                last_v.reliability_score if last_v else "",
            ])
    else:
        writer.writerow(["patient_id", "mrn", "full_name", "age", "sex", "visit_count", "latest_risk_tier"])
        patients = scope_patient_query(db.query(Patient), db, current_user).filter(Patient.is_active.is_(True)).all()
        for p in patients:
            last_v = p.visits[-1] if p.visits else None
            tier = (last_v.digital_twin_json or {}).get("risk_summary", {}).get("overall_tier") if last_v else None
            writer.writerow([
                p.id,
                p.mrn or p.external_code,
                p.full_name,
                p.age,
                "Male" if p.sex == 1 else "Female",
                len(p.visits),
                tier or "Unassessed",
            ])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="medigraph_cohort.csv"'},
    )


@router.get("/export/outcomes.csv")
def export_outcomes_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "researcher")),
):
    buf = io.StringIO()
    writer = csv.writer(buf)
    query = db.query(ClinicalOutcome)
    if current_user.role == "researcher":
        consented_ids = [
            p.id
            for p in db.query(Patient.id)
            .filter(Patient.is_active.is_(True), Patient.consent_status == "granted")
            .all()
        ]
        rows = (
            query.filter(ClinicalOutcome.patient_id.in_(consented_ids)).order_by(ClinicalOutcome.id.asc()).all()
            if consented_ids
            else []
        )
        writer.writerow(["outcome_id", "research_subject", "target_disease", "follow_up_date", "outcome_status", "observed_positive"])
        for r in rows:
            writer.writerow([r.id, f"SUBJ-{r.patient_id}", r.target_disease, str(r.follow_up_date), r.outcome_status, r.observed_positive])
    else:
        if current_user.role != "super_admin":
            allowed_pids = [p.id for p in scope_patient_query(db.query(Patient), db, current_user).all()]
            rows = (
                query.filter(ClinicalOutcome.patient_id.in_(allowed_pids)).order_by(ClinicalOutcome.id.asc()).all()
                if allowed_pids
                else []
            )
        else:
            rows = query.order_by(ClinicalOutcome.id.asc()).all()
        writer.writerow(["outcome_id", "audit_id", "target_disease", "follow_up_date", "outcome_status", "observed_positive"])
        for r in rows:
            writer.writerow([r.id, r.audit_id, r.target_disease, str(r.follow_up_date), r.outcome_status, r.observed_positive])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="medigraph_outcomes.csv"'},
    )


class LabExtractionResponse(BaseModel):
    id: int
    document_id: int
    patient_id: int
    visit_id: int | None
    extraction_engine: str
    ocr_available: bool
    raw_text_preview: str | None = None
    extracted_values: dict[str, float]
    reference_flags: dict[str, Any]
    status: str
    verified_by_email: str | None = None
    verified_at: datetime | None = None
    reviewer_notes: str | None = None
    created_at: datetime


class LabVerifyRequest(BaseModel):
    action: Literal["verify", "reject"]
    corrected_values: dict[str, float] = Field(default_factory=dict)
    apply_to_visit_id: int | None = None
    create_new_visit_date: date | None = None
    reviewer_notes: str | None = Field(default=None, max_length=1000)


def _extraction_out(row: LabExtraction) -> LabExtractionResponse:
    return LabExtractionResponse(
        id=row.id,
        document_id=row.document_id,
        patient_id=row.patient_id,
        visit_id=row.visit_id,
        extraction_engine=row.extraction_engine,
        ocr_available=row.ocr_available,
        raw_text_preview=(row.raw_text or "")[:1200] or None,
        extracted_values=row.extracted_values_json or {},
        reference_flags=row.reference_flags_json or {},
        status=row.status,
        verified_by_email=row.verified_by_email,
        verified_at=row.verified_at,
        reviewer_notes=row.reviewer_notes,
        created_at=row.created_at,
    )


@router.post("/documents/{document_id}/extract", response_model=LabExtractionResponse)
def extract_lab_values_from_document(
    document_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> LabExtractionResponse:
    """Parse or OCR an uploaded document into staged pending_review lab values (never auto-committed)."""
    doc = db.query(PatientDocument).filter(PatientDocument.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    patient = verify_patient_access(db, current_user, doc.patient_id)

    settings = get_settings()
    file_path = Path(settings.UPLOAD_DIR) / f"patient_{doc.patient_id}" / doc.stored_filename
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored document file missing.")

    ext = Path(doc.original_filename).suffix.lower()
    raw_text, engine, ocr_avail = extract_text_from_file(file_path, ext)
    extracted = parse_lab_biomarkers(raw_text)
    flags = evaluate_reference_flags(extracted)

    row = LabExtraction(
        document_id=doc.id,
        patient_id=patient.id,
        visit_id=doc.visit_id,
        extraction_engine=engine,
        ocr_available=ocr_avail,
        raw_text=raw_text[:20000] if raw_text else None,
        extracted_values_json=extracted,
        reference_flags_json=flags,
        status="pending_review",
    )
    db.add(row)
    db.flush()
    log_audit_event(
        db,
        user=current_user,
        action_type="lab_ocr_extracted",
        resource_type="lab_extraction",
        resource_id=row.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        ip_address=request.client.host if request.client else None,
        details={"engine": engine, "ocr_available": ocr_avail, "fields": sorted(extracted.keys())},
        commit=False,
    )
    db.commit()
    db.refresh(row)
    return _extraction_out(row)


@router.get("/patients/{patient_id}/lab-extractions", response_model=list[LabExtractionResponse])
def list_lab_extractions(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> list[LabExtractionResponse]:
    verify_patient_access(db, current_user, patient_id)
    rows = (
        db.query(LabExtraction)
        .filter(LabExtraction.patient_id == patient_id)
        .order_by(LabExtraction.created_at.desc(), LabExtraction.id.desc())
        .all()
    )
    return [_extraction_out(r) for r in rows]


@router.post("/lab-extractions/{extraction_id}/verify", response_model=LabExtractionResponse)
def verify_lab_extraction(
    extraction_id: int,
    payload: LabVerifyRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> LabExtractionResponse:
    """Clinician review & verification of OCR-extracted lab values before optional EHR Visit entry."""
    row = db.query(LabExtraction).filter(LabExtraction.id == extraction_id).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lab extraction record not found.")
    patient = verify_patient_access(db, current_user, row.patient_id)

    now = datetime.now(timezone.utc)
    if payload.action == "reject":
        row.status = "rejected"
        row.verified_by_id = current_user.id
        row.verified_by_email = current_user.email
        row.verified_at = now
        row.reviewer_notes = payload.reviewer_notes
        db.commit()
        db.refresh(row)
        return _extraction_out(row)

    allowed_labs = {
        "fasting_glucose",
        "hba1c",
        "total_cholesterol",
        "ldl_cholesterol",
        "hdl_cholesterol",
        "triglycerides",
        "creatinine",
    }
    final_vals = dict(row.extracted_values_json or {})
    for k, v in payload.corrected_values.items():
        if k in allowed_labs and v is not None:
            final_vals[k] = round(float(v), 2)

    row.extracted_values_json = final_vals
    row.reference_flags_json = evaluate_reference_flags(final_vals)
    row.status = "verified"
    row.verified_by_id = current_user.id
    row.verified_by_email = current_user.email
    row.verified_at = now
    row.reviewer_notes = payload.reviewer_notes

    if payload.apply_to_visit_id is not None and final_vals:
        visit = (
            db.query(Visit)
            .filter(Visit.id == payload.apply_to_visit_id, Visit.patient_id == patient.id)
            .first()
        )
        if visit is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target visit not found.")
        prev_vals: dict[str, Any] = {}
        new_vals: dict[str, Any] = {}
        for k, v in final_vals.items():
            if k in allowed_labs:
                old_v = getattr(visit, k)
                if old_v != v:
                    prev_vals[k] = old_v
                    new_vals[k] = v
                    setattr(visit, k, v)
        if prev_vals:
            db.add(
                VisitRevision(
                    visit_id=visit.id,
                    editor_id=current_user.id,
                    editor_email=current_user.email,
                    change_reason=f"Verified lab extraction #{row.id}",
                    previous_values_json=prev_vals,
                    new_values_json=new_vals,
                )
            )
            chron = (
                db.query(Visit)
                .filter(Visit.patient_id == patient.id)
                .order_by(Visit.visit_date.asc(), Visit.id.asc())
                .all()
            )
            twin = build_digital_twin_snapshot(patient, chron[: chron.index(visit) + 1])
            visit.reliability_score = float(twin["reliability"]["score"])
            visit.digital_twin_json = twin
        row.visit_id = visit.id
    elif payload.create_new_visit_date is not None and final_vals:
        visit_kwargs = {k: v for k, v in final_vals.items() if k in allowed_labs}
        visit = Visit(
            patient_id=patient.id,
            doctor_id=current_user.id,
            visit_date=payload.create_new_visit_date,
            clinical_notes=f"Lab values committed from verified document #{row.document_id}.",
            **visit_kwargs,
        )
        db.add(visit)
        db.flush()
        chron = (
            db.query(Visit)
            .filter(Visit.patient_id == patient.id)
            .order_by(Visit.visit_date.asc(), Visit.id.asc())
            .all()
        )
        twin = build_digital_twin_snapshot(patient, chron)
        visit.reliability_score = float(twin["reliability"]["score"])
        visit.digital_twin_json = twin
        row.visit_id = visit.id

    log_audit_event(
        db,
        user=current_user,
        action_type="lab_extraction_verified",
        resource_type="lab_extraction",
        resource_id=row.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        ip_address=request.client.host if request.client else None,
        details={"visit_id": row.visit_id, "fields": sorted(final_vals.keys())},
        commit=False,
    )
    db.commit()
    db.refresh(row)
    return _extraction_out(row)
