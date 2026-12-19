from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User, UserRole
from app.schemas.geotemporal import (
    GeoDistributionResponse,
    GeoTemporalSummaryResponse,
    ProjectGeoTemporalResponse,
    PublicGeoDistributionResponse,
    RegionalComparisonResponse,
    SpatialClustersResponse,
    SpatialRisksResponse,
    TemporalGranularity,
    TemporalTrendsResponse,
)
from app.services import geotemporal_service

router = APIRouter(prefix="/geotemporal", tags=["geotemporal-ai"])


@router.get(
    "/public/distribution",
    response_model=PublicGeoDistributionResponse,
    summary="Public geographic project distribution summary",
)
def get_public_distribution(
    state: Optional[str] = Query(default=None, max_length=100),
    district: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> PublicGeoDistributionResponse:
    """Public transparency counts of active projects by state, district, and city."""
    return geotemporal_service.get_public_distribution(
        db, state=state, district=district, category=category
    )


@router.get(
    "/summary",
    response_model=GeoTemporalSummaryResponse,
    summary="GeoTemporal AI executive summary (Admin or Official)",
)
def get_geotemporal_summary(
    eps_meters: float = Query(default=2000.0, ge=50.0, le=50000.0),
    min_points: int = Query(default=2, ge=2, le=20),
    state: Optional[str] = Query(default=None, max_length=100),
    district: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=120),
    as_of_date: Optional[date] = Query(default=None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> GeoTemporalSummaryResponse:
    return geotemporal_service.get_summary(
        db,
        current_user=current_user,
        eps_meters=eps_meters,
        min_points=min_points,
        state=state,
        district=district,
        category=category,
        reference_date=as_of_date,
    )


@router.get(
    "/distribution",
    response_model=GeoDistributionResponse,
    summary="Geographic project distribution & completeness (Admin or Official)",
)
def get_geotemporal_distribution(
    state: Optional[str] = Query(default=None, max_length=100),
    district: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=500, ge=1, le=1000),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> GeoDistributionResponse:
    return geotemporal_service.get_distribution(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        limit=limit,
    )


@router.get(
    "/clusters",
    response_model=SpatialClustersResponse,
    summary="PostGIS WGS84 geodesic spatial clustering (Admin or Official)",
)
def get_geotemporal_clusters(
    eps_meters: float = Query(default=2000.0, ge=50.0, le=50000.0),
    min_points: int = Query(default=2, ge=2, le=20),
    state: Optional[str] = Query(default=None, max_length=100),
    district: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=500, ge=1, le=1000),
    as_of_date: Optional[date] = Query(default=None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> SpatialClustersResponse:
    return geotemporal_service.get_spatial_clusters(
        db,
        current_user=current_user,
        eps_meters=eps_meters,
        min_points=min_points,
        state=state,
        district=district,
        category=category,
        limit=limit,
        reference_date=as_of_date,
    )


@router.get(
    "/spatial-risks",
    response_model=SpatialRisksResponse,
    summary="Regional concentration of ProjectPulse + FairCost risks (Admin or Official)",
)
def get_geotemporal_spatial_risks(
    state: Optional[str] = Query(default=None, max_length=100),
    district: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=500, ge=1, le=1000),
    as_of_date: Optional[date] = Query(default=None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> SpatialRisksResponse:
    return geotemporal_service.get_spatial_risks(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        limit=limit,
        reference_date=as_of_date,
    )


@router.get(
    "/temporal-trends",
    response_model=TemporalTrendsResponse,
    summary="Monthly or quarterly temporal project activity (Admin or Official)",
)
def get_geotemporal_temporal_trends(
    granularity: TemporalGranularity = Query(default="monthly"),
    state: Optional[str] = Query(default=None, max_length=100),
    district: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=500, ge=1, le=1000),
    as_of_date: Optional[date] = Query(default=None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> TemporalTrendsResponse:
    return geotemporal_service.get_temporal_trends(
        db,
        current_user=current_user,
        granularity=granularity,
        state=state,
        district=district,
        category=category,
        limit=limit,
        reference_date=as_of_date,
    )


@router.get(
    "/regional-comparison",
    response_model=RegionalComparisonResponse,
    summary="District progress, utilization, and delay correlation comparison (Admin or Official)",
)
def get_geotemporal_regional_comparison(
    state: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=500, ge=1, le=1000),
    as_of_date: Optional[date] = Query(default=None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> RegionalComparisonResponse:
    return geotemporal_service.get_regional_comparison(
        db,
        current_user=current_user,
        state=state,
        category=category,
        limit=limit,
        reference_date=as_of_date,
    )


@router.get(
    "/projects/{project_id}",
    response_model=ProjectGeoTemporalResponse,
    summary="Project-level PostGIS proximity and regional intelligence (Admin or Official)",
)
def get_project_geotemporal(
    project_id: int,
    radius_meters: float = Query(default=2000.0, ge=50.0, le=50000.0),
    limit: int = Query(default=25, ge=1, le=100),
    as_of_date: Optional[date] = Query(default=None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProjectGeoTemporalResponse:
    return geotemporal_service.get_project_geotemporal(
        db,
        current_user=current_user,
        project_id=project_id,
        radius_meters=radius_meters,
        limit=limit,
        reference_date=as_of_date,
    )
