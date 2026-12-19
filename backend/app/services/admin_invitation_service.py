"""Secure single-use, SHA-256-hashed, recipient-bound Administrator Invitation service."""

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Optional

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_mfa_token, hash_password
from app.models.officer_auth import AdminInvitation, AdminInvitationStatus
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.schemas.admin_workspace import (
    AdminInvitationAcceptRequest,
    AdminInvitationAcceptResponse,
    AdminInvitationCreateRequest,
    AdminInvitationCreateResponse,
    AdminInvitationItemResponse,
    AdminInvitationListResponse,
    AdminInvitationVerifyResponse,
)
from app.services import audit_service, auth_service, email_service


def _hash_invitation_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()


def _effective_status(inv: AdminInvitation, now: datetime) -> AdminInvitationStatus:
    if inv.status == AdminInvitationStatus.PENDING.value and inv.expires_at <= now:
        return AdminInvitationStatus.EXPIRED
    return AdminInvitationStatus(inv.status)


def _serialize_invitation(
    inv: AdminInvitation,
    *,
    issuing_admin_email: Optional[str] = None,
    now: Optional[datetime] = None,
) -> AdminInvitationItemResponse:
    ts = now or datetime.now(timezone.utc)
    return AdminInvitationItemResponse(
        id=inv.id,
        recipient_email=inv.recipient_email,
        recipient_full_name=inv.recipient_full_name,
        intended_role=inv.intended_role,
        issuing_admin_id=inv.issuing_admin_id,
        issuing_admin_email=issuing_admin_email,
        accepted_by_user_id=inv.accepted_by_user_id,
        status=_effective_status(inv, ts),
        delivery_status=inv.delivery_status,
        notes=inv.notes,
        created_at=inv.created_at,
        expires_at=inv.expires_at,
        used_at=inv.used_at,
        revoked_at=inv.revoked_at,
        revocation_reason=inv.revocation_reason,
    )


def create_invitation(
    db: Session,
    *,
    payload: AdminInvitationCreateRequest,
    acting_admin: User,
    request: Optional[Request] = None,
) -> AdminInvitationCreateResponse:
    """Create a cryptographically random, single-use, SHA-256-hashed administrator invitation."""
    now = datetime.now(timezone.utc)
    email = payload.recipient_email.strip().lower()

    existing_user = user_repository.get_by_email(db, email)
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    existing_pending = db.scalar(
        select(AdminInvitation).where(
            AdminInvitation.recipient_email == email,
            AdminInvitation.status == AdminInvitationStatus.PENDING.value,
            AdminInvitation.expires_at > now,
        )
    )
    if existing_pending is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active pending administrator invitation already exists for this email.",
        )

    # 256-bit cryptographically random token; store ONLY its SHA-256 digest
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_invitation_token(raw_token)
    expires_at = now + timedelta(hours=payload.expires_in_hours)

    frontend_base = settings.FRONTEND_BASE_URL.rstrip("/")
    acceptance_url = f"{frontend_base}/admin/accept-invite/{raw_token}"

    delivery_status, delivery_note, dev_url = email_service.send_admin_invitation_email(
        recipient_email=email,
        recipient_full_name=payload.recipient_full_name,
        acceptance_url=acceptance_url,
        expires_hours=payload.expires_in_hours,
        inviter_name=acting_admin.full_name,
    )

    inv = AdminInvitation(
        recipient_email=email,
        recipient_full_name=payload.recipient_full_name,
        token_hash=token_hash,
        intended_role=UserRole.ADMIN.value,
        issuing_admin_id=acting_admin.id,
        status=AdminInvitationStatus.PENDING.value,
        delivery_status=delivery_status,
        notes=payload.notes,
        expires_at=expires_at,
    )
    db.add(inv)
    db.flush()

    audit_service.record_security_event(
        db,
        event_type="ADMIN_INVITATION_CREATED",
        outcome="SUCCESS",
        actor_user_id=acting_admin.id,
        metadata={
            "invitation_id": inv.id,
            "recipient_email": email,
            "intended_role": inv.intended_role,
            "delivery_status": delivery_status,
            "expires_in_hours": payload.expires_in_hours,
        },
        request=request,
    )
    db.commit()
    db.refresh(inv)

    return AdminInvitationCreateResponse(
        invitation=_serialize_invitation(inv, issuing_admin_email=acting_admin.email, now=now),
        delivery_status=delivery_status,
        delivery_note=delivery_note,
        dev_acceptance_url=dev_url,
    )


def list_invitations(
    db: Session,
    *,
    status_filter: Optional[AdminInvitationStatus] = None,
    page: int = 1,
    page_size: int = 20,
) -> AdminInvitationListResponse:
    now = datetime.now(timezone.utc)
    # Sync expired pending rows cleanly so filter counts stay accurate
    expired_rows = list(
        db.scalars(
            select(AdminInvitation).where(
                AdminInvitation.status == AdminInvitationStatus.PENDING.value,
                AdminInvitation.expires_at <= now,
            )
        ).all()
    )
    if expired_rows:
        for row in expired_rows:
            row.status = AdminInvitationStatus.EXPIRED.value
        db.commit()

    conditions = []
    if status_filter is not None:
        conditions.append(AdminInvitation.status == status_filter.value)

    total = db.scalar(select(func.count()).select_from(AdminInvitation).where(*conditions)) or 0
    rows = list(
        db.execute(
            select(AdminInvitation, User.email)
            .outerjoin(User, User.id == AdminInvitation.issuing_admin_id)
            .where(*conditions)
            .order_by(AdminInvitation.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    items = [
        _serialize_invitation(inv, issuing_admin_email=admin_email, now=now)
        for inv, admin_email in rows
    ]
    return AdminInvitationListResponse(
        items=items,
        total=int(total),
        page=page,
        page_size=page_size,
    )


def revoke_invitation(
    db: Session,
    *,
    invitation_id: int,
    acting_admin: User,
    reason: str,
    request: Optional[Request] = None,
) -> AdminInvitationItemResponse:
    now = datetime.now(timezone.utc)
    inv = db.scalar(select(AdminInvitation).where(AdminInvitation.id == invitation_id))
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")

    effective = _effective_status(inv, now)
    if effective != AdminInvitationStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot revoke an invitation with status '{effective.value}'.",
        )

    inv.status = AdminInvitationStatus.REVOKED.value
    inv.revoked_at = now
    inv.revocation_reason = reason

    audit_service.record_security_event(
        db,
        event_type="ADMIN_INVITATION_REVOKED",
        outcome="SUCCESS",
        actor_user_id=acting_admin.id,
        reason=reason,
        metadata={"invitation_id": inv.id, "recipient_email": inv.recipient_email},
        request=request,
    )
    db.commit()
    db.refresh(inv)

    issuer = user_repository.get_by_id(db, inv.issuing_admin_id) if inv.issuing_admin_id else None
    return _serialize_invitation(inv, issuing_admin_email=issuer.email if issuer else None, now=now)


def verify_invitation_token(db: Session, *, raw_token: str) -> AdminInvitationVerifyResponse:
    now = datetime.now(timezone.utc)
    token_hash = _hash_invitation_token(raw_token)
    inv = db.scalar(select(AdminInvitation).where(AdminInvitation.token_hash == token_hash))
    if inv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation link is invalid or does not exist.",
        )

    effective = _effective_status(inv, now)
    if effective != AdminInvitationStatus.PENDING or inv.used_at is not None or inv.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail=f"This administrator invitation is no longer valid ({effective.value.lower()}).",
        )

    return AdminInvitationVerifyResponse(
        valid=True,
        recipient_email=inv.recipient_email,
        recipient_full_name=inv.recipient_full_name,
        intended_role=inv.intended_role,
        status=effective,
        expires_at=inv.expires_at,
    )


def accept_invitation(
    db: Session,
    *,
    payload: AdminInvitationAcceptRequest,
    request: Optional[Request] = None,
) -> AdminInvitationAcceptResponse:
    """Atomically accept a single-use recipient-bound invitation with row-level lock."""
    now = datetime.now(timezone.utc)
    token_hash = _hash_invitation_token(payload.token)

    # Row-level lock prevents concurrent double-acceptance race conditions
    inv = db.scalar(
        select(AdminInvitation)
        .where(AdminInvitation.token_hash == token_hash)
        .with_for_update()
    )
    if inv is None:
        audit_service.record_security_event(
            db,
            event_type="ADMIN_INVITATION_ACCEPT_FAILED",
            outcome="FAILURE",
            reason="Unknown or invalid invitation token.",
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation token is invalid.",
        )

    if inv.revoked_at is not None or inv.status == AdminInvitationStatus.REVOKED.value:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This administrator invitation has been revoked.",
        )

    if inv.used_at is not None or inv.status == AdminInvitationStatus.ACCEPTED.value:
        audit_service.record_security_event(
            db,
            event_type="ADMIN_INVITATION_REPLAY_BLOCKED",
            outcome="DENIED",
            reason="Attempt to replay an already accepted administrator invitation.",
            metadata={"invitation_id": inv.id},
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This administrator invitation has already been used.",
        )

    if inv.expires_at <= now:
        inv.status = AdminInvitationStatus.EXPIRED.value
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This administrator invitation has expired.",
        )

    if payload.recipient_email != inv.recipient_email.lower():
        audit_service.record_security_event(
            db,
            event_type="ADMIN_INVITATION_ACCEPT_FAILED",
            outcome="DENIED",
            reason="Recipient email did not match bound invitation recipient.",
            metadata={"invitation_id": inv.id},
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The provided email does not match the invited recipient email.",
        )

    if user_repository.get_by_email(db, inv.recipient_email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    new_admin = User(
        full_name=payload.full_name,
        email=inv.recipient_email.lower(),
        hashed_password=hash_password(payload.password),
        role=inv.intended_role,  # Strictly server-controlled ('admin')
        is_active=True,
        is_verified=True,
        mfa_required=True,
    )
    db.add(new_admin)
    db.flush()

    inv.status = AdminInvitationStatus.ACCEPTED.value
    inv.used_at = now
    inv.accepted_by_user_id = new_admin.id

    mfa_setup_token = create_mfa_token(
        subject=new_admin.id,
        role=new_admin.role,
        purpose="mfa_setup",
    )

    audit_service.record_security_event(
        db,
        event_type="ADMIN_INVITATION_ACCEPTED",
        outcome="SUCCESS",
        actor_user_id=new_admin.id,
        target_user_id=new_admin.id,
        metadata={
            "invitation_id": inv.id,
            "issuing_admin_id": inv.issuing_admin_id,
            "assigned_role": new_admin.role,
        },
        request=request,
    )
    db.commit()
    db.refresh(new_admin)

    return AdminInvitationAcceptResponse(
        user=auth_service.serialize_user(db, new_admin),
        mfa_status="ENROLLMENT_REQUIRED",
        mfa_token=mfa_setup_token,
        expires_in=settings.MFA_SETUP_EXPIRE_MINUTES * 60,
        message="Administrator account created. Complete mandatory TOTP MFA enrollment to access the Administrator Workspace.",
    )
