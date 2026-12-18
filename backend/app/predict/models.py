"""ModelVersion and ModelEvaluation ORM models for ML governance."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ModelVersion(Base):
    """Versioned ML artifact registry with approval and rollback governance."""

    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    disease: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    algorithm: Mapped[str] = mapped_column(String(64), default="XGBoost+SigmoidCalib+MAPIE", nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="approved", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    thresholds_json: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {"low_upper": 0.30, "medium_upper": 0.65, "screening": 0.30},
        nullable=False,
    )
    training_dataset: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    evaluations = relationship(
        "ModelEvaluation",
        back_populates="model_version",
        cascade="all, delete-orphan",
        order_by="ModelEvaluation.created_at.desc()",
    )


class ModelEvaluation(Base):
    """Persisted validation and external evaluation metrics for a ModelVersion."""

    __tablename__ = "model_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    model_version_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dataset_name: Mapped[str] = mapped_column(String(120), nullable=False)
    split_name: Mapped[str] = mapped_column(String(48), default="test", nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    auroc: Mapped[float | None] = mapped_column(Float, nullable=True)
    auprc: Mapped[float | None] = mapped_column(Float, nullable=True)
    sensitivity: Mapped[float | None] = mapped_column(Float, nullable=True)
    specificity: Mapped[float | None] = mapped_column(Float, nullable=True)
    precision: Mapped[float | None] = mapped_column(Float, nullable=True)
    f1: Mapped[float | None] = mapped_column(Float, nullable=True)
    brier_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    calibration_ece: Mapped[float | None] = mapped_column(Float, nullable=True)
    conformal_coverage: Mapped[float | None] = mapped_column(Float, nullable=True)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    model_version = relationship("ModelVersion", back_populates="evaluations")
