from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_active_user, require_mfa_token, require_role
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.schemas.auth import (
    CitizenRegisterRequest,
    LoginRequest,
    LogoutResponse,
    OfficialAccountCreateRequest,
    TokenResponse,
    UserResponse,
    UserStatusUpdateRequest,
)
from app.schemas.admin_workspace import StepUpStatusResponse
from app.schemas.officer_auth import (
    AdminMFAResetRequest,
    AdminMFAResetResponse,
    MFACodeRequest,
    MFAConfirmResponse,
    MFAEnrollResponse,
    MFARecoveryCodeRequest,
    MFARecoveryRegenerateResponse,
    MFAVerifyResponse,
    SessionRevokeResponse,
    UserSessionItemResponse,
    UserSessionListResponse,
)
from app.services import audit_service, auth_service, mfa_service, session_service

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a Public Citizen account",
)
def register_citizen(
    payload: CitizenRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserResponse:
    """Public registration endpoint. Always assigns the Public Citizen role."""
    user = auth_service.register_citizen(db, payload, request=request)
    return auth_service.serialize_user(db, user)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate user and establish revocable session (or MFA challenge)",
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Validate credentials, return MFA challenge when required, or issue session + HttpOnly cookie."""
    token_resp = auth_service.authenticate_user(db, payload, request=request)
    if token_resp.mfa_status == "NONE" and token_resp.access_token:
        session_service.set_auth_cookies(response, token_resp.access_token)
    else:
        session_service.clear_auth_cookies(response)
    return token_resp


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Logout and revoke current server-side session",
)
def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """Revoke the current UserSession immediately and clear HttpOnly auth cookies."""
    current_jti = getattr(request.state, "auth_jti", None)
    revoked = False
    if current_jti:
        revoked = session_service.revoke_session_by_jti(
            db, jti=current_jti, reason="user_logout"
        )
    audit_service.record_security_event(
        db,
        event_type="LOGOUT",
        outcome="SUCCESS",
        actor_user_id=current_user.id,
        target_user_id=current_user.id,
        metadata={"session_revoked": revoked},
        request=request,
        commit=True,
    )
    session_service.clear_auth_cookies(response)
    return LogoutResponse(message="Logged out successfully. Session has been revoked.")


@router.post(
    "/logout-all",
    response_model=SessionRevokeResponse,
    summary="Revoke all active sessions for the current user",
)
def logout_all_sessions(
    request: Request,
    response: Response,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> SessionRevokeResponse:
    count = session_service.revoke_all_user_sessions(
        db, user=current_user, reason="user_logout_all"
    )
    audit_service.record_security_event(
        db,
        event_type="SESSION_REVOKED_ALL",
        outcome="SUCCESS",
        actor_user_id=current_user.id,
        target_user_id=current_user.id,
        metadata={"revoked_count": count},
        request=request,
        commit=True,
    )
    session_service.clear_auth_cookies(response)
    return SessionRevokeResponse(
        revoked=True,
        revoked_count=count,
        message=f"Revoked {count} active session(s).",
    )


@router.get(
    "/sessions",
    response_model=UserSessionListResponse,
    summary="List recent authentication sessions for the current user",
)
def list_my_sessions(
    request: Request,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> UserSessionListResponse:
    current_jti = getattr(request.state, "auth_jti", None)
    now = datetime.now(timezone.utc)
    sessions = session_service.list_user_sessions(db, current_user.id)
    items = [
        UserSessionItemResponse(
            id=s.id,
            jti_prefix=s.jti[:8],
            mfa_verified=s.mfa_verified,
            ip_address=s.ip_address,
            user_agent=s.user_agent,
            created_at=s.created_at,
            expires_at=s.expires_at,
            last_activity_at=s.last_activity_at,
            revoked_at=s.revoked_at,
            revocation_reason=s.revocation_reason,
            is_current=bool(current_jti and s.jti == current_jti),
            is_active=bool(s.revoked_at is None and s.expires_at > now),
        )
        for s in sessions
    ]
    return UserSessionListResponse(items=items, total=len(items))


@router.delete(
    "/sessions/{session_id}",
    response_model=SessionRevokeResponse,
    summary="Revoke a specific session (owner or admin)",
)
def revoke_specific_session(
    session_id: int,
    request: Request,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> SessionRevokeResponse:
    session = session_service.revoke_session_by_id(
        db, session_id=session_id, acting_user=current_user, reason="manual_session_revocation"
    )
    audit_service.record_security_event(
        db,
        event_type="SESSION_REVOKED",
        outcome="SUCCESS",
        actor_user_id=current_user.id,
        target_user_id=session.user_id,
        metadata={"session_id": session.id},
        request=request,
        commit=True,
    )
    return SessionRevokeResponse(revoked=True, revoked_count=1, message="Session revoked.")


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current authenticated user profile",
)
def read_current_user(
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Return the authenticated user's profile and server-verified role/MFA metadata."""
    return auth_service.serialize_user(db, current_user)


# ---- TOTP MFA Endpoints ----


@router.post(
    "/mfa/enroll",
    response_model=MFAEnrollResponse,
    summary="Start RFC 6238 TOTP MFA enrollment for approved officers",
)
def start_mfa_enrollment(
    request: Request,
    pending_user: User = Depends(require_mfa_token(allowed_types=("mfa_setup",))),
    db: Session = Depends(get_db),
) -> MFAEnrollResponse:
    data = mfa_service.start_enrollment(db, user=pending_user, request=request)
    return MFAEnrollResponse(**data)


@router.post(
    "/mfa/confirm",
    response_model=MFAConfirmResponse,
    summary="Confirm TOTP enrollment, issue one-time recovery codes, and establish MFA-verified session",
)
def confirm_mfa_enrollment(
    payload: MFACodeRequest,
    request: Request,
    response: Response,
    pending_user: User = Depends(require_mfa_token(allowed_types=("mfa_setup",))),
    db: Session = Depends(get_db),
) -> MFAConfirmResponse:
    access_token, recovery_codes = mfa_service.confirm_enrollment(
        db, user=pending_user, totp_code=payload.code, request=request
    )
    session_service.set_auth_cookies(response, access_token)
    return MFAConfirmResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        mfa_enabled=True,
        recovery_codes=recovery_codes,
        user=auth_service.serialize_user(db, pending_user),
    )


@router.post(
    "/mfa/verify",
    response_model=MFAVerifyResponse,
    summary="Verify 6-digit TOTP code for MFA login challenge",
)
def verify_mfa_challenge(
    payload: MFACodeRequest,
    request: Request,
    response: Response,
    pending_user: User = Depends(require_mfa_token(allowed_types=("mfa_challenge",))),
    db: Session = Depends(get_db),
) -> MFAVerifyResponse:
    access_token = mfa_service.verify_totp_challenge(
        db, user=pending_user, totp_code=payload.code, request=request
    )
    session_service.set_auth_cookies(response, access_token)
    return MFAVerifyResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        mfa_verified=True,
        user=auth_service.serialize_user(db, pending_user),
    )


@router.post(
    "/mfa/recovery",
    response_model=MFAVerifyResponse,
    summary="Complete MFA login challenge using a single-use recovery code",
)
def verify_mfa_recovery(
    payload: MFARecoveryCodeRequest,
    request: Request,
    response: Response,
    pending_user: User = Depends(require_mfa_token(allowed_types=("mfa_challenge",))),
    db: Session = Depends(get_db),
) -> MFAVerifyResponse:
    access_token, remaining = mfa_service.verify_recovery_code_challenge(
        db, user=pending_user, recovery_code=payload.recovery_code, request=request
    )
    session_service.set_auth_cookies(response, access_token)
    return MFAVerifyResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        mfa_verified=True,
        remaining_recovery_codes=remaining,
        user=auth_service.serialize_user(db, pending_user),
    )


@router.post(
    "/mfa/recovery-codes/regenerate",
    response_model=MFARecoveryRegenerateResponse,
    summary="Regenerate MFA recovery codes (requires active session and fresh TOTP verification)",
)
def regenerate_mfa_recovery_codes(
    payload: MFACodeRequest,
    request: Request,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> MFARecoveryRegenerateResponse:
    codes = mfa_service.regenerate_recovery_codes(
        db, user=current_user, totp_code=payload.code, request=request
    )
    return MFARecoveryRegenerateResponse(recovery_codes=codes)


@router.post(
    "/mfa/step-up",
    response_model=StepUpStatusResponse,
    summary="Perform fresh TOTP step-up verification for sensitive admin actions",
)
def verify_mfa_step_up(
    payload: MFACodeRequest,
    request: Request,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> StepUpStatusResponse:
    verified_at = mfa_service.verify_step_up_challenge(
        db,
        user=current_user,
        session_jti=getattr(request.state, "auth_jti", None),
        totp_code=payload.code,
        request=request,
    )
    return StepUpStatusResponse(
        step_up_verified=True,
        verified_at=verified_at,
        expires_at=verified_at + timedelta(minutes=settings.STEP_UP_WINDOW_MINUTES),
        window_minutes=settings.STEP_UP_WINDOW_MINUTES,
    )


@router.get(
    "/mfa/step-up/status",
    response_model=StepUpStatusResponse,
    summary="Check whether the current admin session has an active step-up verification window",
)
def get_mfa_step_up_status(
    request: Request,
    _current_user: User = Depends(require_role(UserRole.ADMIN)),
) -> StepUpStatusResponse:
    step_up_at = getattr(request.state, "step_up_verified_at", None)
    now = datetime.now(timezone.utc)
    window = timedelta(minutes=settings.STEP_UP_WINDOW_MINUTES)
    active = bool(step_up_at is not None and (now - step_up_at) <= window)
    return StepUpStatusResponse(
        step_up_verified=active,
        verified_at=step_up_at if active else None,
        expires_at=(step_up_at + window) if active else None,
        window_minutes=settings.STEP_UP_WINDOW_MINUTES,
    )


@router.post(
    "/admin/users/{user_id}/mfa/reset",
    response_model=AdminMFAResetResponse,
    summary="Reset a user's MFA configuration and revoke active sessions (Admin only)",
)
def admin_reset_user_mfa(
    user_id: int,
    payload: AdminMFAResetRequest,
    request: Request,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminMFAResetResponse:
    target_user = user_repository.get_by_id(db, user_id)
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")
    result = mfa_service.admin_reset_user_mfa(
        db,
        target_user=target_user,
        acting_admin=admin_user,
        reason=payload.reason,
        request=request,
    )
    return AdminMFAResetResponse(**result)


# ---- Existing Admin User Management Endpoints ----


@router.post(
    "/official-accounts",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Provision a Government Official account (Admin only)",
)
def create_official_account(
    payload: OfficialAccountCreateRequest,
    request: Request,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Allow an authorized Administrator to provision a Government Official account."""
    user = auth_service.provision_official_account(
        db, payload, acting_admin=admin_user, request=request
    )
    return auth_service.serialize_user(db, user)


@router.get(
    "/users",
    response_model=List[UserResponse],
    summary="List user accounts (Admin only)",
)
def list_users(
    skip: int = 0,
    limit: int = 100,
    _admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[UserResponse]:
    """Allow an authorized Administrator to view user accounts."""
    users = user_repository.list_users(db, skip=skip, limit=min(limit, 200))
    return [auth_service.serialize_user(db, user) for user in users]


@router.patch(
    "/users/{user_id}/status",
    response_model=UserResponse,
    summary="Activate or deactivate a user account (Admin only)",
)
def update_user_status(
    user_id: int,
    payload: UserStatusUpdateRequest,
    request: Request,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Allow an authorized Administrator to activate, deactivate, or verify an account."""
    user = auth_service.update_user_account_status(
        db,
        target_user_id=user_id,
        acting_admin=admin_user,
        payload=payload,
        request=request,
    )
    return auth_service.serialize_user(db, user)
