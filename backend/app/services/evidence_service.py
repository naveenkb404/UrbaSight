"""Evidence submission, secure storage, retrieval, archival, and human review service."""

from typing import Tuple
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import get_evidence_storage
from app.models.evidence import ProjectEvidence
from app.models.project import Project
from app.models.user import User, UserRole
from app.repositories import evidence_repository, project_repository
from app.schemas.vision_verify import (
    EvidenceArchiveResponse,
    EvidenceItemResponse,
    EvidenceListResponse,
    EvidenceReviewRequest,
    EvidenceReviewResponse,
)
from app.services import image_analysis_service

VALID_EVIDENCE_TYPES = {
    "construction_photo",
    "infrastructure_photo",
    "before_photo",
    "after_photo",
    "progress_photo",
    "completion_photo",
    "supporting_document",
}


def ensure_project_access(db: Session, *, project_id: int, current_user: User) -> Project:
    """Verify project exists and caller is authorized under UrbaSight RBAC & ownership rules."""
    project = project_repository.get_by_id(db, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    if current_user.role == UserRole.ADMIN.value:
        return project

    if current_user.role == UserRole.OFFICIAL.value:
        if (
            current_user.jurisdiction_state
            and project.created_by_user_id != current_user.id
            and project.state.strip().lower() != current_user.jurisdiction_state.strip().lower()
        ) or (
            current_user.jurisdiction_district
            and project.created_by_user_id != current_user.id
            and project.district.strip().lower() != current_user.jurisdiction_district.strip().lower()
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to access projects outside your assigned jurisdiction.",
            )
        if project.created_by_user_id is not None and project.created_by_user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to access evidence for another user's project.",
            )
        return project

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Insufficient permissions to access project evidence.",
    )


def get_authorized_evidence(
    db: Session,
    *,
    evidence_id: int,
    current_user: User,
    allow_archived: bool = False,
) -> ProjectEvidence:
    """Fetch evidence by ID and verify caller has access to its parent project."""
    evidence = evidence_repository.get_by_id(db, evidence_id)
    if evidence is None or (evidence.is_archived and not allow_archived):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence record not found.",
        )
    ensure_project_access(db, project_id=evidence.project_id, current_user=current_user)
    return evidence


async def upload_evidence(
    db: Session,
    *,
    project_id: int,
    file: UploadFile,
    evidence_type: str,
    title: str | None,
    notes: str | None,
    current_user: User,
) -> ProjectEvidence:
    """Validate, hash, isolate-store, and register a project evidence upload."""
    ensure_project_access(db, project_id=project_id, current_user=current_user)

    cleaned_type = evidence_type.strip().lower()
    if cleaned_type not in VALID_EVIDENCE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported evidence_type '{evidence_type}'.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(content) > settings.MAX_EVIDENCE_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Uploaded file exceeds maximum allowed size of {settings.MAX_EVIDENCE_UPLOAD_BYTES} bytes.",
        )

    detected_mime = image_analysis_service.detect_mime_from_magic_bytes(content)
    if detected_mime is None:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported or unrecognized file format. Allowed: JPEG, PNG, WEBP, PDF.",
        )

    declared_mime = (file.content_type or "").split(";")[0].strip().lower()
    if (
        declared_mime
        and declared_mime != "application/octet-stream"
        and declared_mime != detected_mime
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"MIME type mismatch: declared '{declared_mime}' does not match file signature '{detected_mime}'.",
        )

    if cleaned_type != "supporting_document" and detected_mime not in image_analysis_service.IMAGE_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Evidence type '{cleaned_type}' requires an image file (JPEG, PNG, or WEBP).",
        )

    if detected_mime in image_analysis_service.IMAGE_MIME_TYPES:
        try:
            image_analysis_service.validate_and_inspect_image_bytes(content)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            )

    ext = image_analysis_service.ALLOWED_MIME_BY_SIGNATURE[detected_mime]
    evidence_uid = str(uuid4())
    stored_filename = f"{uuid4().hex}.{ext}"
    original_filename = image_analysis_service.sanitize_original_filename(file.filename)
    checksum = image_analysis_service.compute_sha256(content)

    storage = get_evidence_storage()
    storage.save_bytes(stored_filename, content)

    try:
        return evidence_repository.create_evidence(
            db,
            evidence_uid=evidence_uid,
            project_id=project_id,
            submitted_by_user_id=current_user.id,
            evidence_type=cleaned_type,
            title=title.strip() if title and title.strip() else original_filename,
            notes=notes.strip() if notes and notes.strip() else None,
            original_filename=original_filename,
            stored_filename=stored_filename,
            mime_type=detected_mime,
            file_size_bytes=len(content),
            sha256_checksum=checksum,
            processing_status="VALIDATED",
            verification_status="PENDING_REVIEW",
        )
    except Exception:
        storage.delete(stored_filename)
        raise


def list_project_evidence(
    db: Session,
    *,
    project_id: int,
    current_user: User,
    page: int = 1,
    page_size: int = 50,
) -> EvidenceListResponse:
    ensure_project_access(db, project_id=project_id, current_user=current_user)
    items, total = evidence_repository.list_for_project(
        db, project_id=project_id, include_archived=False, page=page, page_size=page_size
    )
    return EvidenceListResponse(
        items=[EvidenceItemResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


def get_evidence_file_bytes(
    db: Session,
    *,
    evidence_id: int,
    current_user: User,
) -> Tuple[bytes, str, str]:
    """Retrieve stored evidence bytes after authorization and SHA-256 integrity verification."""
    evidence = get_authorized_evidence(db, evidence_id=evidence_id, current_user=current_user)
    storage = get_evidence_storage()
    try:
        content = storage.read_bytes(evidence.stored_filename)
    except (FileNotFoundError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored evidence asset is unavailable.",
        )

    if image_analysis_service.compute_sha256(content) != evidence.sha256_checksum:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Evidence checksum integrity check failed.",
        )
    return content, evidence.mime_type, evidence.original_filename


def archive_evidence_record(
    db: Session,
    *,
    evidence_id: int,
    current_user: User,
) -> EvidenceArchiveResponse:
    """Safely archive evidence; Officials may archive only evidence they submitted."""
    evidence = get_authorized_evidence(db, evidence_id=evidence_id, current_user=current_user)
    if (
        current_user.role != UserRole.ADMIN.value
        and evidence.submitted_by_user_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Administrators or the submitting Official may archive this evidence.",
        )

    archived = evidence_repository.archive_evidence(db, evidence)
    return EvidenceArchiveResponse(
        id=archived.id,
        evidence_uid=archived.evidence_uid,
        is_archived=archived.is_archived,
        message=f"Evidence {archived.evidence_uid} archived safely.",
    )


def submit_human_review(
    db: Session,
    *,
    evidence_id: int,
    payload: EvidenceReviewRequest,
    current_user: User,
) -> EvidenceReviewResponse:
    """Record an explicit human verification decision on an evidence record."""
    evidence = get_authorized_evidence(db, evidence_id=evidence_id, current_user=current_user)
    review = evidence_repository.create_review(
        db,
        evidence=evidence,
        reviewer_user_id=current_user.id,
        decision=payload.decision,
        review_notes=payload.review_notes,
    )
    return EvidenceReviewResponse.model_validate(review)


def get_review_history(
    db: Session,
    *,
    evidence_id: int,
    current_user: User,
) -> list[EvidenceReviewResponse]:
    get_authorized_evidence(db, evidence_id=evidence_id, current_user=current_user)
    reviews = evidence_repository.list_reviews(db, evidence_id)
    return [EvidenceReviewResponse.model_validate(r) for r in reviews]
