"""Centralized Government Official jurisdiction and project-level authorization helpers.

Preserves all existing intelligence algorithms and Phase 4-10 ownership rules while
ensuring approved officials with assigned state/district jurisdictions are consistently
scoped across Projects and all eight intelligence engines.
"""

from typing import Optional, Tuple

from fastapi import HTTPException, Request, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models.officer_auth import OfficerApplicationStatus, UserMFA
from app.models.project import Project
from app.models.user import User, UserRole
from app.services import audit_service


def assert_verified_privileged_user(
    db: Session,
    *,
    current_user: User,
    request: Optional[Request] = None,
) -> None:
    """Enforce officer approval & MFA completion when an Official or Admin accesses protected project routes."""
    if current_user.role not in (UserRole.ADMIN.value, UserRole.OFFICIAL.value):
        return

    if (
        current_user.role == UserRole.OFFICIAL.value
        and current_user.officer_status is not None
        and current_user.officer_status != OfficerApplicationStatus.APPROVED.value
    ):
        audit_service.record_security_event(
            db,
            event_type="UNAUTHORIZED_PRIVILEGED_ACCESS",
            outcome="DENIED",
            actor_user_id=current_user.id,
            reason=f"Officer status '{current_user.officer_status}' is not approved.",
            metadata={"officer_status": current_user.officer_status},
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Government Officer approval is required to access protected project records.",
        )

    mfa_record = (
        db.scalar(select(UserMFA).where(UserMFA.user_id == current_user.id))
        if isinstance(db, Session)
        else None
    )
    requires_mfa = bool(current_user.mfa_required or (mfa_record and mfa_record.is_enabled))
    session_mfa_ok = bool(getattr(request.state, "mfa_verified", False)) if request is not None else True
    if requires_mfa and (mfa_record is None or not mfa_record.is_enabled or not session_mfa_ok):
        role_label = "Administrator" if current_user.role == UserRole.ADMIN.value else "Government Officer"
        audit_service.record_security_event(
            db,
            event_type="UNAUTHORIZED_PRIVILEGED_ACCESS",
            outcome="DENIED",
            actor_user_id=current_user.id,
            reason=f"{role_label} MFA verification required for protected project access.",
            metadata={"role": current_user.role},
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"{role_label} multi-factor authentication is required before accessing protected project records.",
        )


def has_assigned_jurisdiction(user: User) -> bool:
    return bool(
        (user.jurisdiction_state and user.jurisdiction_state.strip())
        or (user.jurisdiction_district and user.jurisdiction_district.strip())
    )


def can_official_access_project(
    project: Project,
    current_user: User,
    *,
    enforce_unscoped_ownership: bool = False,
) -> bool:
    """Return True if an Admin or Government Official is authorized to inspect the given project."""
    if current_user.role == UserRole.ADMIN.value:
        return True
    if current_user.role != UserRole.OFFICIAL.value:
        return False

    if has_assigned_jurisdiction(current_user):
        if project.created_by_user_id == current_user.id:
            return True
        if (
            current_user.jurisdiction_state
            and current_user.jurisdiction_state.strip()
            and (project.state or "").strip().lower()
            != current_user.jurisdiction_state.strip().lower()
        ):
            return False
        if (
            current_user.jurisdiction_district
            and current_user.jurisdiction_district.strip()
            and (project.district or "").strip().lower()
            != current_user.jurisdiction_district.strip().lower()
        ):
            return False
        return True

    if enforce_unscoped_ownership:
        return project.created_by_user_id is None or project.created_by_user_id == current_user.id

    return True


def ensure_official_project_access(
    db: Session,
    *,
    project: Project,
    current_user: User,
    enforce_unscoped_ownership: bool = False,
    detail: str = "You are not authorized to access projects outside your assigned jurisdiction.",
    request: Optional[Request] = None,
) -> Project:
    """Validate project authorization or record an audit denial and raise HTTP 403."""
    if can_official_access_project(
        project,
        current_user,
        enforce_unscoped_ownership=enforce_unscoped_ownership,
    ):
        return project

    audit_service.record_security_event(
        db,
        event_type="UNAUTHORIZED_PRIVILEGED_ACCESS",
        outcome="DENIED",
        actor_user_id=current_user.id,
        reason=detail,
        metadata={
            "project_id": project.id,
            "project_code": project.project_code,
            "project_state": project.state,
            "project_district": project.district,
            "officer_state": current_user.jurisdiction_state,
            "officer_district": current_user.jurisdiction_district,
        },
        request=request,
        commit=True,
    )
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def apply_official_project_scope(
    stmt,
    current_user: Optional[User],
    *,
    enforce_unscoped_ownership: bool = False,
):
    """Apply SQLAlchemy WHERE filters matching can_official_access_project for portfolio queries."""
    if current_user is None or current_user.role != UserRole.OFFICIAL.value:
        return stmt

    if has_assigned_jurisdiction(current_user):
        geo_clauses = []
        if current_user.jurisdiction_state and current_user.jurisdiction_state.strip():
            geo_clauses.append(
                func.lower(func.trim(Project.state))
                == current_user.jurisdiction_state.strip().lower()
            )
        if current_user.jurisdiction_district and current_user.jurisdiction_district.strip():
            geo_clauses.append(
                func.lower(func.trim(Project.district))
                == current_user.jurisdiction_district.strip().lower()
            )
        if geo_clauses:
            return stmt.where(
                or_(
                    Project.created_by_user_id == current_user.id,
                    and_(*geo_clauses),
                )
            )
        return stmt

    if enforce_unscoped_ownership:
        return stmt.where(
            or_(
                Project.created_by_user_id.is_(None),
                Project.created_by_user_id == current_user.id,
            )
        )

    return stmt


def resolve_official_geo_filters(
    current_user: Optional[User],
    *,
    state: Optional[str],
    district: Optional[str],
) -> Tuple[Optional[str], Optional[str], bool]:
    """Return (effective_state, effective_district, force_empty) preventing jurisdiction filter escape."""
    if current_user is None or current_user.role != UserRole.OFFICIAL.value:
        return state, district, False

    eff_state = state
    eff_district = district
    j_state = (current_user.jurisdiction_state or "").strip()
    j_district = (current_user.jurisdiction_district or "").strip()

    if j_state:
        if state and state.strip() and j_state.lower() not in state.strip().lower() and state.strip().lower() not in j_state.lower():
            return j_state, eff_district, True
        eff_state = j_state

    if j_district:
        if district and district.strip() and j_district.lower() not in district.strip().lower() and district.strip().lower() not in j_district.lower():
            return eff_state, j_district, True
        eff_district = j_district

    return eff_state, eff_district, False
