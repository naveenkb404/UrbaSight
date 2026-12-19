from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.models.project import Project

_SORT_COLUMNS = {
    "created_at": Project.created_at,
    "updated_at": Project.updated_at,
    "project_code": Project.project_code,
    "project_name": Project.project_name,
    "sanctioned_amount": Project.sanctioned_amount,
    "expenditure_amount": Project.expenditure_amount,
    "reported_progress": Project.reported_progress,
    "expected_completion_date": Project.expected_completion_date,
}


def normalize_project_code(project_code: str) -> str:
    """Normalize project code consistently."""
    return project_code.strip().upper()


def get_by_id(db: Session, project_id: int) -> Optional[Project]:
    """Fetch a project by primary key."""
    return db.get(Project, project_id)


def get_by_code(db: Session, project_code: str) -> Optional[Project]:
    """Fetch a project by normalized project_code."""
    stmt = select(Project).where(Project.project_code == normalize_project_code(project_code))
    return db.execute(stmt).scalar_one_or_none()


def list_projects(
    db: Session,
    *,
    search: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    min_budget: Optional[Decimal] = None,
    max_budget: Optional[Decimal] = None,
    include_archived: bool = False,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> Tuple[List[Project], int]:
    """Query projects with filtering, full-text substring search, sorting, and pagination."""
    filters = []

    if not include_archived:
        filters.append(Project.is_archived.is_(False))

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Project.project_code.ilike(pattern),
                Project.project_name.ilike(pattern),
                Project.project_location.ilike(pattern),
                Project.project_category.ilike(pattern),
                Project.district.ilike(pattern),
                Project.state.ilike(pattern),
                Project.city.ilike(pattern),
                Project.contractor_name.ilike(pattern),
            )
        )

    if state and state.strip():
        filters.append(Project.state.ilike(f"%{state.strip()}%"))
    if district and district.strip():
        filters.append(Project.district.ilike(f"%{district.strip()}%"))
    if city and city.strip():
        filters.append(Project.city.ilike(f"%{city.strip()}%"))
    if category and category.strip():
        filters.append(Project.project_category.ilike(f"%{category.strip()}%"))
    if status and status.strip():
        filters.append(Project.project_status.ilike(f"%{status.strip()}%"))
    if min_budget is not None:
        filters.append(Project.sanctioned_amount >= min_budget)
    if max_budget is not None:
        filters.append(Project.sanctioned_amount <= max_budget)

    count_stmt = select(func.count(Project.id))
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = int(db.execute(count_stmt).scalar_one())

    sort_col = _SORT_COLUMNS.get(sort_by, Project.created_at)
    order_clause = asc(sort_col) if sort_order == "asc" else desc(sort_col)

    stmt = select(Project)
    if filters:
        stmt = stmt.where(*filters)
    stmt = (
        stmt.order_by(order_clause, desc(Project.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = list(db.execute(stmt).scalars().all())
    return items, total


def create_project(
    db: Session,
    *,
    data: Dict[str, Any],
    created_by_user_id: Optional[int],
) -> Project:
    """Persist a new project record."""
    project = Project(**data, created_by_user_id=created_by_user_id)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def update_project(db: Session, project: Project, *, updates: Dict[str, Any]) -> Project:
    """Apply validated partial updates to an existing project record."""
    for field, value in updates.items():
        setattr(project, field, value)
    project.updated_at = datetime.now(timezone.utc)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def archive_project(db: Session, project: Project) -> Project:
    """Soft-archive a project record while preserving historical audit data."""
    now = datetime.now(timezone.utc)
    project.is_archived = True
    project.archived_at = now
    project.updated_at = now
    db.add(project)
    db.commit()
    db.refresh(project)
    return project
