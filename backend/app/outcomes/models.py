"""ClinicalOutcome ORM model for prospective outcome tracking."""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ClinicalOutcome(Base):
    """Observed clinical outcome recorded by a clinician after a risk assessment."""

    __tablename__ = "clinical_outcomes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    audit_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("prediction_audits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    patient_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recorded_by_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    recorded_by_email: Mapped[str] = mapped_column(String(255), nullable=False)
    follow_up_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    outcome_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    target_disease: Mapped[str] = mapped_column(String(32), default="cardiovascular", nullable=False)
    observed_positive: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    clinician_assessment: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_observations: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
