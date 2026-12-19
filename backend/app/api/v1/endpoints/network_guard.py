from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User, UserRole
from app.schemas.network_guard import (
    AuthorityListResponse,
    ContractorDetailResponse,
    ContractorListResponse,
    NetworkFindingsResponse,
    NetworkGraphResponse,
    NetworkGuardSummaryResponse,
    ProjectNetworkResponse,
    RelationshipListResponse,
)
from app.services import network_guard_service

router = APIRouter(prefix="/network-guard", tags=["network-guard-ai"])


@router.get(
    "/summary",
    response_model=NetworkGuardSummaryResponse,
    summary="NetworkGuard AI portfolio summary (Admin or Official)",
)
def get_network_summary(
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    near_radius_meters: float = Query(default=1000.0, ge=50.0, le=50000.0),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> NetworkGuardSummaryResponse:
    return network_guard_service.get_summary(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        near_radius_meters=near_radius_meters,
    )


@router.get(
    "/network",
    response_model=NetworkGraphResponse,
    summary="Construct project-contractor-authority-district relationship graph",
)
def get_network_graph(
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    near_radius_meters: float = Query(default=1000.0, ge=50.0, le=50000.0),
    limit: int = Query(default=200, ge=1, le=500),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> NetworkGraphResponse:
    return network_guard_service.get_network_graph(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        near_radius_meters=near_radius_meters,
        limit=limit,
    )


@router.get(
    "/contractors",
    response_model=ContractorListResponse,
    summary="List contractor relationship and concentration analytics",
)
def list_contractors(
    search: Optional[str] = Query(default=None),
    min_projects: int = Query(default=1, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ContractorListResponse:
    return network_guard_service.list_contractors(
        db,
        current_user=current_user,
        search=search,
        min_projects=min_projects,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/contractors/{contractor_id}",
    response_model=ContractorDetailResponse,
    summary="Get detailed relationship intelligence for a specific contractor",
)
def get_contractor_detail(
    contractor_id: str,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ContractorDetailResponse:
    return network_guard_service.get_contractor_detail(
        db, current_user=current_user, contractor_id=contractor_id
    )


@router.get(
    "/authorities",
    response_model=AuthorityListResponse,
    summary="List implementing authority distribution and association analytics",
)
def list_authorities(
    search: Optional[str] = Query(default=None),
    min_projects: int = Query(default=1, ge=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> AuthorityListResponse:
    return network_guard_service.list_authorities(
        db,
        current_user=current_user,
        search=search,
        min_projects=min_projects,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/relationships",
    response_model=RelationshipListResponse,
    summary="List derived entity relationships (paginated and filterable by type)",
)
def list_relationships(
    relationship_type: Optional[str] = Query(default=None),
    near_radius_meters: float = Query(default=1000.0, ge=50.0, le=50000.0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> RelationshipListResponse:
    return network_guard_service.list_relationships(
        db,
        current_user=current_user,
        relationship_type=relationship_type,
        near_radius_meters=near_radius_meters,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/findings",
    response_model=NetworkFindingsResponse,
    summary="List explainable NetworkGuard anomaly findings",
)
def list_findings(
    severity: Optional[str] = Query(default=None),
    finding_type: Optional[str] = Query(default=None),
    near_radius_meters: float = Query(default=1000.0, ge=50.0, le=50000.0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> NetworkFindingsResponse:
    return network_guard_service.list_findings(
        db,
        current_user=current_user,
        severity=severity,
        finding_type=finding_type,
        near_radius_meters=near_radius_meters,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/projects/{project_id}",
    response_model=ProjectNetworkResponse,
    summary="Get relationship neighborhood and findings for a single project",
)
def get_project_network(
    project_id: int,
    near_radius_meters: float = Query(default=1000.0, ge=50.0, le=50000.0),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProjectNetworkResponse:
    return network_guard_service.get_project_network(
        db,
        current_user=current_user,
        project_id=project_id,
        near_radius_meters=near_radius_meters,
    )
