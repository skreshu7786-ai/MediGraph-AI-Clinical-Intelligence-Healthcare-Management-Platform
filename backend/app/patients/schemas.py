"""Pydantic v2 schemas for Patient CRUD, conditions, allergies, and consent."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PatientCreate(BaseModel):
    """Create a patient profile."""

    external_code: str = Field(..., min_length=2, max_length=64, examples=["SYN-DEMO-101"])
    mrn: str | None = Field(default=None, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=120, examples=["Alex Rivera (Synthetic)"])
    date_of_birth: date | None = None
    age: float = Field(..., ge=18, le=115, examples=[58.0])
    sex: Literal[0, 1] = Field(..., description="0 = Female, 1 = Male", examples=[1])
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = None
    emergency_contact_name: str | None = Field(default=None, max_length=120)
    emergency_contact_phone: str | None = Field(default=None, max_length=40)
    smoking_status: Literal[0, 1, 2] = Field(default=0, examples=[1])
    family_history_cvd: Literal[0, 1] = Field(default=0, examples=[1])
    family_history_diabetes: Literal[0, 1] = Field(default=0, examples=[0])
    pregnancies: int = Field(default=0, ge=0, le=20, examples=[0])
    notes: str | None = Field(default=None)
    organization_id: int | None = None
    clinic_id: int | None = None
    assigned_doctor_id: int | None = None
    consent_status: Literal["granted", "pending", "withdrawn"] = "granted"


class PatientUpdate(BaseModel):
    """Partial update schema for a patient profile."""

    mrn: str | None = Field(default=None, max_length=64)
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    date_of_birth: date | None = None
    age: float | None = Field(default=None, ge=18, le=115)
    sex: Literal[0, 1] | None = None
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = None
    emergency_contact_name: str | None = Field(default=None, max_length=120)
    emergency_contact_phone: str | None = Field(default=None, max_length=40)
    smoking_status: Literal[0, 1, 2] | None = None
    family_history_cvd: Literal[0, 1] | None = None
    family_history_diabetes: Literal[0, 1] | None = None
    pregnancies: int | None = Field(default=None, ge=0, le=20)
    notes: str | None = None
    assigned_doctor_id: int | None = None
    clinic_id: int | None = None
    consent_status: Literal["granted", "pending", "withdrawn"] | None = None


class PatientDeactivateRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class ConditionCreate(BaseModel):
    condition_name: str = Field(..., min_length=2, max_length=160)
    icd10_code: str | None = Field(default=None, max_length=32)
    snomed_code: str | None = Field(default=None, max_length=32)
    status: Literal["active", "resolved", "remission"] = "active"
    diagnosed_date: date | None = None
    notes: str | None = None


class ConditionResponse(BaseModel):
    id: int
    patient_id: int
    condition_name: str
    icd10_code: str | None
    snomed_code: str | None
    status: str
    diagnosed_date: date | None
    notes: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AllergyCreate(BaseModel):
    allergen: str = Field(..., min_length=2, max_length=160)
    reaction: str | None = Field(default=None, max_length=255)
    severity: Literal["mild", "moderate", "severe"] = "moderate"


class AllergyResponse(BaseModel):
    id: int
    patient_id: int
    allergen: str
    reaction: str | None
    severity: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConsentCreate(BaseModel):
    consent_type: Literal[
        "clinical_care", "ai_decision_support", "deidentified_research", "communications"
    ] = "clinical_care"
    status: Literal["granted", "withdrawn"] = "granted"
    communication_preference: Literal["email", "sms", "portal_only", "none"] = "portal_only"
    notes: str | None = None


class ConsentResponse(BaseModel):
    id: int
    patient_id: int
    consent_type: str
    status: str
    communication_preference: str
    notes: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MedicationCreate(BaseModel):
    visit_id: int | None = None
    medication_name: str = Field(..., min_length=2, max_length=160)
    generic_name: str | None = Field(default=None, max_length=160)
    rxnorm_code: str | None = Field(default=None, max_length=32)
    dosage: str = Field(..., min_length=1, max_length=80)
    frequency: str = Field(..., min_length=1, max_length=80)
    route: Literal["oral", "iv", "im", "subcutaneous", "topical", "inhaled", "other"] = "oral"
    indication: str | None = Field(default=None, max_length=200)
    status: Literal["active", "completed", "discontinued", "on_hold"] = "active"
    start_date: date
    end_date: date | None = None
    notes: str | None = None
    acknowledge_allergy_risk: bool = False


class MedicationUpdate(BaseModel):
    status: Literal["active", "completed", "discontinued", "on_hold"] | None = None
    dosage: str | None = Field(default=None, min_length=1, max_length=80)
    frequency: str | None = Field(default=None, min_length=1, max_length=80)
    end_date: date | None = None
    notes: str | None = None


class MedicationResponse(BaseModel):
    id: int
    patient_id: int
    visit_id: int | None
    prescribed_by_email: str
    medication_name: str
    generic_name: str | None
    rxnorm_code: str | None
    dosage: str
    frequency: str
    route: str
    indication: str | None
    status: str
    allergy_warning: str | None
    start_date: date
    end_date: date | None
    notes: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PatientResponse(BaseModel):
    """Patient record returned by API."""

    id: int
    external_code: str
    mrn: str | None = None
    full_name: str
    date_of_birth: date | None = None
    age: float
    sex: int
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    smoking_status: int
    family_history_cvd: int
    family_history_diabetes: int
    pregnancies: int
    notes: str | None
    organization_id: int | None = None
    clinic_id: int | None = None
    assigned_doctor_id: int | None = None
    consent_status: str = "granted"
    is_active: bool = True
    deactivated_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    visit_count: int = 0
    latest_risk_tier: str | None = None

    model_config = ConfigDict(from_attributes=True)
