from typing import Dict, List, Optional, Tuple

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.project_auth import apply_official_project_scope
from app.models.project import Project
from app.models.user import User


def fetch_active_projects(
    db: Session,
    *,
    current_user: Optional[User] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 500,
) -> List[Project]:
    """Fetch active (non-archived) projects with optional regional/category and jurisdiction filters."""
    stmt = select(Project).where(Project.is_archived.is_(False))
    if current_user is not None:
        stmt = apply_official_project_scope(stmt, current_user, enforce_unscoped_ownership=False)
    if state and state.strip():
        stmt = stmt.where(Project.state.ilike(f"%{state.strip()}%"))
    if district and district.strip():
        stmt = stmt.where(Project.district.ilike(f"%{district.strip()}%"))
    if category and category.strip():
        stmt = stmt.where(Project.project_category.ilike(f"%{category.strip()}%"))
    stmt = stmt.order_by(Project.created_at.desc(), Project.id.desc()).limit(limit)
    return list(db.execute(stmt).scalars().all())


def fetch_nearby_project_distances(
    db: Session,
    *,
    project_id: int,
    radius_meters: float,
    limit: int = 25,
) -> List[Tuple[int, float]]:
    """Query PostGIS ST_DWithin and ST_Distance on WGS84 geography(Point, 4326)."""
    sql = text(
        """
        SELECT
            b.id AS neighbor_id,
            ST_Distance(a.location_geom, b.location_geom) AS distance_meters
        FROM projects a
        JOIN projects b
            ON b.id <> a.id
            AND b.is_archived = FALSE
            AND b.location_geom IS NOT NULL
        WHERE a.id = :project_id
            AND a.location_geom IS NOT NULL
            AND ST_DWithin(a.location_geom, b.location_geom, :radius_meters)
        ORDER BY distance_meters ASC, b.id ASC
        LIMIT :limit
        """
    )
    rows = db.execute(
        sql,
        {
            "project_id": project_id,
            "radius_meters": radius_meters,
            "limit": limit,
        },
    ).fetchall()
    return [(int(r[0]), float(r[1])) for r in rows]


def fetch_geodesic_neighbor_pairs(
    db: Session,
    *,
    project_ids: List[int],
    eps_meters: float,
) -> Dict[int, List[Tuple[int, float]]]:
    """Compute exact WGS84 geodesic neighbor graph within eps_meters using PostGIS."""
    adjacency: Dict[int, List[Tuple[int, float]]] = {pid: [] for pid in project_ids}
    if len(project_ids) < 2:
        return adjacency

    sql = text(
        """
        SELECT
            a.id AS id_a,
            b.id AS id_b,
            ST_Distance(a.location_geom, b.location_geom) AS distance_meters
        FROM projects a
        JOIN projects b
            ON a.id < b.id
            AND b.is_archived = FALSE
            AND b.location_geom IS NOT NULL
        WHERE a.is_archived = FALSE
            AND a.location_geom IS NOT NULL
            AND a.id = ANY(:project_ids)
            AND b.id = ANY(:project_ids)
            AND ST_DWithin(a.location_geom, b.location_geom, :eps_meters)
        ORDER BY distance_meters ASC
        """
    )
    rows = db.execute(
        sql,
        {
            "project_ids": project_ids,
            "eps_meters": eps_meters,
        },
    ).fetchall()
    for id_a, id_b, dist in rows:
        ia, ib, d = int(id_a), int(id_b), float(dist)
        adjacency[ia].append((ib, d))
        adjacency[ib].append((ia, d))
    return adjacency


def fetch_category_peers_map(db: Session, projects: List[Project]) -> Dict[str, List[Project]]:
    """Load active same-category peers once per category for FairCost aggregation."""
    peers_map: Dict[str, List[Project]] = {}
    for p in projects:
        key = p.project_category.strip().lower()
        if key not in peers_map:
            stmt = select(Project).where(
                Project.is_archived.is_(False),
                func.lower(Project.project_category) == key,
            )
            peers_map[key] = list(db.execute(stmt).scalars().all())
    return peers_map
