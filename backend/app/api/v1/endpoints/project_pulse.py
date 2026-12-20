from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User, UserRole
from app.schemas.project_pulse import (
    ProjectPulseAnalysisResponse,
    ProjectPulseSummaryResponse,
    PublicProjectPulseResponse,
)
from app.services import project_pulse_service

router = APIRouter(prefix="/project-pulse", tags=["project-pulse-ai"])


@router.get(
    "/summary",
    response_model=ProjectPulseSummaryResponse,
    summary="Portfolio ProjectPulse AI progress analysis (Admin or Official)",
)
def get_pulse_summary(
    search: Optional[str] = Query(default=None, max_length=120),
    state: Optional[str] = Query(default=None, max_length=100),
    district: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=120),
    as_of_date: Optional[date] = Query(default=None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProjectPulseSummaryResponse:
    """Return portfolio-wide deterministic progress and timeline intelligence."""
    return project_pulse_service.get_project_pulse_summary(
        db,
        current_user=current_user,
        search=search,
        state=state,
        district=district,
        category=category,
        reference_date=as_of_date,
    )


@router.get(
    "/projects/{project_id}",
    response_model=ProjectPulseAnalysisResponse,
    summary="Detailed ProjectPulse AI analysis for a project (Admin or Official)",
)
def get_project_pulse(
    project_id: int,
    as_of_date: Optional[date] = Query(default=None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProjectPulseAnalysisResponse:
    """Return detailed explainable timeline and progress risk analysis for a project."""
    return project_pulse_service.get_project_pulse_for_id(
        db,
        project_id=project_id,
        current_user=current_user,
        reference_date=as_of_date,
    )


@router.get(
    "/public/projects/{project_id}",
    response_model=PublicProjectPulseResponse,
    summary="Public transparency progress summary for an active project",
)
def get_public_project_pulse(
    project_id: int,
    as_of_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
) -> PublicProjectPulseResponse:
    """Return public-safe project progress summary (active projects only)."""
    return project_pulse_service.get_public_project_pulse_for_id(
        db,
        project_id=project_id,
        reference_date=as_of_date,
    )
