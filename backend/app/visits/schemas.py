"""Pydantic v2 schemas for Patient Visits, Revisions, and Digital Health Twin diffs."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class VisitCreate(BaseModel):
    """Create a longitudinal outpatient visit for a patient."""

    visit_date: date = Field(..., examples=["2026-12-01"])
    bmi: float | None = Field(default=None, ge=8.0, le=90.0)
    height_cm: float | None = Field(default=None, ge=50.0, le=260.0)
    weight_kg: float | None = Field(default=None, ge=15.0, le=400.0)
    systolic_bp: float | None = Field(default=None, ge=40.0, le=320.0)
    diastolic_bp: float | None = Field(default=None, ge=20.0, le=220.0)
    heart_rate: float | None = Field(default=None, ge=20.0, le=260.0)
    respiratory_rate: float | None = Field(default=None, ge=4.0, le=80.0)
    body_temperature: float | None = Field(default=None, ge=30.0, le=45.0)
    oxygen_saturation: float | None = Field(default=None, ge=40.0, le=100.0)
    fasting_glucose: float | None = Field(default=None, ge=15.0, le=900.0)
    hba1c: float | None = Field(default=None, ge=2.0, le=22.0)
    total_cholesterol: float | None = Field(default=None, ge=40.0, le=900.0)
    ldl_cholesterol: float | None = Field(default=None, ge=10.0, le=700.0)
    hdl_cholesterol: float | None = Field(default=None, ge=5.0, le=200.0)
    triglycerides: float | None = Field(default=None, ge=10.0, le=3000.0)
    creatinine: float | None = Field(default=None, ge=0.1, le=25.0)
    insulin: float | None = Field(default=None, ge=0.5, le=1200.0)
    chest_pain_type: Literal[0, 1, 2, 3] = Field(default=0)
    exercise_angina: Literal[0, 1] = Field(default=0)
    st_depression: float = Field(default=0.0, ge=0.0, le=10.0)
    symptoms: str | None = None
    clinician_diagnosis: str | None = None
    clinical_notes: str | None = None


class VisitUpdate(BaseModel):
    """Authorized visit revision payload requiring an explicit change reason."""

    change_reason: str = Field(..., min_length=3, max_length=500)
    visit_date: date | None = None
    bmi: float | None = Field(default=None, ge=8.0, le=90.0)
    height_cm: float | None = Field(default=None, ge=50.0, le=260.0)
    weight_kg: float | None = Field(default=None, ge=15.0, le=400.0)
    systolic_bp: float | None = Field(default=None, ge=40.0, le=320.0)
    diastolic_bp: float | None = Field(default=None, ge=20.0, le=220.0)
    heart_rate: float | None = Field(default=None, ge=20.0, le=260.0)
    respiratory_rate: float | None = Field(default=None, ge=4.0, le=80.0)
    body_temperature: float | None = Field(default=None, ge=30.0, le=45.0)
    oxygen_saturation: float | None = Field(default=None, ge=40.0, le=100.0)
    fasting_glucose: float | None = Field(default=None, ge=15.0, le=900.0)
    hba1c: float | None = Field(default=None, ge=2.0, le=22.0)
    total_cholesterol: float | None = Field(default=None, ge=40.0, le=900.0)
    ldl_cholesterol: float | None = Field(default=None, ge=10.0, le=700.0)
    hdl_cholesterol: float | None = Field(default=None, ge=5.0, le=200.0)
    triglycerides: float | None = Field(default=None, ge=10.0, le=3000.0)
    creatinine: float | None = Field(default=None, ge=0.1, le=25.0)
    insulin: float | None = Field(default=None, ge=0.5, le=1200.0)
    chest_pain_type: Literal[0, 1, 2, 3] | None = None
    exercise_angina: Literal[0, 1] | None = None
    st_depression: float | None = Field(default=None, ge=0.0, le=10.0)
    symptoms: str | None = None
    clinician_diagnosis: str | None = None
    clinical_notes: str | None = None


class VisitRevisionResponse(BaseModel):
    id: int
    visit_id: int
    editor_email: str
    change_reason: str
    previous_values_json: dict[str, Any]
    new_values_json: dict[str, Any]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class VisitResponse(BaseModel):
    """Visit record with reliability score and Digital Health Twin JSON snapshot."""

    id: int
    patient_id: int
    doctor_id: int | None = None
    visit_date: date
    bmi: float | None
    height_cm: float | None = None
    weight_kg: float | None = None
    systolic_bp: float | None
    diastolic_bp: float | None
    heart_rate: float | None
    respiratory_rate: float | None = None
    body_temperature: float | None = None
    oxygen_saturation: float | None = None
    fasting_glucose: float | None
    hba1c: float | None
    total_cholesterol: float | None
    ldl_cholesterol: float | None
    hdl_cholesterol: float | None
    triglycerides: float | None
    creatinine: float | None
    insulin: float | None
    chest_pain_type: int
    exercise_angina: int
    st_depression: float
    symptoms: str | None = None
    clinician_diagnosis: str | None = None
    clinical_notes: str | None
    reliability_score: float
    digital_twin_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
