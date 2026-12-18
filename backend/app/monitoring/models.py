"""VitalTelemetry and MonitoringThreshold ORM models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class VitalTelemetry(Base):
    """Timestamped patient monitoring measurement distinguishing manual, simulated, and real devices."""

    __tablename__ = "vital_telemetry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    patient_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recorded_by_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    source_type: Mapped[str] = mapped_column(
        String(32), default="manual", nullable=False, index=True
    )  # "manual" | "simulated_device" | "external_device"
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    device_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    device_model: Mapped[str | None] = mapped_column(String(120), nullable=True)

    heart_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    systolic_bp: Mapped[float | None] = mapped_column(Float, nullable=True)
    diastolic_bp: Mapped[float | None] = mapped_column(Float, nullable=True)
    oxygen_saturation: Mapped[float | None] = mapped_column(Float, nullable=True)
    body_temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    blood_glucose: Mapped[float | None] = mapped_column(Float, nullable=True)

    is_abnormal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    abnormal_flags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    measured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class MonitoringThreshold(Base):
    """Clinician-reviewed vital monitoring thresholds per patient."""

    __tablename__ = "monitoring_thresholds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    patient_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    hr_min: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    hr_max: Mapped[float] = mapped_column(Float, default=115.0, nullable=False)
    sbp_min: Mapped[float] = mapped_column(Float, default=85.0, nullable=False)
    sbp_max: Mapped[float] = mapped_column(Float, default=160.0, nullable=False)
    dbp_max: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    spo2_min: Mapped[float] = mapped_column(Float, default=92.0, nullable=False)
    temp_min: Mapped[float] = mapped_column(Float, default=35.5, nullable=False)
    temp_max: Mapped[float] = mapped_column(Float, default=38.3, nullable=False)
    glucose_min: Mapped[float] = mapped_column(Float, default=65.0, nullable=False)
    glucose_max: Mapped[float] = mapped_column(Float, default=220.0, nullable=False)
    reviewed_by_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
