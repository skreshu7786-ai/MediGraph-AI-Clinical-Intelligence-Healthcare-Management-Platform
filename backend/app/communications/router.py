"""Doctor-Patient Appointments, Doctor Availability, Reminders & Secure Messaging API router."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.admin.models import Notification
from app.alerts.service import create_alert_if_not_duplicate
from app.audit.service import log_audit_event
from app.auth.dependencies import (
    get_current_user,
    require_roles,
    scope_patient_query,
    verify_patient_access,
)
from app.auth.models import User
from app.communications.models import Appointment, SecureMessage
from app.core.database import get_db
from app.patients.models import Patient

router = APIRouter(prefix="/communications", tags=["Doctor-Patient Communications"])

STANDARD_TIME_SLOTS = [
    "09:00",
    "09:30",
    "10:00",
    "10:30",
    "11:00",
    "11:30",
    "12:00",
    "14:00",
    "14:30",
    "15:00",
    "15:30",
    "16:00",
    "16:30",
]

ACTIVE_APPOINTMENT_STATUSES = {
    "Pending",
    "Confirmed",
    "Reschedule Requested",
    "requested",
    "confirmed",
}

_STATUS_CANONICAL: dict[str, str] = {
    "pending": "Pending",
    "requested": "Pending",
    "confirmed": "Confirmed",
    "rejected": "Rejected",
    "reschedule requested": "Reschedule Requested",
    "completed": "Completed",
    "cancelled": "Cancelled",
    "missed": "Missed",
}

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "Pending": {"Confirmed", "Rejected", "Reschedule Requested", "Cancelled", "Missed"},
    "Confirmed": {"Completed", "Cancelled", "Missed", "Reschedule Requested"},
    "Reschedule Requested": {"Confirmed", "Rejected", "Cancelled"},
    "Rejected": set(),
    "Completed": set(),
    "Cancelled": set(),
    "Missed": {"Confirmed", "Cancelled"},
}


def _canonical_status(raw: str | None) -> str | None:
    if raw is None:
        return None
    return _STATUS_CANONICAL.get(raw.strip().lower(), raw)


def _parse_slot_datetime(
    appt_date: date | None,
    appt_time: str | None,
    scheduled_at: datetime | None,
) -> tuple[datetime, date, str]:
    if scheduled_at is not None:
        dt = (
            scheduled_at.replace(tzinfo=timezone.utc)
            if scheduled_at.tzinfo is None
            else scheduled_at.astimezone(timezone.utc)
        )
        return dt, dt.date(), dt.strftime("%H:%M")

    if appt_date is None or not appt_time:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either `scheduled_at` or both `appointment_date` and `appointment_time` (HH:MM).",
        )
    try:
        parsed_t = datetime.strptime(appt_time.strip(), "%H:%M").time()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid `appointment_time` format. Expected 24-hour HH:MM (e.g. 10:30).",
        ) from exc

    dt = datetime.combine(appt_date, parsed_t, tzinfo=timezone.utc)
    return dt, appt_date, parsed_t.strftime("%H:%M")


def _check_slot_overlap(
    db: Session,
    *,
    doctor_id: int,
    patient_id: int,
    target_dt: datetime,
    exclude_appointment_id: int | None = None,
) -> None:
    window_start = target_dt - timedelta(minutes=29)
    window_end = target_dt + timedelta(minutes=29)

    q = db.query(Appointment).filter(
        Appointment.status.in_(list(ACTIVE_APPOINTMENT_STATUSES)),
        Appointment.scheduled_at >= window_start,
        Appointment.scheduled_at <= window_end,
        (Appointment.doctor_id == doctor_id) | (Appointment.patient_id == patient_id),
    )
    if exclude_appointment_id is not None:
        q = q.filter(Appointment.id != exclude_appointment_id)

    conflict = q.first()
    if conflict is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Selected time slot overlaps with an existing active appointment.",
        )


class DoctorDirectoryItem(BaseModel):
    id: int
    full_name: str
    email: str
    organization_id: int | None = None
    clinic_id: int | None = None

    model_config = ConfigDict(from_attributes=True)


class AppointmentCreateRequest(BaseModel):
    patient_id: int | None = None
    doctor_id: int | None = None
    scheduled_at: datetime | None = None
    appointment_date: date | None = None
    appointment_time: str | None = Field(default=None, max_length=16)
    appointment_type: Literal[
        "Online", "In-person", "consultation", "follow_up", "lab_review", "telehealth"
    ] = "Online"
    reason: str = Field(..., min_length=3, max_length=300)
    description: str | None = Field(default=None, max_length=2000)
    follow_up_date: date | None = None


class AppointmentUpdateRequest(BaseModel):
    status: Literal[
        "Pending",
        "Confirmed",
        "Rejected",
        "Reschedule Requested",
        "Completed",
        "Cancelled",
        "Missed",
        "requested",
        "confirmed",
        "completed",
        "cancelled",
        "missed",
    ] | None = None
    rejection_reason: str | None = Field(default=None, max_length=1000)
    proposed_date: date | None = None
    proposed_time: str | None = Field(default=None, max_length=16)
    scheduled_at: datetime | None = None
    consultation_notes: str | None = Field(default=None, max_length=4000)
    follow_up_date: date | None = None
    send_reminder: bool = False


class AppointmentResponse(BaseModel):
    id: int
    patient_id: int
    patient_name: str | None = None
    patient_email: str | None = None
    doctor_id: int
    doctor_name: str | None = None
    doctor_email: str | None = None
    organization_id: int | None = None
    scheduled_at: datetime
    appointment_date: date | None = None
    appointment_time: str | None = None
    appointment_type: str
    status: str
    reason: str
    description: str | None = None
    rejection_reason: str | None = None
    proposed_date: date | None = None
    proposed_time: str | None = None
    consultation_notes: str | None
    follow_up_date: date | None
    reminder_sent: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SecureMessageCreateRequest(BaseModel):
    subject: str | None = Field(default=None, max_length=200)
    body: str = Field(..., min_length=1, max_length=4000)


class SecureMessageResponse(BaseModel):
    id: int
    patient_id: int
    sender_id: int
    sender_email: str
    sender_role: str
    recipient_id: int | None
    subject: str | None
    body: str
    is_read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


def _appt_out(db: Session, appt: Appointment) -> AppointmentResponse:
    pat = db.query(Patient).filter(Patient.id == appt.patient_id).first()
    doc = db.query(User).filter(User.id == appt.doctor_id).first()
    sched = (
        appt.scheduled_at.replace(tzinfo=timezone.utc)
        if appt.scheduled_at.tzinfo is None
        else appt.scheduled_at
    )
    return AppointmentResponse(
        id=appt.id,
        patient_id=appt.patient_id,
        patient_name=pat.full_name if pat else None,
        patient_email=pat.email if pat else None,
        doctor_id=appt.doctor_id,
        doctor_name=doc.full_name if doc else None,
        doctor_email=doc.email if doc else None,
        organization_id=appt.organization_id,
        scheduled_at=sched,
        appointment_date=appt.appointment_date or sched.date(),
        appointment_time=appt.appointment_time or sched.strftime("%H:%M"),
        appointment_type=appt.appointment_type,
        status=_canonical_status(appt.status) or appt.status,
        reason=appt.reason,
        description=appt.description,
        rejection_reason=appt.rejection_reason,
        proposed_date=appt.proposed_date,
        proposed_time=appt.proposed_time,
        consultation_notes=appt.consultation_notes,
        follow_up_date=appt.follow_up_date,
        reminder_sent=appt.reminder_sent,
        created_at=appt.created_at,
        updated_at=appt.updated_at,
    )


@router.get("/doctors", response_model=list[DoctorDirectoryItem])
def list_available_doctors(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> list[DoctorDirectoryItem]:
    """List active clinicians available for consultation & appointment booking."""
    query = db.query(User).filter(User.role == "doctor", User.is_active.is_(True))
    if current_user.role != "super_admin" and current_user.organization_id is not None:
        query = query.filter(User.organization_id == current_user.organization_id)
    rows = query.order_by(User.full_name.asc(), User.id.asc()).all()
    return [DoctorDirectoryItem.model_validate(d) for d in rows]


@router.get("/doctors/{doctor_id}/availability")
def get_doctor_availability(
    doctor_id: int,
    appointment_date: date = Query(..., description="Target date YYYY-MM-DD"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> dict[str, Any]:
    """Return available and booked 30-minute consultation slots for an active doctor on a date."""
    doctor = (
        db.query(User)
        .filter(User.id == doctor_id, User.role == "doctor", User.is_active.is_(True))
        .first()
    )
    if doctor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found or inactive.")
    if (
        current_user.role != "super_admin"
        and current_user.organization_id is not None
        and doctor.organization_id != current_user.organization_id
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-organization access denied.")

    now = datetime.now(timezone.utc)
    if appointment_date < now.date():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot query or book availability for past dates.",
        )

    day_start = datetime.combine(appointment_date, time.min, tzinfo=timezone.utc)
    day_end = datetime.combine(appointment_date, time.max, tzinfo=timezone.utc)
    existing = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor.id,
            Appointment.status.in_(list(ACTIVE_APPOINTMENT_STATUSES)),
            Appointment.scheduled_at >= day_start,
            Appointment.scheduled_at <= day_end,
        )
        .all()
    )
    booked_times = {
        (ap.appointment_time or ap.scheduled_at.strftime("%H:%M")) for ap in existing
    }

    slots: list[dict[str, Any]] = []
    for hhmm in STANDARD_TIME_SLOTS:
        slot_t = datetime.strptime(hhmm, "%H:%M").time()
        slot_dt = datetime.combine(appointment_date, slot_t, tzinfo=timezone.utc)
        is_past = slot_dt <= now
        is_booked = hhmm in booked_times
        slots.append(
            {
                "time": hhmm,
                "available": not is_past and not is_booked,
                "reason": "past" if is_past else "booked" if is_booked else "available",
            }
        )

    return {
        "doctor_id": doctor.id,
        "doctor_name": doctor.full_name,
        "appointment_date": str(appointment_date),
        "slots": slots,
    }


@router.get("/appointments", response_model=list[AppointmentResponse])
def list_appointments(
    patient_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> list[AppointmentResponse]:
    allowed_pids = [p.id for p in scope_patient_query(db.query(Patient), db, current_user).all()]
    if patient_id is not None:
        verify_patient_access(db, current_user, patient_id)
        query = db.query(Appointment).filter(Appointment.patient_id == patient_id)
    elif current_user.role == "super_admin":
        query = db.query(Appointment)
    elif current_user.role == "doctor":
        query = db.query(Appointment).filter(
            (Appointment.doctor_id == current_user.id) | (Appointment.patient_id.in_(allowed_pids or [-1]))
        )
    else:
        query = db.query(Appointment).filter(Appointment.patient_id.in_(allowed_pids or [-1]))

    rows = query.order_by(Appointment.scheduled_at.asc(), Appointment.id.desc()).all()
    if status_filter:
        target_status = (_canonical_status(status_filter) or status_filter).lower()
        rows = [
            r
            for r in rows
            if (_canonical_status(r.status) or r.status).lower() == target_status
        ]
    return [_appt_out(db, r) for r in rows]


@router.get("/appointments/my", response_model=list[AppointmentResponse])
def list_my_appointments(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> list[AppointmentResponse]:
    """Return appointments belonging to the currently authenticated patient or doctor."""
    if current_user.role == "patient":
        pat_ids = [
            p.id
            for p in db.query(Patient.id)
            .filter(Patient.patient_user_id == current_user.id, Patient.is_active.is_(True))
            .all()
        ]
        rows = (
            db.query(Appointment)
            .filter(Appointment.patient_id.in_(pat_ids or [-1]))
            .order_by(Appointment.scheduled_at.asc(), Appointment.id.desc())
            .all()
        )
        return [_appt_out(db, r) for r in rows]
    if current_user.role == "doctor":
        rows = (
            db.query(Appointment)
            .filter(Appointment.doctor_id == current_user.id)
            .order_by(Appointment.scheduled_at.asc(), Appointment.id.desc())
            .all()
        )
        return [_appt_out(db, r) for r in rows]
    return list_appointments(patient_id=None, status_filter=None, db=db, current_user=current_user)


@router.post("/appointments", response_model=AppointmentResponse, status_code=status.HTTP_201_CREATED)
def create_appointment(
    payload: AppointmentCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> AppointmentResponse:
    if current_user.role == "patient":
        own_patient = (
            db.query(Patient)
            .filter(Patient.patient_user_id == current_user.id, Patient.is_active.is_(True))
            .first()
        )
        if own_patient is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active patient profile is linked to your account.",
            )
        if payload.patient_id is not None and payload.patient_id != own_patient.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients can only book appointments for themselves.",
            )
        patient = own_patient
    else:
        if payload.patient_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="`patient_id` is required when clinician schedules an appointment.",
            )
        patient = verify_patient_access(db, current_user, payload.patient_id)

    doc_id = payload.doctor_id or patient.assigned_doctor_id
    if doc_id is None and current_user.role == "doctor":
        doc_id = current_user.id
    if doc_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please select an available doctor (`doctor_id`).",
        )

    doctor = (
        db.query(User)
        .filter(User.id == doc_id, User.role == "doctor", User.is_active.is_(True))
        .first()
    )
    if doctor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found or inactive.")
    if current_user.role != "super_admin" and doctor.organization_id != patient.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot schedule appointment with a doctor outside patient's organization.",
        )

    sched_dt, appt_date, appt_time = _parse_slot_datetime(
        payload.appointment_date, payload.appointment_time, payload.scheduled_at
    )
    if sched_dt <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cannot book an appointment in the past.",
        )

    _check_slot_overlap(db, doctor_id=doctor.id, patient_id=patient.id, target_dt=sched_dt)

    initial_status = "Pending" if current_user.role == "patient" else "Confirmed"
    appt = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        organization_id=patient.organization_id,
        scheduled_at=sched_dt,
        appointment_date=appt_date,
        appointment_time=appt_time,
        appointment_type=payload.appointment_type,
        status=initial_status,
        reason=payload.reason.strip(),
        description=payload.description.strip() if payload.description else None,
        follow_up_date=payload.follow_up_date,
        created_by_id=current_user.id,
    )
    db.add(appt)
    db.flush()

    target_notify_user = doctor.id if current_user.role == "patient" else patient.patient_user_id
    if target_notify_user:
        db.add(
            Notification(
                user_id=target_notify_user,
                title=f"Appointment {initial_status}: {payload.appointment_type} ({appt_date} {appt_time})",
                message=f"{patient.full_name} — {payload.reason.strip()}",
            )
        )

    log_audit_event(
        db,
        user=current_user,
        action_type="appointment_created",
        resource_type="appointment",
        resource_id=appt.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        ip_address=request.client.host if request.client else None,
        details={
            "status": initial_status,
            "doctor_id": doctor.id,
            "appointment_date": str(appt_date),
            "appointment_time": appt_time,
        },
        commit=False,
    )
    db.commit()
    db.refresh(appt)
    return _appt_out(db, appt)


@router.post("/appointments/check-missed")
def check_and_flag_missed_followups(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> dict[str, Any]:
    """Detect overdue active appointments past their scheduled window and generate missed-follow-up alerts."""
    now = datetime.now(timezone.utc)
    allowed_pids = [p.id for p in scope_patient_query(db.query(Patient), db, current_user).all()]
    q = db.query(Appointment).filter(
        Appointment.status.in_(["Pending", "Confirmed", "requested", "confirmed"])
    )
    if current_user.role != "super_admin":
        q = q.filter(Appointment.patient_id.in_(allowed_pids or [-1]))
    candidates = q.all()

    flagged = 0
    for appt in candidates:
        sched = appt.scheduled_at.replace(tzinfo=timezone.utc) if appt.scheduled_at.tzinfo is None else appt.scheduled_at
        if sched < now:
            appt.status = "Missed"
            patient = db.query(Patient).filter(Patient.id == appt.patient_id).first()
            if patient is not None:
                create_alert_if_not_duplicate(
                    db,
                    patient=patient,
                    alert_type="missed_follow_up",
                    severity="high",
                    dedup_key=f"missed_follow_up:{patient.id}:appt_{appt.id}",
                    title=f"Missed Appointment / Follow-up — {patient.full_name}",
                    message=f"Overdue {appt.appointment_type} scheduled for {sched.isoformat()}.",
                    actor_email=current_user.email,
                )
            flagged += 1
    db.commit()
    return {"checked": len(candidates), "flagged_missed": flagged}


@router.get("/appointments/{appointment_id}", response_model=AppointmentResponse)
def get_appointment_detail(
    appointment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> AppointmentResponse:
    appt = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if appt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
    if current_user.role == "doctor" and appt.doctor_id == current_user.id:
        return _appt_out(db, appt)
    verify_patient_access(db, current_user, appt.patient_id)
    return _appt_out(db, appt)


def _apply_appointment_status_update(
    *,
    db: Session,
    appt: Appointment,
    payload: AppointmentUpdateRequest,
    current_user: User,
    request: Request,
) -> AppointmentResponse:
    if current_user.role == "doctor" and appt.doctor_id == current_user.id:
        patient = db.query(Patient).filter(Patient.id == appt.patient_id).first()
        if patient is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")
    else:
        patient = verify_patient_access(db, current_user, appt.patient_id)

    curr_status = _canonical_status(appt.status) or "Pending"
    target_status = _canonical_status(payload.status) if payload.status else None

    if current_user.role == "patient":
        if payload.consultation_notes is not None or payload.rejection_reason is not None or payload.proposed_date is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients cannot modify clinical notes, rejections, or doctor proposals.",
            )
        if target_status not in (None, "Cancelled", "Confirmed"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients may only cancel appointments or accept a proposed reschedule.",
            )
        if target_status == "Confirmed" and curr_status != "Reschedule Requested":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients can only confirm when responding to a doctor's reschedule proposal.",
            )

    if target_status is not None and target_status != curr_status:
        allowed_next = ALLOWED_TRANSITIONS.get(curr_status, set())
        if target_status not in allowed_next:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid status transition from '{curr_status}' to '{target_status}'.",
            )

        if target_status == "Rejected":
            if not payload.rejection_reason or not payload.rejection_reason.strip():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="A rejection reason is required when rejecting an appointment.",
                )
            appt.rejection_reason = payload.rejection_reason.strip()

        elif target_status == "Reschedule Requested":
            if payload.proposed_date is None or not payload.proposed_time:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Proposing a reschedule requires both `proposed_date` and `proposed_time` (HH:MM).",
                )
            prop_dt, prop_date, prop_time = _parse_slot_datetime(
                payload.proposed_date, payload.proposed_time, None
            )
            if prop_dt <= datetime.now(timezone.utc):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Proposed reschedule time must be in the future.",
                )
            appt.proposed_date = prop_date
            appt.proposed_time = prop_time

        elif target_status == "Confirmed" and curr_status == "Reschedule Requested":
            if appt.proposed_date and appt.proposed_time:
                new_dt, new_d, new_t = _parse_slot_datetime(appt.proposed_date, appt.proposed_time, None)
                _check_slot_overlap(
                    db,
                    doctor_id=appt.doctor_id,
                    patient_id=appt.patient_id,
                    target_dt=new_dt,
                    exclude_appointment_id=appt.id,
                )
                appt.scheduled_at = new_dt
                appt.appointment_date = new_d
                appt.appointment_time = new_t

        appt.status = target_status

    if payload.scheduled_at is not None and current_user.role != "patient":
        dt, d, t = _parse_slot_datetime(None, None, payload.scheduled_at)
        appt.scheduled_at = dt
        appt.appointment_date = d
        appt.appointment_time = t

    if payload.consultation_notes is not None:
        appt.consultation_notes = payload.consultation_notes
    if payload.follow_up_date is not None:
        appt.follow_up_date = payload.follow_up_date

    if appt.status == "Missed":
        create_alert_if_not_duplicate(
            db,
            patient=patient,
            alert_type="missed_follow_up",
            severity="high",
            dedup_key=f"missed_follow_up:{patient.id}:appt_{appt.id}",
            title=f"Missed Appointment / Follow-up — {patient.full_name}",
            message=f"Scheduled {appt.appointment_type} at {appt.scheduled_at.isoformat()} was marked missed.",
            actor_email=current_user.email,
        )

    # Notify counterparty on status transitions or explicit reminder
    notify_user_id = appt.doctor_id if current_user.role == "patient" else patient.patient_user_id
    if target_status is not None and notify_user_id:
        detail_msg = (
            f"Rejection reason: {appt.rejection_reason}"
            if appt.status == "Rejected" and appt.rejection_reason
            else f"Proposed slot: {appt.proposed_date} {appt.proposed_time}"
            if appt.status == "Reschedule Requested"
            else f"Scheduled slot: {appt.appointment_date or appt.scheduled_at.date()} {appt.appointment_time or appt.scheduled_at.strftime('%H:%M')}"
        )
        db.add(
            Notification(
                user_id=notify_user_id,
                title=f"Appointment {appt.status}: {appt.appointment_type}",
                message=detail_msg,
            )
        )

    if payload.send_reminder and patient.patient_user_id:
        appt.reminder_sent = True
        db.add(
            Notification(
                user_id=patient.patient_user_id,
                title="Follow-up Appointment Reminder",
                message=f"Reminder for {appt.appointment_type} on {appt.scheduled_at.strftime('%Y-%m-%d %H:%M UTC')}.",
            )
        )

    log_audit_event(
        db,
        user=current_user,
        action_type="appointment_updated",
        resource_type="appointment",
        resource_id=appt.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        ip_address=request.client.host if request.client else None,
        details={"status": appt.status, "reminder_sent": appt.reminder_sent},
        commit=False,
    )
    db.commit()
    db.refresh(appt)
    return _appt_out(db, appt)


@router.patch("/appointments/{appointment_id}/status", response_model=AppointmentResponse)
def update_appointment_status(
    appointment_id: int,
    payload: AppointmentUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> AppointmentResponse:
    """Transition appointment status with full RBAC, validation, and notification triggers."""
    appt = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if appt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
    return _apply_appointment_status_update(
        db=db, appt=appt, payload=payload, current_user=current_user, request=request
    )


@router.patch("/appointments/{appointment_id}", response_model=AppointmentResponse)
def update_appointment(
    appointment_id: int,
    payload: AppointmentUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> AppointmentResponse:
    appt = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if appt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
    return _apply_appointment_status_update(
        db=db, appt=appt, payload=payload, current_user=current_user, request=request
    )


@router.delete("/appointments/{appointment_id}", response_model=AppointmentResponse)
def cancel_appointment_delete(
    appointment_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> AppointmentResponse:
    """Cancel a permitted appointment without deleting clinical history."""
    appt = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if appt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
    return _apply_appointment_status_update(
        db=db,
        appt=appt,
        payload=AppointmentUpdateRequest(status="Cancelled"),
        current_user=current_user,
        request=request,
    )


@router.get("/messages/{patient_id}", response_model=list[SecureMessageResponse])
def list_patient_messages(
    patient_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> list[SecureMessageResponse]:
    verify_patient_access(db, current_user, patient_id)
    rows = (
        db.query(SecureMessage)
        .filter(SecureMessage.patient_id == patient_id)
        .order_by(SecureMessage.created_at.asc(), SecureMessage.id.asc())
        .all()
    )
    return [SecureMessageResponse.model_validate(r) for r in rows]


@router.post(
    "/messages/{patient_id}",
    response_model=SecureMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_secure_message(
    patient_id: int,
    payload: SecureMessageCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> SecureMessageResponse:
    patient = verify_patient_access(db, current_user, patient_id)
    recipient_id = (
        patient.assigned_doctor_id if current_user.role == "patient" else patient.patient_user_id
    )
    msg = SecureMessage(
        patient_id=patient.id,
        sender_id=current_user.id,
        sender_email=current_user.email,
        sender_role=current_user.role,
        recipient_id=recipient_id,
        subject=payload.subject.strip() if payload.subject else None,
        body=payload.body.strip(),
        is_read=False,
    )
    db.add(msg)
    db.flush()

    if recipient_id:
        db.add(
            Notification(
                user_id=recipient_id,
                title=f"New Secure Message ({patient.full_name})",
                message=(payload.subject or payload.body)[:180],
            )
        )

    log_audit_event(
        db,
        user=current_user,
        action_type="secure_message_sent",
        resource_type="secure_message",
        resource_id=msg.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        ip_address=request.client.host if request.client else None,
        details={"recipient_id": recipient_id},
        commit=False,
    )
    db.commit()
    db.refresh(msg)
    return SecureMessageResponse.model_validate(msg)


@router.post("/messages/{message_id}/read", response_model=SecureMessageResponse)
def mark_message_read(
    message_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> SecureMessageResponse:
    msg = db.query(SecureMessage).filter(SecureMessage.id == message_id).first()
    if msg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found.")
    verify_patient_access(db, current_user, msg.patient_id)
    msg.is_read = True
    db.commit()
    db.refresh(msg)
    return SecureMessageResponse.model_validate(msg)
