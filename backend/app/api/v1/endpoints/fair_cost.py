from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User, UserRole
from app.schemas.fair_cost import (
    FairCostAnalysisResponse,
    FairCostSummaryResponse,
    PublicFairCostResponse,
)
from app.services import fair_cost_service

router = APIRouter(prefix="/fair-cost", tags=["fair-cost-ai"])


@router.get(
    "/summary",
    response_model=FairCostSummaryResponse,
    summary="Portfolio FairCost AI expenditure analysis (Admin or Official)",
)
def get_fair_cost_summary(
    search: Optional[str] = Query(default=None, max_length=120),
    state: Optional[str] = Query(default=None, max_length=100),
    district: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=120),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> FairCostSummaryResponse:
    """Return portfolio-wide deterministic expenditure and budget variance intelligence."""
    return fair_cost_service.get_fair_cost_summary(
        db,
        current_user=current_user,
        search=search,
        state=state,
        district=district,
        category=category,
    )


@router.get(
    "/projects/{project_id}",
    response_model=FairCostAnalysisResponse,
    summary="Detailed FairCost AI analysis for a project (Admin or Official)",
)
def get_project_fair_cost(
    project_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> FairCostAnalysisResponse:
    """Return detailed explainable budget utilization and cost risk analysis for a project."""
    return fair_cost_service.get_fair_cost_for_id(
        db, project_id=project_id, current_user=current_user
    )


@router.get(
    "/public/projects/{project_id}",
    response_model=PublicFairCostResponse,
    summary="Public transparency expenditure summary for an active project",
)
def get_public_project_fair_cost(
    project_id: int,
    db: Session = Depends(get_db),
) -> PublicFairCostResponse:
    """Return public-safe expenditure summary (active projects only)."""
    return fair_cost_service.get_public_fair_cost_for_id(db, project_id=project_id)
