from typing import Optional

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_mfa_token, hash_password, verify_password
from app.models.officer_auth import OfficerApplicationStatus, UserMFA
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.schemas.auth import (
    CitizenRegisterRequest,
    LoginRequest,
    OfficialAccountCreateRequest,
    TokenResponse,
    UserResponse,
    UserStatusUpdateRequest,
)
from app.services import audit_service, session_service


def serialize_user(db: Session, user: User) -> UserResponse:
    mfa = (
        db.scalar(select(UserMFA).where(UserMFA.user_id == user.id))
        if isinstance(db, Session)
        else None
    )
    base = UserResponse.model_validate(user)
    return base.model_copy(update={"mfa_enabled": bool(mfa and mfa.is_enabled)})


def register_citizen(
    db: Session,
    payload: CitizenRegisterRequest,
    *,
    request: Optional[Request] = None,
) -> User:
    """Register a new Public Citizen account. Role is enforced server-side."""
    existing = user_repository.get_by_email(db, payload.email)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    hashed = hash_password(payload.password)
    user = user_repository.create_user(
        db,
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hashed,
        role=UserRole.CITIZEN,
        is_active=True,
        is_verified=False,
    )
    audit_service.record_security_event(
        db,
        event_type="CITIZEN_REGISTERED",
        outcome="SUCCESS",
        actor_user_id=user.id,
        target_user_id=user.id,
        request=request,
        commit=True,
    )
    return user


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    *,
    request: Optional[Request] = None,
) -> TokenResponse:
    """Authenticate user credentials, enforce officer MFA workflow, and persist a revocable session."""
    user = user_repository.get_by_email(db, payload.email)
    if user is None or not verify_password(payload.password, user.hashed_password):
        audit_service.record_security_event(
            db,
            event_type="LOGIN_FAILURE",
            outcome="FAILURE",
            actor_user_id=user.id if user else None,
            target_user_id=user.id if user else None,
            reason="Invalid email or password.",
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        reason = (
            "Government Officer account is suspended."
            if user.officer_status == OfficerApplicationStatus.SUSPENDED.value
            else "User account is deactivated."
        )
        audit_service.record_security_event(
            db,
            event_type="LOGIN_FAILURE",
            outcome="DENIED",
            actor_user_id=user.id,
            target_user_id=user.id,
            reason=reason,
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=reason,
        )

    mfa = (
        db.scalar(select(UserMFA).where(UserMFA.user_id == user.id))
        if isinstance(db, Session)
        else None
    )
    mfa_enabled = bool(mfa and mfa.is_enabled)
    needs_mfa_step = bool(
        (user.role in (UserRole.OFFICIAL.value, UserRole.ADMIN.value) and user.mfa_required)
        or mfa_enabled
    )

    if needs_mfa_step:
        try:
            if not mfa_enabled:
                mfa_token = create_mfa_token(
                    subject=user.id, role=user.role, purpose="mfa_setup"
                )
                mfa_status = "ENROLLMENT_REQUIRED"
                ttl = settings.MFA_SETUP_EXPIRE_MINUTES * 60
                event_name = "LOGIN_MFA_ENROLLMENT_REQUIRED"
            else:
                mfa_token = create_mfa_token(
                    subject=user.id, role=user.role, purpose="mfa_challenge"
                )
                mfa_status = "CHALLENGE_REQUIRED"
                ttl = settings.MFA_CHALLENGE_EXPIRE_MINUTES * 60
                event_name = "LOGIN_MFA_CHALLENGE_REQUIRED"
        except RuntimeError:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Authentication service is not configured.",
            )

        audit_service.record_security_event(
            db,
            event_type=event_name,
            outcome="SUCCESS",
            actor_user_id=user.id,
            target_user_id=user.id,
            request=request,
            commit=True,
        )
        return TokenResponse(
            access_token="",
            token_type="bearer",
            expires_in=ttl,
            mfa_status=mfa_status,
            mfa_token=mfa_token,
            user=serialize_user(db, user),
        )

    user = user_repository.update_last_login(db, user)
    try:
        _, token = session_service.create_session_and_token(
            db, user=user, mfa_verified=False, request=request
        )
    except RuntimeError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service is not configured.",
        )

    audit_service.record_security_event(
        db,
        event_type="LOGIN_SUCCESS",
        outcome="SUCCESS",
        actor_user_id=user.id,
        target_user_id=user.id,
        metadata={"role": user.role},
        request=request,
    )
    if isinstance(db, Session):
        db.commit()

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        mfa_status="NONE",
        mfa_token=None,
        user=serialize_user(db, user),
    )


def provision_official_account(
    db: Session,
    payload: OfficialAccountCreateRequest,
    *,
    acting_admin: Optional[User] = None,
    request: Optional[Request] = None,
) -> User:
    """Create a Government Official account (Administrator-only)."""
    existing = user_repository.get_by_email(db, payload.email)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    hashed = hash_password(payload.password)
    user = user_repository.create_user(
        db,
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hashed,
        role=UserRole.OFFICIAL,
        is_active=payload.is_active,
        is_verified=payload.is_verified,
    )
    audit_service.record_security_event(
        db,
        event_type="OFFICIAL_ACCOUNT_PROVISIONED",
        outcome="SUCCESS",
        actor_user_id=acting_admin.id if acting_admin else None,
        target_user_id=user.id,
        request=request,
        commit=True,
    )
    return user


def update_user_account_status(
    db: Session,
    *,
    target_user_id: int,
    acting_admin: User,
    payload: UserStatusUpdateRequest,
    request: Optional[Request] = None,
) -> User:
    """Activate, deactivate, or verify a user account (Administrator-only)."""
    target_user = user_repository.get_by_id(db, target_user_id)
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User account not found.",
        )

    if target_user.id == acting_admin.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own active account.",
        )

    updated = user_repository.update_status(
        db,
        target_user,
        is_active=payload.is_active,
        is_verified=payload.is_verified,
    )
    revoked_sessions = 0
    if not payload.is_active:
        revoked_sessions = session_service.revoke_all_user_sessions(
            db, user=updated, reason="admin_account_deactivated"
        )

    audit_service.record_security_event(
        db,
        event_type="ACCOUNT_STATUS_UPDATED",
        outcome="SUCCESS",
        actor_user_id=acting_admin.id,
        target_user_id=updated.id,
        metadata={
            "is_active": updated.is_active,
            "is_verified": updated.is_verified,
            "revoked_sessions": revoked_sessions,
        },
        request=request,
        commit=True,
    )
    return updated
