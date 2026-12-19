import math
from decimal import Decimal
from typing import Optional, Union

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.user import User, UserRole
from app.repositories import project_repository
from app.schemas.project import (
    ProjectArchiveResponse,
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdateRequest,
    PublicProjectListResponse,
    PublicProjectResponse,
)


def _is_within_officer_jurisdiction(project: Project, current_user: User) -> bool:
    """Return True if the project falls within an official's assigned jurisdiction or ownership."""
    if current_user.role != UserRole.OFFICIAL.value:
        return True
    if not current_user.jurisdiction_state and not current_user.jurisdiction_district:
        return True
    if project.created_by_user_id == current_user.id:
        return True
    if (
        current_user.jurisdiction_state
        and project.state.strip().lower() != current_user.jurisdiction_state.strip().lower()
    ):
        return False
    if (
        current_user.jurisdiction_district
        and project.district.strip().lower() != current_user.jurisdiction_district.strip().lower()
    ):
        return False
    return True


def _compute_total_pages(total: int, page_size: int) -> int:
    return math.ceil(total / page_size) if total > 0 else 0


def create_project(
    db: Session,
    *,
    payload: ProjectCreateRequest,
    current_user: User,
) -> Project:
    """Create a new project after verifying unique project_code."""
    existing = project_repository.get_by_code(db, payload.project_code)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A project with code '{payload.project_code}' already exists.",
        )

    try:
        return project_repository.create_project(
            db,
            data=payload.model_dump(),
            created_by_user_id=current_user.id,
        )
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A project with code '{payload.project_code}' already exists.",
        )


def list_projects(
    db: Session,
    *,
    current_user: User,
    search: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    category: Optional[str] = None,
    project_status: Optional[str] = None,
    min_budget: Optional[Decimal] = None,
    max_budget: Optional[Decimal] = None,
    include_archived: bool = False,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> Union[ProjectListResponse, PublicProjectListResponse]:
    """List projects respecting role visibility for archived records and internal fields."""
    is_privileged = current_user.role in (UserRole.ADMIN.value, UserRole.OFFICIAL.value)
    effective_include_archived = include_archived if is_privileged else False
    effective_state = state
    effective_district = district
    if current_user.role == UserRole.OFFICIAL.value:
        if current_user.jurisdiction_state and not effective_state:
            effective_state = current_user.jurisdiction_state
        if current_user.jurisdiction_district and not effective_district:
            effective_district = current_user.jurisdiction_district

    items, total = project_repository.list_projects(
        db,
        search=search,
        state=effective_state,
        district=effective_district,
        city=city,
        category=category,
        status=project_status,
        min_budget=min_budget,
        max_budget=max_budget,
        include_archived=effective_include_archived,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    total_pages = _compute_total_pages(total, page_size)

    if not is_privileged:
        return PublicProjectListResponse(
            items=[PublicProjectResponse.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    return ProjectListResponse(
        items=[ProjectResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def list_public_projects(
    db: Session,
    *,
    search: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    category: Optional[str] = None,
    project_status: Optional[str] = None,
    min_budget: Optional[Decimal] = None,
    max_budget: Optional[Decimal] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> PublicProjectListResponse:
    """List active public transparency projects (never includes archived records)."""
    items, total = project_repository.list_projects(
        db,
        search=search,
        state=state,
        district=district,
        city=city,
        category=category,
        status=project_status,
        min_budget=min_budget,
        max_budget=max_budget,
        include_archived=False,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    return PublicProjectListResponse(
        items=[PublicProjectResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=_compute_total_pages(total, page_size),
    )


def get_project(db: Session, *, project_id: int, current_user: User) -> Project:
    """Retrieve a single project by ID with role-aware archive protection."""
    project = project_repository.get_by_id(db, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    if project.is_archived and current_user.role == UserRole.CITIZEN.value:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    if current_user.role == UserRole.OFFICIAL.value and not _is_within_officer_jurisdiction(
        project, current_user
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Government Officials may only access projects within their assigned jurisdiction.",
        )
    return project


def get_project_response(
    db: Session,
    *,
    project_id: int,
    current_user: User,
) -> Union[ProjectResponse, PublicProjectResponse]:
    """Return a role-appropriate project representation without leaking internal fields to citizens."""
    project = get_project(db, project_id=project_id, current_user=current_user)
    if current_user.role == UserRole.CITIZEN.value:
        return PublicProjectResponse.model_validate(project)
    return ProjectResponse.model_validate(project)


def get_public_project(db: Session, *, project_id: int) -> Project:
    """Retrieve a single active public project by ID."""
    project = project_repository.get_by_id(db, project_id)
    if project is None or project.is_archived:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    return project


def update_project(
    db: Session,
    *,
    project_id: int,
    payload: ProjectUpdateRequest,
    current_user: User,
) -> Project:
    """Update an active project while enforcing role & ownership policies."""
    project = project_repository.get_by_id(db, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    if project.is_archived:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Archived projects cannot be modified.",
        )

    if current_user.role == UserRole.OFFICIAL.value and not _is_within_officer_jurisdiction(
        project, current_user
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Government Officials may only update projects within their assigned jurisdiction.",
        )

    if (
        current_user.role == UserRole.OFFICIAL.value
        and project.created_by_user_id is not None
        and project.created_by_user_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Government Officials may only update projects they created or unassigned projects.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return project

    if "project_code" in updates and updates["project_code"] != project.project_code:
        duplicate = project_repository.get_by_code(db, updates["project_code"])
        if duplicate is not None and duplicate.id != project.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A project with code '{updates['project_code']}' already exists.",
            )

    merged_lat = updates.get("latitude", project.latitude)
    merged_lng = updates.get("longitude", project.longitude)
    if (merged_lat is None) != (merged_lng is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Both latitude and longitude must be provided together.",
        )

    merged_start = updates.get("start_date", project.start_date)
    merged_end = updates.get("expected_completion_date", project.expected_completion_date)
    if merged_start is not None and merged_end is not None and merged_end < merged_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="expected_completion_date cannot be earlier than start_date.",
        )

    try:
        return project_repository.update_project(db, project, updates=updates)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project update violated a uniqueness constraint.",
        )


def archive_project(
    db: Session,
    *,
    project_id: int,
    current_user: User,
) -> ProjectArchiveResponse:
    """Safely archive a project (Administrator-only)."""
    if current_user.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Administrators may archive projects.",
        )

    project = project_repository.get_by_id(db, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    if project.is_archived:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project is already archived.",
        )

    archived = project_repository.archive_project(db, project)
    return ProjectArchiveResponse(
        id=archived.id,
        project_code=archived.project_code,
        is_archived=archived.is_archived,
        archived_at=archived.archived_at,
        message=f"Project {archived.project_code} archived safely.",
    )
