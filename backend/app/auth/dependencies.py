"""Authentication, RBAC, organization-level, and patient-level access dependencies."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.models import User, UserSession
from app.auth.rbac import ROLE_PERMISSION_MAP
from app.core.database import get_db
from app.core.security import decode_access_token
from app.patients.models import Patient, PatientAssignment

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate Bearer JWT token, session revocation status, and return active User."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials missing.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    if payload is None or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    jti = payload.get("jti")
    if jti:
        session = db.query(UserSession).filter(UserSession.jti == str(jti)).first()
        if session is not None:
            if session.revoked_at is not None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Session has been logged out or revoked.",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            exp_at = session.expires_at
            if exp_at.tzinfo is None:
                exp_at = exp_at.replace(tzinfo=timezone.utc)
            if exp_at < datetime.now(timezone.utc):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Session has expired.",
                    headers={"WWW-Authenticate": "Bearer"},
                )

    user = db.query(User).filter(User.email == str(payload["sub"])).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return user


def get_token_jti(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str | None:
    """Extract JWT `jti` from Bearer header if present."""
    if not credentials or not credentials.credentials:
        return None
    payload = decode_access_token(credentials.credentials)
    return str(payload["jti"]) if payload and "jti" in payload else None


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Enforce that current user holds one of `allowed_roles`."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' lacks permission for this action.",
            )
        return current_user

    return _checker


def require_permissions(*required_perms: str) -> Callable[[User], User]:
    """Enforce that current user's role grants all `required_perms`."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        granted = ROLE_PERMISSION_MAP.get(current_user.role, set())
        missing = [p for p in required_perms if p not in granted]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission(s): {', '.join(missing)}.",
            )
        return current_user

    return _checker


def verify_patient_access(
    db: Session,
    current_user: User,
    patient_id: int,
    *,
    allow_inactive: bool = False,
    allow_patient_self: bool = True,
) -> Patient:
    """Fetch patient and enforce organization-level and patient-level access controls."""
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    if not patient.is_active and not allow_inactive and current_user.role not in {"super_admin", "admin"}:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient record is deactivated.")

    role = current_user.role
    if role == "super_admin":
        return patient

    if role == "researcher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Researchers cannot access identifiable individual patient records.",
        )

    if role == "patient":
        if allow_patient_self and patient.patient_user_id == current_user.id:
            return patient
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patients can only access their own authorized health records.",
        )

    if role == "admin":
        if current_user.organization_id is None:
            if patient.organization_id is not None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cross-organization patient access is forbidden.",
                )
        elif patient.organization_id != current_user.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-organization patient access is forbidden.",
            )
        return patient

    if role == "doctor":
        # 1. Organization isolation
        if current_user.organization_id is not None:
            if patient.organization_id != current_user.organization_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cross-organization patient access is forbidden.",
                )
        elif patient.organization_id is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Doctor outside organization cannot access organization-scoped patient.",
            )

        # 2. Doctor-level assignment isolation
        is_primary = patient.assigned_doctor_id == current_user.id
        has_assignment = (
            db.query(PatientAssignment)
            .filter(
                PatientAssignment.patient_id == patient.id,
                PatientAssignment.doctor_id == current_user.id,
                PatientAssignment.is_active.is_(True),
            )
            .first()
            is not None
        )
        # If patient has an assigned doctor or explicit assignments, enforce assignment check
        any_assignment = (
            db.query(PatientAssignment)
            .filter(PatientAssignment.patient_id == patient.id, PatientAssignment.is_active.is_(True))
            .first()
            is not None
        )
        if (patient.assigned_doctor_id is not None or any_assignment) and not (is_primary or has_assignment):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not assigned to this patient's care team.",
            )
        return patient

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized role.")


def scope_patient_query(query, db: Session, current_user: User):
    """Apply organization-level and doctor-level SQL filters to a Patient query."""
    role = current_user.role
    if role == "super_admin":
        return query
    if role == "admin":
        if current_user.organization_id is not None:
            return query.filter(Patient.organization_id == current_user.organization_id)
        return query.filter(Patient.organization_id.is_(None))
    if role == "doctor":
        if current_user.organization_id is not None:
            query = query.filter(Patient.organization_id == current_user.organization_id)
        else:
            query = query.filter(Patient.organization_id.is_(None))
        assigned_ids = [
            row[0]
            for row in db.query(PatientAssignment.patient_id)
            .filter(
                PatientAssignment.doctor_id == current_user.id,
                PatientAssignment.is_active.is_(True),
            )
            .all()
        ]
        return query.filter(
            (Patient.assigned_doctor_id == current_user.id)
            | (Patient.id.in_(assigned_ids))
            | (Patient.assigned_doctor_id.is_(None))
        )
    if role == "patient":
        return query.filter(Patient.patient_user_id == current_user.id)
    # Researcher or unknown: never return identifiable patients
    return query.filter(Patient.id == -1)
