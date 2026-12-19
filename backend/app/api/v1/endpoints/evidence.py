from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_role
from app.models.user import User, UserRole
from app.schemas.vision_verify import (
    EvidenceArchiveResponse,
    EvidenceItemResponse,
    EvidenceListResponse,
    EvidenceReviewRequest,
    EvidenceReviewResponse,
)
from app.services import evidence_service

router = APIRouter(prefix="/evidence", tags=["evidence-management"])


@router.post(
    "/projects/{project_id}/upload",
    response_model=EvidenceItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload project evidence (Admin or authorized Official)",
)
async def upload_project_evidence(
    project_id: int,
    file: UploadFile = File(...),
    evidence_type: str = Form(default="progress_photo"),
    title: Optional[str] = Form(default=None),
    notes: Optional[str] = Form(default=None),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> EvidenceItemResponse:
    """Validate and securely store an uploaded evidence file."""
    record = await evidence_service.upload_evidence(
        db,
        project_id=project_id,
        file=file,
        evidence_type=evidence_type,
        title=title,
        notes=notes,
        current_user=current_user,
    )
    return EvidenceItemResponse.model_validate(record)


@router.get(
    "/projects/{project_id}",
    response_model=EvidenceListResponse,
    summary="List evidence items for a project (Admin or authorized Official)",
)
def list_project_evidence(
    project_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> EvidenceListResponse:
    return evidence_service.list_project_evidence(
        db, project_id=project_id, current_user=current_user, page=page, page_size=page_size
    )


@router.get(
    "/{evidence_id}",
    response_model=EvidenceItemResponse,
    summary="Get metadata for a single evidence item (Admin or authorized Official)",
)
def get_evidence_detail(
    evidence_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> EvidenceItemResponse:
    record = evidence_service.get_authorized_evidence(
        db, evidence_id=evidence_id, current_user=current_user
    )
    return EvidenceItemResponse.model_validate(record)


@router.get(
    "/{evidence_id}/file",
    summary="Retrieve stored evidence file securely (Admin or authorized Official)",
)
def get_evidence_file(
    evidence_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> Response:
    content, mime_type, original_filename = evidence_service.get_evidence_file_bytes(
        db, evidence_id=evidence_id, current_user=current_user
    )
    return Response(
        content=content,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'inline; filename="{original_filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete(
    "/{evidence_id}",
    response_model=EvidenceArchiveResponse,
    summary="Safely archive an evidence item (Admin or submitting Official)",
)
def archive_evidence(
    evidence_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> EvidenceArchiveResponse:
    return evidence_service.archive_evidence_record(
        db, evidence_id=evidence_id, current_user=current_user
    )


@router.post(
    "/{evidence_id}/review",
    response_model=EvidenceReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit explicit human verification decision (Admin or authorized Official)",
)
def review_evidence(
    evidence_id: int,
    payload: EvidenceReviewRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> EvidenceReviewResponse:
    return evidence_service.submit_human_review(
        db, evidence_id=evidence_id, payload=payload, current_user=current_user
    )


@router.get(
    "/{evidence_id}/review-history",
    response_model=List[EvidenceReviewResponse],
    summary="Retrieve human review history for an evidence item",
)
def get_evidence_review_history(
    evidence_id: int,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.OFFICIAL)),
    db: Session = Depends(get_db),
) -> List[EvidenceReviewResponse]:
    return evidence_service.get_review_history(
        db, evidence_id=evidence_id, current_user=current_user
    )
