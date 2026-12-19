"""PostGIS & PostgreSQL repository for TerraVerify AI."""

from typing import Dict, List, Optional, Tuple

from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.terrain_source import TerrainDataSource
from app.models.user import User, UserRole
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
    stmt = select(Project).where(Project.is_archived.is_(False))
    if current_user.role == UserRole.OFFICIAL.value:
        stmt = stmt.where(
            or_(
                Project.created_by_user_id.is_(None),
                Project.created_by_user_id == current_user.id,
            )
        )
    if state and state.strip():
        stmt = stmt.where(Project.state.ilike(f"%{state.strip()}%"))
    if district and district.strip():
        stmt = stmt.where(Project.district.ilike(f"%{district.strip()}%"))
    if category and category.strip():
        stmt = stmt.where(Project.project_category.ilike(f"%{category.strip()}%"))
    stmt = stmt.order_by(Project.created_at.desc(), Project.id.desc()).limit(limit)
    return list(db.execute(stmt).scalars().all())


def fetch_public_active_projects(db: Session, *, limit: int = 500) -> List[Project]:
    stmt = (
        select(Project)
        .where(Project.is_archived.is_(False))
        .order_by(Project.created_at.desc(), Project.id.desc())
        .limit(limit)
    )
    return list(db.execute(stmt).scalars().all())


def fetch_spatial_neighbors_within(
    db: Session,
    *,
    project_ids: List[int],
    radius_meters: float,
) -> Dict[int, List[Tuple[int, float]]]:
    """Reuse PostGIS WGS84 geography(Point, 4326) ST_DWithin & ST_Distance queries."""
    return geotemporal_repository.fetch_geodesic_neighbor_pairs(
        db, project_ids=project_ids, eps_meters=radius_meters
    )


def list_registered_data_sources(db: Session) -> List[TerrainDataSource]:
    stmt = select(TerrainDataSource).order_by(TerrainDataSource.created_at.desc())
    return list(db.execute(stmt).scalars().all())


def get_postgis_version_label(db: Session) -> str:
    try:
        ver = db.execute(text("SELECT PostGIS_Version()")).scalar()
        return f"PostGIS {ver}" if ver else "PostGIS (status unknown)"
    except Exception:
        return "PostGIS unavailable"
