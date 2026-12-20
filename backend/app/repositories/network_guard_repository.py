"""PostgreSQL data access for NetworkGuard AI (reuses Project & PostGIS proximity)."""

from typing import Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.project_auth import apply_official_project_scope
from app.models.project import Project
from app.models.user import User
from app.repositories import geotemporal_repository


def fetch_authorized_active_projects(
    db: Session,
    *,
    current_user: User,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 500,
) -> List[Project]:
    """Fetch active projects visible to the authenticated Admin or Official."""
    stmt = select(Project).where(Project.is_archived.is_(False))
    stmt = apply_official_project_scope(stmt, current_user, enforce_unscoped_ownership=True)
    if state and state.strip():
        stmt = stmt.where(Project.state.ilike(f"%{state.strip()}%"))
    if district and district.strip():
        stmt = stmt.where(Project.district.ilike(f"%{district.strip()}%"))
    if category and category.strip():
        stmt = stmt.where(Project.project_category.ilike(f"%{category.strip()}%"))
    stmt = stmt.order_by(Project.created_at.desc(), Project.id.desc()).limit(limit)
    return list(db.execute(stmt).scalars().all())


def fetch_geographically_near_pairs(
    db: Session,
    *,
    project_ids: List[int],
    radius_meters: float,
) -> Dict[int, List[Tuple[int, float]]]:
    """Delegate PostGIS ST_DWithin / ST_Distance pair lookup to geotemporal_repository."""
    return geotemporal_repository.fetch_geodesic_neighbor_pairs(
        db, project_ids=project_ids, eps_meters=radius_meters
    )


def fetch_category_peers_map(db: Session, projects: List[Project]) -> Dict[str, List[Project]]:
    return geotemporal_repository.fetch_category_peers_map(db, projects)
