from datetime import datetime, timedelta, timezone
import hmac
from typing import Callable, Optional, Tuple

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_access_token, decode_mfa_token
from app.models.officer_auth import OfficerApplicationStatus, UserMFA, UserSession
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.services import audit_service
from app.services.session_service import (
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    SESSION_COOKIE_NAME,
)

bearer_scheme = HTTPBearer(auto_error=False)
_MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _extract_raw_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials],
) -> Tuple[Optional[str], bool]:
    """Return (token, authenticated_via_cookie). Prefers Authorization: Bearer if present."""
    if credentials is not None and credentials.scheme.lower() == "bearer":
        return credentials.credentials, False
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token, True
    return None, False


def _enforce_csrf_if_cookie_auth(request: Request, via_cookie: bool) -> None:
    if not via_cookie or request.method.upper() not in _MUTATING_METHODS:
        return
    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME) or ""
    csrf_header = request.headers.get(CSRF_HEADER_NAME) or ""
    if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed for cookie-authenticated request.",
        )


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate current user from Bearer JWT or HttpOnly session cookie, verifying session revocation."""
    raw_token, via_cookie = _extract_raw_token(request, credentials)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    _enforce_csrf_if_cookie_auth(request, via_cookie)

    try:
        payload = decode_access_token(raw_token)
        user_id = int(payload["sub"])
        iat_ts = int(payload.get("iat", 0))
    except (jwt.InvalidTokenError, KeyError, ValueError, RuntimeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = user_repository.get_by_id(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated.",
        )

    # Reject tokens issued prior to a global session invalidation (suspension, logout-all, MFA reset)
    if user.sessions_invalidated_before is not None:
        invalidated_ts = int(user.sessions_invalidated_before.timestamp())
        if iat_ts < invalidated_ts:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has been invalidated. Please sign in again.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    now = datetime.now(timezone.utc)
    token_jti = payload.get("jti")
    mfa_verified = bool(payload.get("mfa", False))
    step_up_verified_at: Optional[datetime] = None

    if token_jti and isinstance(db, Session):
        session = db.scalar(
            select(UserSession).where(
                UserSession.jti == str(token_jti),
                UserSession.user_id == user.id,
            )
        )
        if session is None or session.revoked_at is not None or session.expires_at <= now:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session is expired or has been revoked.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        mfa_verified = bool(session.mfa_verified)
        step_up_verified_at = session.step_up_verified_at
        # Throttled last_activity_at update (>60s) to avoid unnecessary write amplification
        if (now - session.last_activity_at).total_seconds() > 60:
            session.last_activity_at = now
            db.commit()

    request.state.auth_jti = str(token_jti) if token_jti else None
    request.state.mfa_verified = mfa_verified
    request.state.step_up_verified_at = step_up_verified_at
    request.state.auth_via_cookie = via_cookie
    return user


def require_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated user account is active."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated.",
        )
    return current_user


def require_role(*allowed_roles: UserRole) -> Callable[[User], User]:
    """Dependency factory enforcing server-verified RBAC, officer approval, and MFA completion."""

    def role_checker(
        request: Request,
        current_user: User = Depends(require_active_user),
        db: Session = Depends(get_db),
    ) -> User:
        try:
            user_role = UserRole(current_user.role)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions.",
            )

        if user_role not in allowed_roles:
            audit_service.record_security_event(
                db,
                event_type="UNAUTHORIZED_PRIVILEGED_ACCESS",
                outcome="DENIED",
                actor_user_id=current_user.id,
                reason=f"Role '{current_user.role}' not authorized for {request.url.path}",
                metadata={"path": request.url.path, "method": request.method},
                request=request,
                commit=True,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this resource.",
            )

        # Multi-condition Government Officer & Administrator verification & MFA enforcement
        is_privileged_route = UserRole.CITIZEN not in allowed_roles
        if user_role in (UserRole.OFFICIAL, UserRole.ADMIN) and is_privileged_route:
            if (
                user_role == UserRole.OFFICIAL
                and current_user.officer_status is not None
                and current_user.officer_status != OfficerApplicationStatus.APPROVED.value
            ):
                audit_service.record_security_event(
                    db,
                    event_type="UNAUTHORIZED_PRIVILEGED_ACCESS",
                    outcome="DENIED",
                    actor_user_id=current_user.id,
                    reason=f"Officer status '{current_user.officer_status}' is not approved.",
                    metadata={"path": request.url.path, "officer_status": current_user.officer_status},
                    request=request,
                    commit=True,
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Government Officer approval is required to access this resource.",
                )

            mfa_record = (
                db.scalar(select(UserMFA).where(UserMFA.user_id == current_user.id))
                if isinstance(db, Session)
                else None
            )
            requires_mfa = bool(current_user.mfa_required or (mfa_record and mfa_record.is_enabled))
            session_mfa_ok = bool(getattr(request.state, "mfa_verified", False))
            if requires_mfa and (mfa_record is None or not mfa_record.is_enabled or not session_mfa_ok):
                role_label = "Administrator" if user_role == UserRole.ADMIN else "Government Officer"
                audit_service.record_security_event(
                    db,
                    event_type="UNAUTHORIZED_PRIVILEGED_ACCESS",
                    outcome="DENIED",
                    actor_user_id=current_user.id,
                    reason=f"{role_label} multi-factor authentication verification required.",
                    metadata={"path": request.url.path, "role": user_role.value},
                    request=request,
                    commit=True,
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"{role_label} multi-factor authentication is required before accessing privileged endpoints.",
                )

        return current_user

    return role_checker


def require_admin_step_up(
    request: Request,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> User:
    """Enforce recent server-verified MFA step-up authentication for high-impact admin actions."""
    step_up_at: Optional[datetime] = getattr(request.state, "step_up_verified_at", None)
    now = datetime.now(timezone.utc)
    window = timedelta(minutes=settings.STEP_UP_WINDOW_MINUTES)

    if step_up_at is None or (now - step_up_at) > window:
        audit_service.record_security_event(
            db,
            event_type="ADMIN_STEP_UP_REQUIRED",
            outcome="DENIED",
            actor_user_id=admin_user.id,
            reason="Sensitive admin action blocked pending recent MFA step-up verification.",
            metadata={"path": request.url.path, "method": request.method},
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Recent MFA step-up verification is required for this sensitive administrative action.",
            headers={"X-Step-Up-Required": "true"},
        )
    return admin_user


def require_mfa_token(
    allowed_types: Tuple[str, ...] = ("mfa_setup", "mfa_challenge"),
) -> Callable:
    """Authenticate a short-lived MFA setup/challenge token (or active full session if allowed)."""

    def checker(
        credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
        db: Session = Depends(get_db),
    ) -> User:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="MFA authorization token is required.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        try:
            payload = decode_mfa_token(credentials.credentials, allowed_types=allowed_types)
            user_id = int(payload["sub"])
        except (jwt.InvalidTokenError, KeyError, ValueError, RuntimeError):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired MFA verification token. Please sign in again.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        user = user_repository.get_by_id(db, user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials.",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is deactivated.",
            )
        return user

    return checker
