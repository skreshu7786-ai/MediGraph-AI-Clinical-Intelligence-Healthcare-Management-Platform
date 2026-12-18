"""Authentication API router: login, refresh, logout, password reset, sessions, and registration."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.audit.service import log_audit_event
from app.auth.dependencies import get_current_user, get_token_jti, require_roles
from app.auth.models import LoginAttempt, PasswordResetToken, User, UserSession
from app.auth.rbac import get_permissions_for_role
from app.auth.schemas import (
    ChangePasswordRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshTokenRequest,
    SessionResponse,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.orgs.models import Organization
from app.patients.models import ConsentRecord, Patient

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        organization_id=user.organization_id,
        clinic_id=user.clinic_id,
        is_active=user.is_active,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        permissions=get_permissions_for_role(user.role),
    )


def _issue_session_tokens(
    db: Session,
    user: User,
    request: Request,
) -> TokenResponse:
    settings = get_settings()
    access_token, jti = create_access_token(
        subject=user.email,
        role=user.role,
        organization_id=user.organization_id,
    )
    raw_refresh = generate_opaque_token()
    session_row = UserSession(
        user_id=user.id,
        jti=jti,
        refresh_token_hash=hash_token(raw_refresh),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS),
        ip_address=request.client.host if request.client else None,
        user_agent=(request.headers.get("user-agent") or "")[:255] or None,
    )
    db.add(session_row)
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in_seconds=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=_to_user_response(user),
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new clinician or patient user (when public registration is enabled)",
)
def register_user(
    payload: UserRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Create a doctor or patient account; privileged roles require admin provisioning."""
    settings = get_settings()
    if not settings.ALLOW_PUBLIC_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public self-registration is disabled. Contact an administrator.",
        )

    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    org_id: int | None = None
    if payload.organization_code:
        org = db.query(Organization).filter(Organization.code == payload.organization_code).first()
        if org is None or not org.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Specified organization code not found or inactive.",
            )
        org_id = org.id
    elif settings.APP_ENV == "development":
        default_org = db.query(Organization).filter(Organization.code == "ORG-DEFAULT").first()
        if default_org is not None:
            org_id = default_org.id

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        organization_id=org_id,
    )
    db.add(user)
    db.flush()

    if user.role == "patient":
        default_doc = (
            db.query(User)
            .filter(User.role == "doctor", User.is_active.is_(True), User.organization_id == org_id)
            .order_by(User.id.asc())
            .first()
        )
        pat_code = f"PAT-{user.id:05d}"
        patient = Patient(
            external_code=pat_code,
            mrn=pat_code,
            full_name=user.full_name,
            email=user.email,
            age=30.0,
            sex=0,
            organization_id=org_id,
            assigned_doctor_id=default_doc.id if default_doc else None,
            patient_user_id=user.id,
            consent_status="granted",
        )
        db.add(patient)
        db.flush()
        db.add(
            ConsentRecord(
                patient_id=patient.id,
                consent_type="clinical_care",
                status="granted",
                communication_preference="portal_only",
                recorded_by_id=user.id,
                notes="Created during patient portal registration",
            )
        )

    log_audit_event(
        db,
        user=user,
        action_type="user_registered",
        resource_type="user",
        resource_id=user.id,
        ip_address=request.client.host if request.client else None,
        details={"role": user.role, "organization_id": org_id},
        commit=False,
    )
    db.commit()
    db.refresh(user)
    return _issue_session_tokens(db, user, request)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate user, record login attempt, and issue JWT + refresh token",
)
def login_user(
    payload: UserLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Verify email + bcrypt password with lockout protection and session tracking."""
    settings = get_settings()
    ip_addr = request.client.host if request.client else None
    email_lower = payload.email.lower()
    user = db.query(User).filter(User.email == email_lower).first()
    now = datetime.now(timezone.utc)

    if user is not None and user.locked_until is not None:
        locked_until = (
            user.locked_until.replace(tzinfo=timezone.utc)
            if user.locked_until.tzinfo is None
            else user.locked_until
        )
        if locked_until > now:
            db.add(
                LoginAttempt(
                    email=email_lower,
                    user_id=user.id,
                    success=False,
                    ip_address=ip_addr,
                    reason="account_locked",
                )
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Account temporarily locked due to repeated failed login attempts.",
            )
        user.locked_until = None
        user.failed_login_attempts = 0

    if user is None or not verify_password(payload.password, user.hashed_password):
        if user is not None:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=settings.LOCKOUT_MINUTES)
        db.add(
            LoginAttempt(
                email=email_lower,
                user_id=user.id if user else None,
                success=False,
                ip_address=ip_addr,
                reason="invalid_credentials",
            )
        )
        log_audit_event(
            db,
            user=user,
            user_email=email_lower,
            action_type="login_failed",
            resource_type="auth",
            ip_address=ip_addr,
            details={"reason": "invalid_credentials"},
            commit=False,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        db.add(
            LoginAttempt(
                email=email_lower,
                user_id=user.id,
                success=False,
                ip_address=ip_addr,
                reason="account_disabled",
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled.",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    db.add(
        LoginAttempt(
            email=email_lower,
            user_id=user.id,
            success=True,
            ip_address=ip_addr,
            reason="ok",
        )
    )
    log_audit_event(
        db,
        user=user,
        action_type="login_success",
        resource_type="auth",
        ip_address=ip_addr,
        details={"role": user.role},
        commit=False,
    )
    return _issue_session_tokens(db, user, request)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate refresh token and issue a fresh access token",
)
def refresh_access_token(
    payload: RefreshTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Validate an active unrevoked refresh token and issue rotated tokens."""
    token_hash = hash_token(payload.refresh_token)
    session_row = (
        db.query(UserSession).filter(UserSession.refresh_token_hash == token_hash).first()
    )
    now = datetime.now(timezone.utc)
    if session_row is None or session_row.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked refresh token.",
        )
    exp_at = (
        session_row.expires_at.replace(tzinfo=timezone.utc)
        if session_row.expires_at.tzinfo is None
        else session_row.expires_at
    )
    if exp_at < now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired.",
        )

    user = db.query(User).filter(User.id == session_row.user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account inactive or missing.",
        )

    session_row.revoked_at = now
    return _issue_session_tokens(db, user, request)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Revoke the active JWT session",
)
def logout_user(
    request: Request,
    current_user: User = Depends(get_current_user),
    jti: str | None = Depends(get_token_jti),
    db: Session = Depends(get_db),
) -> Response:
    """Revoke current session JTI so access & refresh tokens are immediately invalidated."""
    if jti:
        session_row = db.query(UserSession).filter(UserSession.jti == jti).first()
        if session_row and session_row.revoked_at is None:
            session_row.revoked_at = datetime.now(timezone.utc)
    log_audit_event(
        db,
        user=current_user,
        action_type="logout",
        resource_type="auth",
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/password-reset/request",
    summary="Request a single-use password reset token",
)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Generate a single-use hashed password reset token (delivery via configured channel)."""
    settings = get_settings()
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if user is None or not user.is_active:
        return {"message": "If an account exists for that email, a reset instruction was generated."}

    raw_token = generate_opaque_token()
    reset_row = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    db.add(reset_row)
    log_audit_event(
        db,
        user=user,
        action_type="password_reset_requested",
        resource_type="auth",
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    db.commit()
    resp: dict[str, str] = {
        "message": "If an account exists for that email, a reset instruction was generated."
    }
    if settings.APP_ENV in {"development", "test"}:
        resp["dev_reset_token"] = raw_token
    return resp


@router.post(
    "/password-reset/confirm",
    summary="Confirm password reset using single-use token",
)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Validate reset token, update password hash, and revoke active sessions."""
    now = datetime.now(timezone.utc)
    row = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == hash_token(payload.token))
        .first()
    )
    if row is None or row.used_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or used reset token.")
    exp_at = (
        row.expires_at.replace(tzinfo=timezone.utc)
        if row.expires_at.tzinfo is None
        else row.expires_at
    )
    if exp_at < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token expired.")

    user = db.query(User).filter(User.id == row.user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.hashed_password = hash_password(payload.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    row.used_at = now
    db.query(UserSession).filter(
        UserSession.user_id == user.id, UserSession.revoked_at.is_(None)
    ).update({"revoked_at": now})

    log_audit_event(
        db,
        user=user,
        action_type="password_reset_confirmed",
        resource_type="auth",
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    db.commit()
    return {"message": "Password updated successfully. Please sign in again."}


@router.post(
    "/change-password",
    summary="Change password for currently authenticated user",
)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Verify current password and update password hash."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    current_user.hashed_password = hash_password(payload.new_password)
    log_audit_event(
        db,
        user=current_user,
        action_type="password_changed",
        resource_type="auth",
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    db.commit()
    return {"message": "Password changed successfully."}


@router.get(
    "/sessions",
    response_model=list[SessionResponse],
    summary="List authenticated user's sessions",
)
def list_my_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SessionResponse]:
    """Return active and recent sessions for the current user."""
    rows = (
        db.query(UserSession)
        .filter(UserSession.user_id == current_user.id)
        .order_by(UserSession.created_at.desc())
        .limit(20)
        .all()
    )
    return [SessionResponse.model_validate(r) for r in rows]


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Revoke a specific session belonging to the current user",
)
def revoke_my_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    row = (
        db.query(UserSession)
        .filter(UserSession.id == session_id, UserSession.user_id == current_user.id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    row.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get authenticated user profile and granted permissions",
)
def read_current_user(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return profile details for the currently authenticated JWT bearer."""
    return _to_user_response(current_user)


@router.get(
    "/users",
    response_model=list[UserResponse],
    summary="List registered users (Admin / Super Admin)",
)
def list_users(
    current_user: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    """Admin-only endpoint listing user accounts scoped by organization (unless super_admin)."""
    query = db.query(User)
    if current_user.role != "super_admin":
        if current_user.organization_id is not None:
            query = query.filter(User.organization_id == current_user.organization_id)
        else:
            query = query.filter(User.organization_id.is_(None))
    users = query.order_by(User.id.asc()).all()
    return [_to_user_response(u) for u in users]
