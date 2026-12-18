"""Real-time vital monitoring, thresholds, WebSockets, and telemetry ingestion API router."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.alerts.service import create_alert_if_not_duplicate
from app.audit.service import log_audit_event
from app.auth.dependencies import get_current_user, require_roles, verify_patient_access
from app.auth.models import User, UserSession
from app.core.database import SessionLocal, get_db
from app.core.security import decode_access_token
from app.monitoring.device_adapter import (
    SimulatedVitalDeviceAdapter,
    StandardMedicalDeviceAdapter,
)
from app.monitoring.models import MonitoringThreshold, VitalTelemetry
from app.monitoring.ws_manager import monitoring_ws_manager
from app.patients.models import Patient
from app.visits.models import Visit

router = APIRouter(prefix="/monitoring", tags=["Real-Time Patient Monitoring"])


class TelemetryIngestRequest(BaseModel):
    source_type: Literal["manual", "simulated_device", "external_device"] = "manual"
    device_id: str | None = Field(default=None, max_length=80)
    device_model: str | None = Field(default=None, max_length=120)
    heart_rate: float | None = Field(default=None, ge=20.0, le=260.0)
    systolic_bp: float | None = Field(default=None, ge=40.0, le=320.0)
    diastolic_bp: float | None = Field(default=None, ge=20.0, le=220.0)
    oxygen_saturation: float | None = Field(default=None, ge=40.0, le=100.0)
    body_temperature: float | None = Field(default=None, ge=30.0, le=45.0)
    blood_glucose: float | None = Field(default=None, ge=15.0, le=900.0)
    measured_at: datetime | None = None


class ThresholdUpdateRequest(BaseModel):
    hr_min: float = Field(50.0, ge=25.0, le=100.0)
    hr_max: float = Field(115.0, ge=70.0, le=220.0)
    sbp_min: float = Field(85.0, ge=50.0, le=130.0)
    sbp_max: float = Field(160.0, ge=110.0, le=260.0)
    dbp_max: float = Field(100.0, ge=60.0, le=160.0)
    spo2_min: float = Field(92.0, ge=70.0, le=99.0)
    temp_min: float = Field(35.5, ge=32.0, le=37.0)
    temp_max: float = Field(38.3, ge=37.0, le=42.0)
    glucose_min: float = Field(65.0, ge=30.0, le=100.0)
    glucose_max: float = Field(220.0, ge=120.0, le=600.0)


class TelemetryResponse(BaseModel):
    id: int
    patient_id: int
    source_type: str
    is_simulated: bool
    device_id: str | None
    device_model: str | None
    heart_rate: float | None
    systolic_bp: float | None
    diastolic_bp: float | None
    oxygen_saturation: float | None
    body_temperature: float | None
    blood_glucose: float | None
    is_abnormal: bool
    abnormal_flags: list[str]
    measured_at: datetime

    model_config = ConfigDict(from_attributes=True)


def _get_or_create_threshold(db: Session, patient_id: int) -> MonitoringThreshold:
    th = db.query(MonitoringThreshold).filter(MonitoringThreshold.patient_id == patient_id).first()
    if th is None:
        th = MonitoringThreshold(patient_id=patient_id)
        db.add(th)
        db.flush()
    return th


def _evaluate_abnormal_flags(th: MonitoringThreshold, payload: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    hr = payload.get("heart_rate")
    sbp = payload.get("systolic_bp")
    dbp = payload.get("diastolic_bp")
    spo2 = payload.get("oxygen_saturation")
    temp = payload.get("body_temperature")
    glu = payload.get("blood_glucose")

    if hr is not None and (hr < th.hr_min or hr > th.hr_max):
        flags.append(f"Heart Rate {hr} bpm outside [{th.hr_min}, {th.hr_max}]")
    if sbp is not None and (sbp < th.sbp_min or sbp > th.sbp_max):
        flags.append(f"Systolic BP {sbp} mmHg outside [{th.sbp_min}, {th.sbp_max}]")
    if dbp is not None and dbp > th.dbp_max:
        flags.append(f"Diastolic BP {dbp} mmHg > {th.dbp_max}")
    if spo2 is not None and spo2 < th.spo2_min:
        flags.append(f"SpO2 {spo2}% < {th.spo2_min}%")
    if temp is not None and (temp < th.temp_min or temp > th.temp_max):
        flags.append(f"Temp {temp}°C outside [{th.temp_min}, {th.temp_max}]")
    if glu is not None and (glu < th.glucose_min or glu > th.glucose_max):
        flags.append(f"Glucose {glu} mg/dL outside [{th.glucose_min}, {th.glucose_max}]")
    return flags


def _telemetry_out(row: VitalTelemetry) -> TelemetryResponse:
    return TelemetryResponse(
        id=row.id,
        patient_id=row.patient_id,
        source_type=row.source_type,
        is_simulated=row.is_simulated,
        device_id=row.device_id,
        device_model=row.device_model,
        heart_rate=row.heart_rate,
        systolic_bp=row.systolic_bp,
        diastolic_bp=row.diastolic_bp,
        oxygen_saturation=row.oxygen_saturation,
        body_temperature=row.body_temperature,
        blood_glucose=row.blood_glucose,
        is_abnormal=row.is_abnormal,
        abnormal_flags=row.abnormal_flags_json or [],
        measured_at=row.measured_at,
    )


async def _persist_and_broadcast(
    db: Session,
    *,
    patient: Patient,
    actor: User,
    normalized: dict[str, Any],
    request: Request | None = None,
) -> TelemetryResponse:
    th = _get_or_create_threshold(db, patient.id)
    flags = _evaluate_abnormal_flags(th, normalized)
    is_sim = bool(normalized.get("is_simulated")) or normalized.get("source_type") == "simulated_device"
    row = VitalTelemetry(
        patient_id=patient.id,
        recorded_by_id=actor.id,
        source_type=normalized["source_type"],
        is_simulated=is_sim,
        device_id=normalized.get("device_id"),
        device_model=normalized.get("device_model"),
        heart_rate=normalized.get("heart_rate"),
        systolic_bp=normalized.get("systolic_bp"),
        diastolic_bp=normalized.get("diastolic_bp"),
        oxygen_saturation=normalized.get("oxygen_saturation"),
        body_temperature=normalized.get("body_temperature"),
        blood_glucose=normalized.get("blood_glucose"),
        is_abnormal=bool(flags),
        abnormal_flags_json=flags,
        measured_at=normalized.get("measured_at") or datetime.now(timezone.utc),
    )
    db.add(row)
    db.flush()

    if flags:
        sim_tag = "[SIMULATED] " if is_sim else ""
        create_alert_if_not_duplicate(
            db,
            patient=patient,
            alert_type="abnormal_vital",
            severity="medium" if is_sim else "high",
            dedup_key=f"abnormal_vital:{patient.id}:{'sim' if is_sim else 'real'}",
            title=f"{sim_tag}Abnormal Vital Threshold Breach — {patient.full_name}",
            message="; ".join(flags),
            actor_email=actor.email,
        )

    log_audit_event(
        db,
        user=actor,
        action_type="telemetry_recorded",
        resource_type="vital_telemetry",
        resource_id=row.id,
        patient_id=patient.id,
        organization_id=patient.organization_id,
        ip_address=request.client.host if request and request.client else None,
        details={"source_type": row.source_type, "is_simulated": is_sim, "is_abnormal": row.is_abnormal},
        commit=False,
    )
    db.commit()
    db.refresh(row)

    out = _telemetry_out(row)
    await monitoring_ws_manager.broadcast(
        patient.id,
        {
            "event": "telemetry_update",
            "data": out.model_dump(mode="json"),
        },
    )
    return out


@router.get("/patients/{patient_id}/telemetry")
def get_patient_telemetry(
    patient_id: int,
    limit: int = Query(default=40, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> dict[str, Any]:
    verify_patient_access(db, current_user, patient_id)
    th = _get_or_create_threshold(db, patient_id)
    db.commit()
    rows = (
        db.query(VitalTelemetry)
        .filter(VitalTelemetry.patient_id == patient_id)
        .order_by(VitalTelemetry.measured_at.desc(), VitalTelemetry.id.desc())
        .limit(limit)
        .all()
    )
    return {
        "patient_id": patient_id,
        "thresholds": {
            "hr_min": th.hr_min,
            "hr_max": th.hr_max,
            "sbp_min": th.sbp_min,
            "sbp_max": th.sbp_max,
            "dbp_max": th.dbp_max,
            "spo2_min": th.spo2_min,
            "temp_min": th.temp_min,
            "temp_max": th.temp_max,
            "glucose_min": th.glucose_min,
            "glucose_max": th.glucose_max,
            "reviewed_by_email": th.reviewed_by_email,
        },
        "readings": [_telemetry_out(r).model_dump(mode="json") for r in reversed(rows)],
        "notice": "Simulated readings are explicitly tagged is_simulated=true and never replace real clinical device telemetry.",
    }


@router.post("/patients/{patient_id}/telemetry", response_model=TelemetryResponse, status_code=status.HTTP_201_CREATED)
async def ingest_patient_telemetry(
    patient_id: int,
    payload: TelemetryIngestRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor", "patient")),
) -> TelemetryResponse:
    patient = verify_patient_access(db, current_user, patient_id)
    if payload.source_type == "external_device":
        normalized = StandardMedicalDeviceAdapter().normalize_packet(payload.model_dump())
    else:
        normalized = {
            "source_type": payload.source_type,
            "is_simulated": payload.source_type == "simulated_device",
            "device_id": payload.device_id,
            "device_model": payload.device_model,
            "heart_rate": payload.heart_rate,
            "systolic_bp": payload.systolic_bp,
            "diastolic_bp": payload.diastolic_bp,
            "oxygen_saturation": payload.oxygen_saturation,
            "body_temperature": payload.body_temperature,
            "blood_glucose": payload.blood_glucose,
            "measured_at": payload.measured_at or datetime.now(timezone.utc),
        }
    return await _persist_and_broadcast(
        db, patient=patient, actor=current_user, normalized=normalized, request=request
    )


@router.post("/patients/{patient_id}/simulate", response_model=TelemetryResponse, status_code=status.HTTP_201_CREATED)
async def simulate_patient_device_reading(
    patient_id: int,
    request: Request,
    trigger_abnormal: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> TelemetryResponse:
    """Generate a clearly labeled simulated wearable reading and push it over WebSocket."""
    patient = verify_patient_access(db, current_user, patient_id)
    last_v = (
        db.query(Visit)
        .filter(Visit.patient_id == patient.id)
        .order_by(Visit.visit_date.desc(), Visit.id.desc())
        .first()
    )
    seed_packet = (
        {
            "heart_rate": last_v.heart_rate,
            "systolic_bp": last_v.systolic_bp,
            "diastolic_bp": last_v.diastolic_bp,
            "oxygen_saturation": last_v.oxygen_saturation,
            "body_temperature": last_v.body_temperature,
            "blood_glucose": last_v.fasting_glucose,
        }
        if last_v
        else {}
    )
    normalized = SimulatedVitalDeviceAdapter(trigger_abnormal=trigger_abnormal).normalize_packet(
        seed_packet
    )
    return await _persist_and_broadcast(
        db, patient=patient, actor=current_user, normalized=normalized, request=request
    )


@router.put("/patients/{patient_id}/thresholds")
def update_monitoring_thresholds(
    patient_id: int,
    payload: ThresholdUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("super_admin", "admin", "doctor")),
) -> dict[str, Any]:
    verify_patient_access(db, current_user, patient_id)
    th = _get_or_create_threshold(db, patient_id)
    for k, v in payload.model_dump().items():
        setattr(th, k, v)
    th.reviewed_by_email = current_user.email
    db.commit()
    db.refresh(th)
    return {"status": "updated", "patient_id": patient_id, "reviewed_by_email": th.reviewed_by_email}


@router.websocket("/ws/{patient_id}")
async def monitoring_websocket(
    websocket: WebSocket,
    patient_id: int,
    token: str = Query(...),
    db: Session = Depends(get_db),
) -> None:
    """Authenticated WebSocket streaming real-time patient telemetry updates."""
    payload = decode_access_token(token)
    if payload is None or "sub" not in payload:
        await websocket.close(code=1008)
        return

    try:
        jti = payload.get("jti")
        if jti:
            sess = db.query(UserSession).filter(UserSession.jti == str(jti)).first()
            if sess and sess.revoked_at is not None:
                await websocket.close(code=1008)
                return
        user = db.query(User).filter(User.email == str(payload["sub"])).first()
        if user is None or not user.is_active:
            await websocket.close(code=1008)
            return
        try:
            verify_patient_access(db, user, patient_id)
        except HTTPException:
            await websocket.close(code=1008)
            return
    finally:
        db.close()

    await monitoring_ws_manager.connect(patient_id, websocket)
    try:
        await websocket.send_json({"event": "connected", "patient_id": patient_id})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        monitoring_ws_manager.disconnect(patient_id, websocket)
    except Exception:
        monitoring_ws_manager.disconnect(patient_id, websocket)
