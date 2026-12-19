from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User, UserRole
from app.schemas.terra_verify import (
    LocationConsistencyListResponse,
    ProjectTerraVerifyResponse,
    PublicLocationSummaryResponse,
    TerraDataSourcesResponse,
    TerraFindingsListResponse,
    TerrainAnalysisListResponse,
    TerraVerifySummaryResponse,
)
from app.services import terra_verify_service

router = APIRouter(prefix="/terra-verify", tags=["terra-verify-ai"])


@router.get(
    "/public/location-summary",
    response_model=PublicLocationSummaryResponse,
    summary="Public-safe aggregate geographical completeness summary",
)
def get_public_location_summary(
    db: Session = Depends(get_db),
) -> PublicLocationSummaryResponse:
    return terra_verify_service.get_public_location_summary(db)


@router.get(
    "/summary",
    response_model=TerraVerifySummaryResponse,
    summary="TerraVerify AI portfolio summary (Admin or Official)",
)
def get_terra_summary(
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    duplicate_radius_meters: float = Query(default=50.0, ge=5.0, le=5000.0),
    concentration_radius_meters: float = Query(default=250.0, ge=25.0, le=10000.0),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> TerraVerifySummaryResponse:
    return terra_verify_service.get_summary(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        duplicate_radius_meters=duplicate_radius_meters,
        concentration_radius_meters=concentration_radius_meters,
    )


@router.get(
    "/projects/{project_id}",
    response_model=ProjectTerraVerifyResponse,
    summary="Project-level geographical consistency, spatial proximity, and terrain assessment",
)
def get_project_terra_verification(
    project_id: int,
    duplicate_radius_meters: float = Query(default=50.0, ge=5.0, le=5000.0),
    concentration_radius_meters: float = Query(default=250.0, ge=25.0, le=10000.0),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProjectTerraVerifyResponse:
    return terra_verify_service.get_project_verification(
        db,
        current_user=current_user,
        project_id=project_id,
        duplicate_radius_meters=duplicate_radius_meters,
        concentration_radius_meters=concentration_radius_meters,
    )


@router.get(
    "/location-consistency",
    response_model=LocationConsistencyListResponse,
    summary="Evaluate location validity and consistency across authorized projects",
)
def list_location_consistency(
    status_filter: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> LocationConsistencyListResponse:
    return terra_verify_service.list_location_consistency(
        db,
        current_user=current_user,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/geographic-anomalies",
    response_model=TerraFindingsListResponse,
    summary="List spatial and geographical anomaly findings (excluding insufficient-data notices)",
)
def list_geographic_anomalies(
    severity: Optional[str] = Query(default=None),
    finding_type: Optional[str] = Query(default=None),
    duplicate_radius_meters: float = Query(default=50.0, ge=5.0, le=5000.0),
    concentration_radius_meters: float = Query(default=250.0, ge=25.0, le=10000.0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> TerraFindingsListResponse:
    return terra_verify_service.list_findings(
        db,
        current_user=current_user,
        anomalies_only=True,
        severity=severity,
        finding_type=finding_type,
        duplicate_radius_meters=duplicate_radius_meters,
        concentration_radius_meters=concentration_radius_meters,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/terrain-analysis",
    response_model=TerrainAnalysisListResponse,
    summary="List terrain characteristics and preliminary suitability indicators",
)
def list_terrain_analysis(
    suitability_filter: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> TerrainAnalysisListResponse:
    return terra_verify_service.list_terrain_analysis(
        db,
        current_user=current_user,
        suitability_filter=suitability_filter,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/findings",
    response_model=TerraFindingsListResponse,
    summary="List all TerraVerify findings including insufficient-data notices",
)
def list_all_terra_findings(
    severity: Optional[str] = Query(default=None),
    finding_type: Optional[str] = Query(default=None),
    duplicate_radius_meters: float = Query(default=50.0, ge=5.0, le=5000.0),
    concentration_radius_meters: float = Query(default=250.0, ge=25.0, le=10000.0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> TerraFindingsListResponse:
    return terra_verify_service.list_findings(
        db,
        current_user=current_user,
        anomalies_only=False,
        severity=severity,
        finding_type=finding_type,
        duplicate_radius_meters=duplicate_radius_meters,
        concentration_radius_meters=concentration_radius_meters,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/data-sources",
    response_model=TerraDataSourcesResponse,
    summary="Inspect active terrain/boundary provider provenance and registered database sources",
)
def list_data_sources(
    _current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> TerraDataSourcesResponse:
    return terra_verify_service.get_data_sources(db)
