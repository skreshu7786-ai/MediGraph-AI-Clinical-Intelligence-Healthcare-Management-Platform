"""Pydantic v2 schemas for authentication, sessions, password resets, and user profiles."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class UserRegisterRequest(BaseModel):
    """Public self-registration payload (restricted to non-privileged clinical/patient roles)."""

    email: str = Field(..., min_length=5, max_length=255, examples=["dr.lin@medigraph.local"])
    full_name: str = Field(..., min_length=2, max_length=120, examples=["Dr. Maya Lin"])
    password: str = Field(..., min_length=8, max_length=128, examples=["StrongPass123!"])
    role: Literal["doctor", "patient"] = Field(default="doctor", examples=["doctor"])
    organization_code: str | None = Field(default=None, max_length=64)


class UserLoginRequest(BaseModel):
    """Password login payload."""

    email: str = Field(..., examples=["doctor@medigraph.local"])
    password: str = Field(..., examples=["ChangeMeDoctor123!"])


class RefreshTokenRequest(BaseModel):
    """Refresh token rotation payload."""

    refresh_token: str = Field(..., min_length=16)


class PasswordResetRequest(BaseModel):
    """Request a password reset token."""

    email: str = Field(..., min_length=5, max_length=255)


class PasswordResetConfirmRequest(BaseModel):
    """Complete a password reset using token."""

    token: str = Field(..., min_length=16)
    new_password: str = Field(..., min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    """Authenticated user password change."""

    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)


class UserResponse(BaseModel):
    """Public user profile response."""

    id: int
    email: str
    full_name: str
    role: str
    organization_id: int | None = None
    clinic_id: int | None = None
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime
    permissions: list[str] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    """JWT access token + refresh token response."""

    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in_seconds: int = 3600
    user: UserResponse


class SessionResponse(BaseModel):
    """Active user session metadata."""

    id: int
    jti: str
    expires_at: datetime
    revoked_at: datetime | None
    ip_address: str | None
    user_agent: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
