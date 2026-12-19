from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User, UserRole
from app.schemas.risk_fusion import (
    RiskAssessmentHistoryResponse,
    RiskAssessmentResponse,
    RiskCorrelationsListResponse,
    RiskDimensionsConfigResponse,
    RiskFusionPortfolioResponse,
    RiskFusionSummaryResponse,
)
from app.services import risk_fusion_service

router = APIRouter(prefix="/risk-fusion", tags=["risk-fusion-engine"])


@router.get(
    "/summary",
    response_model=RiskFusionSummaryResponse,
    summary="Portfolio-wide fused risk summary across all six engines (Admin or Official)",
)
def get_risk_fusion_summary(
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> RiskFusionSummaryResponse:
    return risk_fusion_service.get_portfolio_summary(db, current_user=current_user)


@router.get(
    "/portfolio",
    response_model=RiskFusionPortfolioResponse,
    summary="Paginated portfolio risk assessments filterable by classification",
)
def get_risk_fusion_portfolio(
    classification: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> RiskFusionPortfolioResponse:
    return risk_fusion_service.get_portfolio_list(
        db,
        current_user=current_user,
        classification=classification,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/projects/{project_id}",
    response_model=RiskAssessmentResponse,
    summary="Get latest Risk Fusion assessment for a project (computes v1 if none exists)",
)
def get_project_risk_assessment(
    project_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> RiskAssessmentResponse:
    return risk_fusion_service.get_or_create_project_assessment(
        db, project_id=project_id, current_user=current_user
    )


@router.post(
    "/projects/{project_id}/refresh",
    response_model=RiskAssessmentResponse,
    summary="Re-evaluate all six engines and persist a new versioned Risk Fusion snapshot",
)
def refresh_project_risk_assessment(
    project_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> RiskAssessmentResponse:
    return risk_fusion_service.evaluate_and_persist_project_risk(
        db, project_id=project_id, current_user=current_user
    )


@router.get(
    "/projects/{project_id}/history",
    response_model=RiskAssessmentHistoryResponse,
    summary="List versioned historical Risk Fusion snapshots for a project",
)
def get_project_risk_history(
    project_id: int,
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> RiskAssessmentHistoryResponse:
    return risk_fusion_service.get_project_history(
        db, project_id=project_id, current_user=current_user, limit=limit
    )


@router.get(
    "/dimensions",
    response_model=RiskDimensionsConfigResponse,
    summary="Inspect documented Risk Fusion dimensions, weights, and classification thresholds",
)
def get_risk_dimensions_config(
    _current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
) -> RiskDimensionsConfigResponse:
    return risk_fusion_service.get_dimensions_config()


@router.get(
    "/correlations",
    response_model=RiskCorrelationsListResponse,
    summary="List cross-engine correlated finding groups across authorized projects",
)
def list_risk_correlations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> RiskCorrelationsListResponse:
    return risk_fusion_service.list_portfolio_correlations(
        db, current_user=current_user, page=page, page_size=page_size
    )
