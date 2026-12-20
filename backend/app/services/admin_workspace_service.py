"""Administrator Workspace overview metrics, user management, and session administration."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.officer_auth import (
    AdminInvitation,
    AdminInvitationStatus,
    OfficerApplication,
    OfficerApplicationStatus,
    SecurityAuditLog,
    UserMFA,
    UserSession,
)
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.schemas.admin_workspace import (
    AdminOverviewResponse,
    AdminSessionItemResponse,
    AdminSessionListResponse,
    AdminUserDetailResponse,
    AdminUserListItemResponse,
    AdminUserListResponse,
)
from app.schemas.officer_auth import SecurityAuditLogResponse
from app.services import audit_service, officer_application_service, session_service

PERMANENT_ADMIN_ID = 1


def get_overview(db: Session) -> AdminOverviewResponse:
    """Compute real PostgreSQL metrics and recent activity for /admin/overview."""
    now = datetime.now(timezone.utc)
    since_24h = now - timedelta(hours=24)

    app_counts_raw = db.execute(
        select(OfficerApplication.status, func.count())
        .group_by(OfficerApplication.status)
    ).all()
    app_counts = {str(st): int(cnt) for st, cnt in app_counts_raw}

    active_invitations = int(
        db.scalar(
            select(func.count())
            .select_from(AdminInvitation)
            .where(
                AdminInvitation.status == AdminInvitationStatus.PENDING.value,
                AdminInvitation.expires_at > now,
            )
        )
        or 0
    )

    active_sessions = int(
        db.scalar(
            select(func.count())
            .select_from(UserSession)
            .where(UserSession.revoked_at.is_(None), UserSession.expires_at > now)
        )
        or 0
    )

    total_users = int(db.scalar(select(func.count()).select_from(User)) or 0)

    auth_failures_24h = int(
        db.scalar(
            select(func.count())
            .select_from(SecurityAuditLog)
            .where(
                SecurityAuditLog.created_at >= since_24h,
                SecurityAuditLog.outcome.in_(("FAILURE", "DENIED")),
            )
        )
        or 0
    )

    mfa_events_24h = int(
        db.scalar(
            select(func.count())
            .select_from(SecurityAuditLog)
            .where(
                SecurityAuditLog.created_at >= since_24h,
                SecurityAuditLog.event_type.ilike("%MFA%"),
            )
        )
        or 0
    )

    session_revocations_24h = int(
        db.scalar(
            select(func.count())
            .select_from(SecurityAuditLog)
            .where(
                SecurityAuditLog.created_at >= since_24h,
                SecurityAuditLog.event_type.ilike("%REVOK%"),
            )
        )
        or 0
    )

    recent_apps = officer_application_service.list_applications_admin(
        db, status_filter=None, page=1, page_size=5
    ).items

    recent_events = list(
        db.scalars(
            select(SecurityAuditLog)
            .order_by(SecurityAuditLog.created_at.desc())
            .limit(10)
        ).all()
    )

    return AdminOverviewResponse(
        pending_applications=app_counts.get(OfficerApplicationStatus.PENDING_APPROVAL.value, 0),
        under_review_applications=app_counts.get(OfficerApplicationStatus.UNDER_REVIEW.value, 0),
        additional_info_applications=app_counts.get(
            OfficerApplicationStatus.ADDITIONAL_INFORMATION_REQUIRED.value, 0
        ),
        approved_officers=app_counts.get(OfficerApplicationStatus.APPROVED.value, 0),
        rejected_applications=app_counts.get(OfficerApplicationStatus.REJECTED.value, 0),
        suspended_officers=app_counts.get(OfficerApplicationStatus.SUSPENDED.value, 0),
        active_admin_invitations=active_invitations,
        active_sessions=active_sessions,
        total_users=total_users,
        auth_failures_24h=auth_failures_24h,
        mfa_events_24h=mfa_events_24h,
        session_revocations_24h=session_revocations_24h,
        recent_applications=recent_apps,
        recent_security_events=[SecurityAuditLogResponse.model_validate(e) for e in recent_events],
    )


def _serialize_admin_user_item(
    user: User,
    *,
    mfa_enabled: bool,
    active_sessions_count: int,
) -> AdminUserListItemResponse:
    return AdminUserListItemResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        is_verified=user.is_verified,
        officer_status=user.officer_status,
        mfa_required=bool(user.mfa_required),
        mfa_enabled=mfa_enabled,
        jurisdiction_state=user.jurisdiction_state,
        jurisdiction_district=user.jurisdiction_district,
        is_permanent_admin=(user.id == PERMANENT_ADMIN_ID and user.role == UserRole.ADMIN.value),
        active_sessions_count=active_sessions_count,
        created_at=user.created_at,
        last_login=user.last_login,
    )


def list_users_admin(
    db: Session,
    *,
    search: Optional[str] = None,
    role: Optional[str] = None,
    is_active: Optional[bool] = None,
    officer_status: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> AdminUserListResponse:
    now = datetime.now(timezone.utc)
    conditions = []
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(or_(User.full_name.ilike(pattern), User.email.ilike(pattern)))
    if role and role.strip():
        conditions.append(User.role == role.strip().lower())
    if is_active is not None:
        conditions.append(User.is_active.is_(is_active))
    if officer_status and officer_status.strip():
        conditions.append(User.officer_status == officer_status.strip().upper())

    total = int(db.scalar(select(func.count()).select_from(User).where(*conditions)) or 0)
    users = list(
        db.scalars(
            select(User)
            .where(*conditions)
            .order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )

    user_ids = [u.id for u in users]
    mfa_map: dict[int, bool] = {}
    session_counts: dict[int, int] = {}
    if user_ids:
        for uid, enabled in db.execute(
            select(UserMFA.user_id, UserMFA.is_enabled).where(UserMFA.user_id.in_(user_ids))
        ).all():
            mfa_map[uid] = bool(enabled)

        for uid, cnt in db.execute(
            select(UserSession.user_id, func.count())
            .where(
                UserSession.user_id.in_(user_ids),
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
            .group_by(UserSession.user_id)
        ).all():
            session_counts[uid] = int(cnt)

    items = [
        _serialize_admin_user_item(
            u,
            mfa_enabled=mfa_map.get(u.id, False),
            active_sessions_count=session_counts.get(u.id, 0),
        )
        for u in users
    ]
    return AdminUserListResponse(items=items, total=total, page=page, page_size=page_size)


def get_user_detail_admin(db: Session, *, user_id: int) -> AdminUserDetailResponse:
    now = datetime.now(timezone.utc)
    user = user_repository.get_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    mfa = db.scalar(select(UserMFA).where(UserMFA.user_id == user.id))
    active_sess = int(
        db.scalar(
            select(func.count())
            .select_from(UserSession)
            .where(
                UserSession.user_id == user.id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
        )
        or 0
    )

    latest_app = db.scalar(
        select(OfficerApplication)
        .where(OfficerApplication.user_id == user.id)
        .order_by(OfficerApplication.submitted_at.desc())
    )
    app_resp = (
        officer_application_service.get_application_admin(db, application_id=latest_app.id)
        if latest_app is not None
        else None
    )

    audit_rows = list(
        db.scalars(
            select(SecurityAuditLog)
            .where(
                or_(
                    SecurityAuditLog.actor_user_id == user.id,
                    SecurityAuditLog.target_user_id == user.id,
                )
            )
            .order_by(SecurityAuditLog.created_at.desc())
            .limit(15)
        ).all()
    )

    base = _serialize_admin_user_item(
        user,
        mfa_enabled=bool(mfa and mfa.is_enabled),
        active_sessions_count=active_sess,
    )
    return AdminUserDetailResponse(
        **base.model_dump(),
        updated_at=user.updated_at,
        latest_officer_application=app_resp,
        recent_audit_events=[SecurityAuditLogResponse.model_validate(a) for a in audit_rows],
    )


def update_user_status_admin(
    db: Session,
    *,
    target_user_id: int,
    acting_admin: User,
    is_active: bool,
    reason: str,
    request: Optional[Request] = None,
) -> AdminUserListItemResponse:
    """Safely activate/deactivate a user account with permanent-admin and last-admin safeguards."""
    target = user_repository.get_by_id(db, target_user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    if not is_active:
        if target.id == acting_admin.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrators cannot deactivate their own active account.",
            )
        if target.id == PERMANENT_ADMIN_ID and target.role == UserRole.ADMIN.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="The permanent Day-0 Administrator account cannot be deactivated.",
            )
        if target.role == UserRole.ADMIN.value:
            other_active_admins = int(
                db.scalar(
                    select(func.count())
                    .select_from(User)
                    .where(
                        User.role == UserRole.ADMIN.value,
                        User.is_active.is_(True),
                        User.id != target.id,
                    )
                )
                or 0
            )
            if other_active_admins < 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot deactivate the last remaining active administrator account.",
                )

    target.is_active = is_active
    revoked_count = 0
    if not is_active:
        revoked_count = session_service.revoke_all_user_sessions(
            db, user=target, reason="admin_user_deactivated"
        )

    audit_service.record_security_event(
        db,
        event_type="ADMIN_USER_STATUS_CHANGED",
        outcome="SUCCESS",
        actor_user_id=acting_admin.id,
        target_user_id=target.id,
        reason=reason,
        metadata={"is_active": is_active, "revoked_sessions": revoked_count},
        request=request,
    )
    db.commit()
    db.refresh(target)

    mfa = db.scalar(select(UserMFA).where(UserMFA.user_id == target.id))
    return _serialize_admin_user_item(
        target,
        mfa_enabled=bool(mfa and mfa.is_enabled),
        active_sessions_count=0 if not is_active else 0,
    )


def revoke_user_sessions_admin(
    db: Session,
    *,
    target_user_id: int,
    acting_admin: User,
    reason: str,
    request: Optional[Request] = None,
) -> int:
    target = user_repository.get_by_id(db, target_user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    count = session_service.revoke_all_user_sessions(
        db, user=target, reason="admin_revoked_user_sessions"
    )
    audit_service.record_security_event(
        db,
        event_type="ADMIN_USER_SESSIONS_REVOKED",
        outcome="SUCCESS",
        actor_user_id=acting_admin.id,
        target_user_id=target.id,
        reason=reason,
        metadata={"revoked_count": count},
        request=request,
    )
    db.commit()
    return count


def list_sessions_admin(
    db: Session,
    *,
    active_only: bool = False,
    user_id: Optional[int] = None,
    current_jti: Optional[str] = None,
    page: int = 1,
    page_size: int = 25,
) -> AdminSessionListResponse:
    now = datetime.now(timezone.utc)
    conditions = []
    if active_only:
        conditions.append(UserSession.revoked_at.is_(None))
        conditions.append(UserSession.expires_at > now)
    if user_id is not None:
        conditions.append(UserSession.user_id == user_id)

    total = int(db.scalar(select(func.count()).select_from(UserSession).where(*conditions)) or 0)
    rows = list(
        db.execute(
            select(UserSession, User)
            .join(User, User.id == UserSession.user_id)
            .where(*conditions)
            .order_by(UserSession.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    items = [
        AdminSessionItemResponse(
            id=sess.id,
            user_id=user.id,
            user_email=user.email,
            user_full_name=user.full_name,
            user_role=user.role,
            mfa_verified=sess.mfa_verified,
            step_up_verified_at=sess.step_up_verified_at,
            ip_address=sess.ip_address,
            user_agent=sess.user_agent,
            created_at=sess.created_at,
            expires_at=sess.expires_at,
            last_activity_at=sess.last_activity_at,
            revoked_at=sess.revoked_at,
            revocation_reason=sess.revocation_reason,
            is_current=bool(current_jti and sess.jti == current_jti),
            is_active=bool(sess.revoked_at is None and sess.expires_at > now),
        )
        for sess, user in rows
    ]
    return AdminSessionListResponse(items=items, total=total, page=page, page_size=page_size)


def revoke_session_admin(
    db: Session,
    *,
    session_id: int,
    acting_admin: User,
    reason: str,
    request: Optional[Request] = None,
) -> UserSession:
    session = session_service.revoke_session_by_id(
        db, session_id=session_id, acting_user=acting_admin, reason="admin_session_revoked"
    )
    audit_service.record_security_event(
        db,
        event_type="ADMIN_SESSION_REVOKED",
        outcome="SUCCESS",
        actor_user_id=acting_admin.id,
        target_user_id=session.user_id,
        reason=reason,
        metadata={"session_id": session.id},
        request=request,
    )
    db.commit()
    return session
