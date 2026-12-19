from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_admin_step_up, require_role
from app.models.officer_auth import AdminInvitationStatus
from app.models.user import User, UserRole
from app.schemas.admin_workspace import (
    AdminInvitationAcceptRequest,
    AdminInvitationAcceptResponse,
    AdminInvitationCreateRequest,
    AdminInvitationCreateResponse,
    AdminInvitationItemResponse,
    AdminInvitationListResponse,
    AdminInvitationRevokeRequest,
    AdminInvitationVerifyResponse,
    AdminOverviewResponse,
    AdminSessionListResponse,
    AdminUserDetailResponse,
    AdminUserListItemResponse,
    AdminUserListResponse,
    AdminUserStatusChangeRequest,
)
from app.schemas.officer_auth import (
    AdminMFAResetRequest,
    AdminMFAResetResponse,
    AdminReviewActionRequest,
    SessionRevokeResponse,
)
from app.repositories import user_repository
from app.services import admin_invitation_service, admin_workspace_service, mfa_service

router = APIRouter(tags=["admin-workspace"])


# ---- Administrator Dashboard Overview ----


@router.get(
    "/admin/overview",
    response_model=AdminOverviewResponse,
    summary="Retrieve live Administrator Workspace overview metrics and recent security events",
)
def get_admin_overview(
    _admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminOverviewResponse:
    return admin_workspace_service.get_overview(db)


# ---- Administrator Invitations (Step-Up Required for Creation & Revocation) ----


@router.post(
    "/admin/invitations",
    response_model=AdminInvitationCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a single-use SHA-256-hashed Administrator invitation (Step-up MFA required)",
)
def create_admin_invitation(
    payload: AdminInvitationCreateRequest,
    request: Request,
    admin_user: User = Depends(require_admin_step_up),
    db: Session = Depends(get_db),
) -> AdminInvitationCreateResponse:
    return admin_invitation_service.create_invitation(
        db, payload=payload, acting_admin=admin_user, request=request
    )


@router.get(
    "/admin/invitations",
    response_model=AdminInvitationListResponse,
    summary="List administrator invitations (never exposes token hashes)",
)
def list_admin_invitations(
    status_filter: Optional[AdminInvitationStatus] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminInvitationListResponse:
    return admin_invitation_service.list_invitations(
        db, status_filter=status_filter, page=page, page_size=page_size
    )


@router.post(
    "/admin/invitations/{invitation_id}/revoke",
    response_model=AdminInvitationItemResponse,
    summary="Revoke a pending administrator invitation (Step-up MFA required)",
)
def revoke_admin_invitation(
    invitation_id: int,
    payload: AdminInvitationRevokeRequest,
    request: Request,
    admin_user: User = Depends(require_admin_step_up),
    db: Session = Depends(get_db),
) -> AdminInvitationItemResponse:
    return admin_invitation_service.revoke_invitation(
        db,
        invitation_id=invitation_id,
        acting_admin=admin_user,
        reason=payload.reason,
        request=request,
    )


# ---- Invitation Verification & Acceptance (Recipient-Bound, Single-Use) ----


@router.get(
    "/auth/admin-invitations/verify/{raw_token}",
    response_model=AdminInvitationVerifyResponse,
    summary="Verify validity of an administrator invitation token before account setup",
)
def verify_admin_invitation(
    raw_token: str,
    db: Session = Depends(get_db),
) -> AdminInvitationVerifyResponse:
    return admin_invitation_service.verify_invitation_token(db, raw_token=raw_token)


@router.post(
    "/auth/admin-invitations/accept",
    response_model=AdminInvitationAcceptResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Accept a recipient-bound administrator invitation and begin mandatory MFA enrollment",
)
def accept_admin_invitation(
    payload: AdminInvitationAcceptRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AdminInvitationAcceptResponse:
    return admin_invitation_service.accept_invitation(db, payload=payload, request=request)


# ---- Administrator User Management ----


@router.get(
    "/admin/users",
    response_model=AdminUserListResponse,
    summary="List, search, and filter user accounts (Admin only)",
)
def admin_list_users(
    search: Optional[str] = Query(default=None, max_length=120),
    role: Optional[str] = Query(default=None, max_length=32),
    is_active: Optional[bool] = Query(default=None),
    officer_status: Optional[str] = Query(default=None, max_length=40),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminUserListResponse:
    return admin_workspace_service.list_users_admin(
        db,
        search=search,
        role=role,
        is_active=is_active,
        officer_status=officer_status,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/admin/users/{user_id}",
    response_model=AdminUserDetailResponse,
    summary="Inspect user details, officer application status, and recent audit activity (Admin only)",
)
def admin_get_user_detail(
    user_id: int,
    _admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminUserDetailResponse:
    return admin_workspace_service.get_user_detail_admin(db, user_id=user_id)


@router.patch(
    "/admin/users/{user_id}/status",
    response_model=AdminUserListItemResponse,
    summary="Activate or deactivate a user account with permanent/last-admin safeguards (Step-up MFA required)",
)
def admin_update_user_status(
    user_id: int,
    payload: AdminUserStatusChangeRequest,
    request: Request,
    admin_user: User = Depends(require_admin_step_up),
    db: Session = Depends(get_db),
) -> AdminUserListItemResponse:
    return admin_workspace_service.update_user_status_admin(
        db,
        target_user_id=user_id,
        acting_admin=admin_user,
        is_active=payload.is_active,
        reason=payload.reason,
        request=request,
    )


@router.post(
    "/admin/users/{user_id}/revoke-sessions",
    response_model=SessionRevokeResponse,
    summary="Revoke all active sessions for a user account (Step-up MFA required)",
)
def admin_revoke_user_sessions(
    user_id: int,
    payload: AdminReviewActionRequest,
    request: Request,
    admin_user: User = Depends(require_admin_step_up),
    db: Session = Depends(get_db),
) -> SessionRevokeResponse:
    count = admin_workspace_service.revoke_user_sessions_admin(
        db,
        target_user_id=user_id,
        acting_admin=admin_user,
        reason=payload.reason,
        request=request,
    )
    return SessionRevokeResponse(
        revoked=True,
        revoked_count=count,
        message=f"Revoked {count} active session(s) for user #{user_id}.",
    )


@router.post(
    "/admin/users/{user_id}/mfa/reset",
    response_model=AdminMFAResetResponse,
    summary="Reset a user's MFA configuration with step-up MFA verification (Admin only)",
)
def admin_workspace_reset_user_mfa(
    user_id: int,
    payload: AdminMFAResetRequest,
    request: Request,
    admin_user: User = Depends(require_admin_step_up),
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


# ---- Administrator Session Management ----


@router.get(
    "/admin/sessions",
    response_model=AdminSessionListResponse,
    summary="List platform authentication sessions (Admin only; never exposes raw tokens or JTI)",
)
def admin_list_sessions(
    request: Request,
    active_only: bool = Query(default=False),
    user_id: Optional[int] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminSessionListResponse:
    current_jti = getattr(request.state, "auth_jti", None)
    return admin_workspace_service.list_sessions_admin(
        db,
        active_only=active_only,
        user_id=user_id,
        current_jti=current_jti,
        page=page,
        page_size=page_size,
    )


@router.delete(
    "/admin/sessions/{session_id}",
    response_model=SessionRevokeResponse,
    summary="Revoke a specific platform session (Step-up MFA required)",
)
def admin_revoke_session(
    session_id: int,
    request: Request,
    reason: str = Query(default="Administrator session revocation", min_length=5, max_length=500),
    admin_user: User = Depends(require_admin_step_up),
    db: Session = Depends(get_db),
) -> SessionRevokeResponse:
    admin_workspace_service.revoke_session_admin(
        db,
        session_id=session_id,
        acting_admin=admin_user,
        reason=reason,
        request=request,
    )
    return SessionRevokeResponse(
        revoked=True,
        revoked_count=1,
        message=f"Session #{session_id} has been revoked.",
    )
