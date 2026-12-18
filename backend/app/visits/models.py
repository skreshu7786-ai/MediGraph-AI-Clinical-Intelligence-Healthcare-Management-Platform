"""Visit and immutable VisitRevision ORM models."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Visit(Base):
    """Outpatient visit with vitals, labs, clinician notes, reliability, and twin snapshot."""

    __tablename__ = "visits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    patient_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("patients.id", ondelete="CASCADE"), index=True, nullable=False
    )
    doctor_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    visit_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # Core vitals & anthropometrics
    bmi: Mapped[float | None] = mapped_column(Float, nullable=True)
    height_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    systolic_bp: Mapped[float | None] = mapped_column(Float, nullable=True)
    diastolic_bp: Mapped[float | None] = mapped_column(Float, nullable=True)
    heart_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    respiratory_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    body_temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    oxygen_saturation: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Labs
    fasting_glucose: Mapped[float | None] = mapped_column(Float, nullable=True)
    hba1c: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_cholesterol: Mapped[float | None] = mapped_column(Float, nullable=True)
    ldl_cholesterol: Mapped[float | None] = mapped_column(Float, nullable=True)
    hdl_cholesterol: Mapped[float | None] = mapped_column(Float, nullable=True)
    triglycerides: Mapped[float | None] = mapped_column(Float, nullable=True)
    creatinine: Mapped[float | None] = mapped_column(Float, nullable=True)
    insulin: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Symptoms / ECG markers / Clinician diagnosis
    chest_pain_type: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    exercise_angina: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    st_depression: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    symptoms: Mapped[str | None] = mapped_column(Text, nullable=True)
    clinician_diagnosis: Mapped[str | None] = mapped_column(Text, nullable=True)
    clinical_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Twin & reliability cache
    reliability_score: Mapped[float] = mapped_column(Float, default=100.0, nullable=False)
    digital_twin_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=True,
    )

    patient = relationship("Patient", back_populates="visits")
    revisions = relationship(
        "VisitRevision",
        back_populates="visit",
        cascade="all, delete-orphan",
        order_by="VisitRevision.created_at.desc()",
    )


class VisitRevision(Base):
    """Immutable change history preserving prior values whenever a visit is edited."""

    __tablename__ = "visit_revisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    visit_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("visits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    editor_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    editor_email: Mapped[str] = mapped_column(String(255), nullable=False)
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)
    previous_values_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    new_values_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    visit = relationship("Visit", back_populates="revisions")
