"""Append-only Decision Audit, Clinician Feedback, and Tamper-Evident AuditEvent ORM models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class PredictionAudit(Base):
    """Immutable append-only log of clinical risk predictions & explanations."""

    __tablename__ = "prediction_audits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    patient_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("patients.id", ondelete="SET NULL"), nullable=True, index=True
    )
    visit_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("visits.id", ondelete="SET NULL"), nullable=True
    )
    clinician_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(48), nullable=False)
    overall_risk_tier: Mapped[str | None] = mapped_column(String(24), nullable=True)
    cvd_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    diabetes_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    reliability_score: Mapped[float] = mapped_column(Float, nullable=False)
    is_ood: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    early_warning_triggered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_what_if_simulation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    model_name: Mapped[str] = mapped_column(
        String(120), default="MediGraph Dual-Risk XGBoost", nullable=False
    )
    model_version: Mapped[str] = mapped_column(
        String(64), default="cardiovascular-xgb-v1.0|diabetes-xgb-v1.0", nullable=False
    )
    data_quality_status: Mapped[str] = mapped_column(String(32), default="high", nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    limitations_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    input_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    explanation_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    feedback_entries = relationship(
        "ClinicianFeedback",
        back_populates="audit",
        order_by="ClinicianFeedback.created_at.asc()",
    )


class ClinicianFeedback(Base):
    """Append-only clinician review & decision record linked to a PredictionAudit."""

    __tablename__ = "clinician_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    audit_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("prediction_audits.id", ondelete="CASCADE"), nullable=False, index=True
    )
    clinician_email: Mapped[str] = mapped_column(String(255), nullable=False)
    agreement: Mapped[str] = mapped_column(String(32), nullable=False)
    clinical_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    observed_outcome: Mapped[str | None] = mapped_column(String(120), nullable=True)
    follow_up_decision: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    audit = relationship("PredictionAudit", back_populates="feedback_entries")


class AuditEvent(Base):
    """Tamper-evident hash-chained security and clinical activity audit ledger."""

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    organization_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    patient_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    event_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
