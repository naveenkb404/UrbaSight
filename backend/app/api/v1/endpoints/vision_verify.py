from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User, UserRole
from app.schemas.vision_verify import (
    EvidenceAnalysisResponse,
    ProgressComparisonResponse,
    ProjectVisionSummaryResponse,
)
from app.services import vision_verify_service

router = APIRouter(prefix="/vision-verify", tags=["vision-verify-ai"])


@router.post(
    "/evidence/{evidence_id}/analyze",
    response_model=EvidenceAnalysisResponse,
    summary="Run VisionVerify AI processing pipeline on uploaded evidence",
)
def analyze_evidence_item(
    evidence_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> EvidenceAnalysisResponse:
    return vision_verify_service.analyze_evidence(
        db, evidence_id=evidence_id, current_user=current_user
    )


@router.get(
    "/evidence/{evidence_id}/analysis",
    response_model=EvidenceAnalysisResponse,
    summary="Get latest VisionVerify AI analysis for an evidence item",
)
def get_evidence_analysis(
    evidence_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> EvidenceAnalysisResponse:
    return vision_verify_service.get_evidence_analysis(
        db, evidence_id=evidence_id, current_user=current_user
    )


@router.get(
    "/projects/{project_id}/summary",
    response_model=ProjectVisionSummaryResponse,
    summary="Get project-level VisionVerify evidence summary and before/after comparison",
)
def get_project_vision_summary(
    project_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProjectVisionSummaryResponse:
    return vision_verify_service.get_project_vision_summary(
        db, project_id=project_id, current_user=current_user
    )


@router.get(
    "/projects/{project_id}/progress-comparison",
    response_model=ProgressComparisonResponse,
    summary="Compare reported ProjectPulse progress against visual evidence",
)
def get_project_progress_comparison(
    project_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProgressComparisonResponse:
    return vision_verify_service.get_progress_comparison(
        db, project_id=project_id, current_user=current_user
    )
