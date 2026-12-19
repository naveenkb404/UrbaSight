"""Server-managed authentication session persistence, revocation, and HttpOnly cookie helpers."""

from datetime import datetime, timedelta, timezone
import secrets
from typing import List, Optional, Tuple
from uuid import uuid4

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token
from app.models.officer_auth import UserSession
from app.models.user import User
from app.services.audit_service import extract_request_context

SESSION_COOKIE_NAME = "urbasight_session"
CSRF_COOKIE_NAME = "urbasight_csrf"
CSRF_HEADER_NAME = "x-csrf-token"


def create_session_and_token(
    db: Session,
    *,
    user: User,
    mfa_verified: bool = False,
    request: Optional[Request] = None,
    expires_delta: Optional[timedelta] = None,
) -> Tuple[UserSession, str]:
    """Persist a revocable UserSession and issue a signed JWT bound to its jti."""
    now = datetime.now(timezone.utc)
    delta = (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    expires_at = now + delta
    jti = uuid4().hex
    ip_address, user_agent, _ = extract_request_context(request)

    session = UserSession(
        jti=jti,
        user_id=user.id,
        mfa_verified=bool(mfa_verified),
        ip_address=ip_address,
        user_agent=user_agent,
        expires_at=expires_at,
        last_activity_at=now,
        step_up_verified_at=(now if mfa_verified else None),
    )
    if not isinstance(db, Session):
        token = create_access_token(
            subject=user.id,
            role=user.role,
            expires_delta=delta,
            jti=None,
            mfa_verified=mfa_verified,
        )
        return session, token

    db.add(session)
    db.flush()

    token = create_access_token(
        subject=user.id,
        role=user.role,
        expires_delta=delta,
        jti=jti,
        mfa_verified=mfa_verified,
    )
    return session, token


def set_auth_cookies(response: Response, access_token: str) -> str:
    """Attach HttpOnly session cookie and double-submit CSRF cookie."""
    secure = bool(settings.COOKIE_SECURE or settings.is_production)
    samesite = settings.COOKIE_SAMESITE.lower()
    if samesite not in ("lax", "strict", "none"):
        samesite = "lax"
    max_age = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    csrf_token = secrets.token_urlsafe(24)

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=access_token,
        max_age=max_age,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=secure,
        samesite=samesite,
        path="/",
    )
    return csrf_token


def clear_auth_cookies(response: Response) -> None:
    """Clear HttpOnly session and CSRF cookies on logout or session termination."""
    secure = bool(settings.COOKIE_SECURE or settings.is_production)
    samesite = settings.COOKIE_SAMESITE.lower()
    if samesite not in ("lax", "strict", "none"):
        samesite = "lax"
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=secure,
        samesite=samesite,
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path="/",
        httponly=False,
        secure=secure,
        samesite=samesite,
    )


def get_session_by_jti(db: Session, jti: str) -> Optional[UserSession]:
    return db.scalar(select(UserSession).where(UserSession.jti == jti))


def revoke_session_by_jti(
    db: Session,
    *,
    jti: str,
    reason: str = "user_logout",
) -> bool:
    if not isinstance(db, Session):
        return False
    session = get_session_by_jti(db, jti)
    if session is None or session.revoked_at is not None:
        return False
    session.revoked_at = datetime.now(timezone.utc)
    session.revocation_reason = reason[:120]
    db.flush()
    return True


def revoke_all_user_sessions(
    db: Session,
    *,
    user: User,
    reason: str = "sessions_revoked",
) -> int:
    """Revoke every active session for a user and advance sessions_invalidated_before."""
    now = datetime.now(timezone.utc)
    if not isinstance(db, Session):
        user.sessions_invalidated_before = now
        return 0
    active_sessions = list(
        db.scalars(
            select(UserSession).where(
                UserSession.user_id == user.id,
                UserSession.revoked_at.is_(None),
            )
        ).all()
    )
    for sess in active_sessions:
        sess.revoked_at = now
        sess.revocation_reason = reason[:120]
    user.sessions_invalidated_before = now
    db.flush()
    return len(active_sessions)


def list_user_sessions(db: Session, user_id: int) -> List[UserSession]:
    return list(
        db.scalars(
            select(UserSession)
            .where(UserSession.user_id == user_id)
            .order_by(UserSession.created_at.desc())
            .limit(50)
        ).all()
    )


def revoke_session_by_id(
    db: Session,
    *,
    session_id: int,
    acting_user: User,
    reason: str = "manual_revocation",
) -> UserSession:
    session = db.scalar(select(UserSession).where(UserSession.id == session_id))
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found.",
        )
    if session.user_id != acting_user.id and acting_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to revoke this session.",
        )
    if session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        session.revocation_reason = reason[:120]
        db.flush()
    return session
