from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User, UserRole
from app.schemas.explain_audit import (
    AuditReviewCreateRequest,
    AuditReviewListResponse,
    AuditReviewResponse,
    AuditReviewUpdateRequest,
    ExplainAuditDossierResponse,
    ProjectExplanationResponse,
    ProjectRecommendationsResponse,
    ProjectTimelineResponse,
)
from app.services import explain_audit_service

router = APIRouter(prefix="/explain-audit", tags=["explain-audit-ai"])


@router.get(
    "/projects/{project_id}",
    response_model=ExplainAuditDossierResponse,
    summary="Complete ExplainAudit AI dossier (assessment, explanation, recommendations, timeline, latest review)",
)
def get_explain_audit_dossier(
    project_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ExplainAuditDossierResponse:
    return explain_audit_service.get_full_dossier(
        db, project_id=project_id, current_user=current_user
    )


@router.get(
    "/projects/{project_id}/explanation",
    response_model=ProjectExplanationResponse,
    summary="Structured project risk explanation (why flagged, evidence, dimensions, missing info)",
)
def get_project_explanation(
    project_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProjectExplanationResponse:
    return explain_audit_service.get_project_explanation(
        db, project_id=project_id, current_user=current_user
    )


@router.get(
    "/projects/{project_id}/recommendations",
    response_model=ProjectRecommendationsResponse,
    summary="Deterministic prioritized investigation recommendations linked to actual findings",
)
def get_project_recommendations(
    project_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProjectRecommendationsResponse:
    return explain_audit_service.get_project_recommendations(
        db, project_id=project_id, current_user=current_user
    )


@router.get(
    "/projects/{project_id}/timeline",
    response_model=ProjectTimelineResponse,
    summary="Chronological investigation timeline distinguishing automated assessments from human reviews",
)
def get_project_timeline(
    project_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> ProjectTimelineResponse:
    return explain_audit_service.get_project_timeline(
        db, project_id=project_id, current_user=current_user
    )


@router.get(
    "/projects/{project_id}/reviews",
    response_model=AuditReviewListResponse,
    summary="List human investigation review records for a project",
)
def list_project_reviews(
    project_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> AuditReviewListResponse:
    return explain_audit_service.list_project_reviews(
        db, project_id=project_id, current_user=current_user
    )


@router.post(
    "/projects/{project_id}/reviews",
    response_model=AuditReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a human investigation review decision (separate from automated risk score)",
)
def create_project_review(
    project_id: int,
    payload: AuditReviewCreateRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> AuditReviewResponse:
    return explain_audit_service.create_project_review(
        db, project_id=project_id, payload=payload, current_user=current_user
    )


@router.patch(
    "/reviews/{review_id}",
    response_model=AuditReviewResponse,
    summary="Update an existing human investigation review (Admin or original reviewer only)",
)
def update_project_review(
    review_id: int,
    payload: AuditReviewUpdateRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> AuditReviewResponse:
    return explain_audit_service.update_project_review(
        db, review_id=review_id, payload=payload, current_user=current_user
    )
