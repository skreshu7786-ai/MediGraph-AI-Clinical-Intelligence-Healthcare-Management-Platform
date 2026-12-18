"""Pydantic v2 schemas for Decision Audit & Clinician Feedback Loop."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ClinicianFeedbackCreate(BaseModel):
    """Append clinician assessment, decision reasoning, and observed outcome."""

    agreement: Literal["agree", "disagree", "uncertain"] = Field(..., examples=["agree"])
    clinical_notes: str | None = Field(default=None)
    observed_outcome: str | None = Field(default=None, max_length=120)
    follow_up_decision: str | None = Field(default=None, max_length=1000)


class ClinicianFeedbackResponse(BaseModel):
    """Persisted clinician feedback entry."""

    id: int
    audit_id: int
    clinician_email: str
    agreement: str
    clinical_notes: str | None
    observed_outcome: str | None
    follow_up_decision: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PredictionAuditResponse(BaseModel):
    """Append-only prediction audit entry with attached feedback history."""

    id: int
    patient_id: int | None
    visit_id: int | None
    clinician_email: str
    status: str
    overall_risk_tier: str | None
    cvd_probability: float | None
    diabetes_probability: float | None
    reliability_score: float
    is_ood: bool
    early_warning_triggered: bool
    is_what_if_simulation: bool
    model_name: str = "MediGraph Dual-Risk XGBoost"
    model_version: str = "cardiovascular-xgb-v1.0|diabetes-xgb-v1.0"
    data_quality_status: str = "high"
    review_status: str = "pending"
    limitations_json: list[str] = Field(default_factory=list)
    input_snapshot_json: dict[str, Any]
    explanation_json: dict[str, Any]
    created_at: datetime
    feedback_entries: list[ClinicianFeedbackResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
