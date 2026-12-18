"""Pydantic v2 schemas for the clinical prediction and decision-support endpoint."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

DISCLAIMER = "Decision support only. Not a diagnosis. A clinician makes the final decision."


class PredictRequest(BaseModel):
    """Request payload for longitudinal risk prediction and what-if simulation."""

    patient_id: int | None = Field(
        default=None,
        description="Existing patient ID (loads longitudinal visits for temporal features).",
        examples=[1],
    )
    visit_id: int | None = Field(
        default=None,
        description="Optional specific visit ID (defaults to patient's latest visit).",
    )
    clinical_inputs: dict[str, Any] | None = Field(
        default=None,
        description="Direct clinical feature payload (used when patient_id is omitted) or overrides.",
    )
    what_if_overrides: dict[str, Any] | None = Field(
        default=None,
        description="Editable Digital Twin what-if overrides (does not mutate stored visits).",
    )
    force_predict: bool = Field(
        default=False,
        description="Explicitly override fail-safe reliability block (warnings still attached).",
    )
    include_counterfactuals: bool = Field(default=True)
    include_graph: bool = Field(default=True)
    graph_hops: int = Field(default=2, ge=1, le=3)


class PredictResponse(BaseModel):
    """Comprehensive clinical decision-support response."""

    audit_id: int
    status: str
    disclaimer: str = DISCLAIMER
    patient_id: int | None = None
    visit_id: int | None = None
    assessment_date: str | None = None
    model_name: str = "MediGraph Dual-Risk XGBoost"
    model_version: str = "cardiovascular-xgb-v1.0|diabetes-xgb-v1.0"
    data_quality_status: str = "high"
    review_status: str = "pending"
    prediction_limitations: list[str] = Field(default_factory=list)
    is_what_if_simulation: bool = False
    overall_risk_tier: str | None = None
    reliability: dict[str, Any]
    warnings: list[str] = Field(default_factory=list)
    temporal_summary: dict[str, Any] | None = None
    early_risk_patterns: dict[str, Any] | None = None
    predictions: dict[str, Any] | None = None
    explanations: dict[str, Any] | None = None
    counterfactuals: dict[str, Any] | None = None
    knowledge_graph: dict[str, Any] | None = None
    decision_support_insights: list[str] = Field(default_factory=list)
