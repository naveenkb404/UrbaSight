from decimal import Decimal
from typing import Optional, Union

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_active_user, require_role
from app.core.project_auth import assert_verified_privileged_user
from app.models.user import User, UserRole
from app.schemas.project import (
    ProjectArchiveResponse,
    ProjectCreateRequest,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdateRequest,
    PublicProjectListResponse,
    PublicProjectResponse,
    SortableProjectField,
    SortOrder,
)
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get(
    "/public",
    response_model=PublicProjectListResponse,
    summary="List public transparency projects",
)
def list_public_projects(
    search: Optional[str] = Query(default=None, max_length=120),
    state: Optional[str] = Query(default=None, max_length=100),
    district: Optional[str] = Query(default=None, max_length=100),
    city: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=120),
    project_status: Optional[str] = Query(default=None, alias="status", max_length=64),
    min_budget: Optional[Decimal] = Query(default=None, ge=Decimal("0")),
    max_budget: Optional[Decimal] = Query(default=None, ge=Decimal("0")),
    sort_by: SortableProjectField = Query(default="created_at"),
    sort_order: SortOrder = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PublicProjectListResponse:
    """Public read-only listing of active public infrastructure projects."""
    return project_service.list_public_projects(
        db,
        search=search,
        state=state,
        district=district,
        city=city,
        category=category,
        project_status=project_status,
        min_budget=min_budget,
        max_budget=max_budget,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/public/{project_id}",
    response_model=PublicProjectResponse,
    summary="Get a single public transparency project",
)
def get_public_project(
    project_id: int,
    db: Session = Depends(get_db),
) -> PublicProjectResponse:
    """Public read-only detail for a single active infrastructure project."""
    project = project_service.get_public_project(db, project_id=project_id)
    return PublicProjectResponse.model_validate(project)


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new project (Admin or Government Official)",
)
def create_project(
    payload: ProjectCreateRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    """Create a persistent project record in PostgreSQL."""
    project = project_service.create_project(db, payload=payload, current_user=current_user)
    return ProjectResponse.model_validate(project)


@router.get(
    "",
    response_model=Union[ProjectListResponse, PublicProjectListResponse],
    summary="List projects with search, filtering, sorting, and pagination",
)
def list_projects(
    request: Request,
    search: Optional[str] = Query(default=None, max_length=120),
    state: Optional[str] = Query(default=None, max_length=100),
    district: Optional[str] = Query(default=None, max_length=100),
    city: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=120),
    project_status: Optional[str] = Query(default=None, alias="status", max_length=64),
    min_budget: Optional[Decimal] = Query(default=None, ge=Decimal("0")),
    max_budget: Optional[Decimal] = Query(default=None, ge=Decimal("0")),
    include_archived: bool = Query(default=False),
    sort_by: SortableProjectField = Query(default="created_at"),
    sort_order: SortOrder = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> Union[ProjectListResponse, PublicProjectListResponse]:
    """Retrieve projects with role-aware visibility."""
    assert_verified_privileged_user(db, current_user=current_user, request=request)
    return project_service.list_projects(
        db,
        current_user=current_user,
        search=search,
        state=state,
        district=district,
        city=city,
        category=category,
        project_status=project_status,
        min_budget=min_budget,
        max_budget=max_budget,
        include_archived=include_archived,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{project_id}",
    response_model=Union[ProjectResponse, PublicProjectResponse],
    summary="Get an individual project by ID",
)
def get_project(
    project_id: int,
    request: Request,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> Union[ProjectResponse, PublicProjectResponse]:
    """Retrieve a single project record with role-based field scoping."""
    assert_verified_privileged_user(db, current_user=current_user, request=request)
    return project_service.get_project_response(
        db, project_id=project_id, current_user=current_user
    )


@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
    summary="Update an existing project (Admin or authorized Official)",
)
def update_project(
    project_id: int,
    payload: ProjectUpdateRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    """Apply partial updates to an active project record."""
    project = project_service.update_project(
        db,
        project_id=project_id,
        payload=payload,
        current_user=current_user,
    )
    return ProjectResponse.model_validate(project)


@router.delete(
    "/{project_id}",
    response_model=ProjectArchiveResponse,
    summary="Archive a project safely (Administrator only)",
)
def archive_project(
    project_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> ProjectArchiveResponse:
    """Soft-archive a project record while preserving historical audit records."""
    return project_service.archive_project(db, project_id=project_id, current_user=current_user)
