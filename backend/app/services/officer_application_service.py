"""Government Officer verification application, private document handling, and admin review service."""

from datetime import datetime, timezone
import hashlib
import io
import secrets
from typing import Dict, List, Optional, Set, Tuple
from uuid import uuid4

from fastapi import HTTPException, Request, UploadFile, status
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.core.storage import get_officer_document_storage
from app.models.officer_auth import (
    OfficerApplication,
    OfficerApplicationReview,
    OfficerApplicationStatus,
    OfficerDocumentType,
    OfficerVerificationDocument,
)
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.schemas.auth import _validate_password_strength
from app.schemas.officer_auth import (
    OfficerApplicationAdminResponse,
    OfficerApplicationApplicantResponse,
    OfficerApplicationListResponse,
    OfficerDocumentResponse,
    OfficerReviewHistoryResponse,
)
from app.services import audit_service, session_service

ALLOWED_STATUS_TRANSITIONS: Dict[OfficerApplicationStatus, Set[OfficerApplicationStatus]] = {
    OfficerApplicationStatus.PENDING_APPROVAL: {OfficerApplicationStatus.UNDER_REVIEW},
    OfficerApplicationStatus.UNDER_REVIEW: {
        OfficerApplicationStatus.APPROVED,
        OfficerApplicationStatus.REJECTED,
        OfficerApplicationStatus.ADDITIONAL_INFORMATION_REQUIRED,
    },
    OfficerApplicationStatus.ADDITIONAL_INFORMATION_REQUIRED: {
        OfficerApplicationStatus.UNDER_REVIEW
    },
    OfficerApplicationStatus.APPROVED: {OfficerApplicationStatus.SUSPENDED},
    OfficerApplicationStatus.SUSPENDED: {OfficerApplicationStatus.UNDER_REVIEW},
    OfficerApplicationStatus.REJECTED: set(),
}

_ACTIVE_APPLICATION_STATUSES = {
    OfficerApplicationStatus.PENDING_APPROVAL.value,
    OfficerApplicationStatus.UNDER_REVIEW.value,
    OfficerApplicationStatus.ADDITIONAL_INFORMATION_REQUIRED.value,
    OfficerApplicationStatus.APPROVED.value,
}

_ALLOWED_DOC_MIMES = {
    "application/pdf": "pdf",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


def _detect_magic_extension(content: bytes) -> Optional[str]:
    if content.startswith(b"%PDF-"):
        return "pdf"
    if content.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "webp"
    return None


def _validate_and_prepare_document(
    content: bytes,
    *,
    filename: str,
    content_type: Optional[str],
    doc_type: OfficerDocumentType,
) -> Tuple[str, str, str, int]:
    """Validate document bytes, magic signature, size, and return (stored_name, mime, sha256, size)."""
    if not content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Uploaded document for '{doc_type.value}' is empty.",
        )

    size = len(content)
    if size > settings.MAX_OFFICER_DOC_UPLOAD_BYTES:
        max_mb = settings.MAX_OFFICER_DOC_UPLOAD_BYTES / (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Document '{filename}' exceeds the maximum allowed size of {max_mb:.1f} MB.",
        )

    declared_mime = (content_type or "").split(";")[0].strip().lower()
    expected_ext = _ALLOWED_DOC_MIMES.get(declared_mime)
    detected_ext = _detect_magic_extension(content)

    if expected_ext is None or detected_ext is None or expected_ext != detected_ext:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Only valid PDF, JPEG, PNG, or WebP verification documents are accepted.",
        )

    if detected_ext in ("jpg", "png", "webp"):
        try:
            with Image.open(io.BytesIO(content)) as img:
                img.verify()
        except (UnidentifiedImageError, OSError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Uploaded image '{filename}' is malformed or corrupted.",
            )

    canonical_mime = {
        "pdf": "application/pdf",
        "jpg": "image/jpeg",
        "png": "image/png",
        "webp": "image/webp",
    }[detected_ext]
    stored_filename = f"{uuid4().hex}.{detected_ext}"
    checksum = hashlib.sha256(content).hexdigest()
    return stored_filename, canonical_mime, checksum, size


def _sanitize_original_filename(name: Optional[str]) -> str:
    raw = (name or "document").replace("\\", "/").split("/")[-1].strip()
    cleaned = "".join(ch for ch in raw if ch.isalnum() or ch in (".", "-", "_", " "))
    return (cleaned[:200] or "verification_document")


def _generate_application_reference() -> str:
    year = datetime.now(timezone.utc).year
    suffix = secrets.token_hex(4).upper()
    return f"OFF-{year}-{suffix}"


def _build_applicant_response(
    db: Session,
    application: OfficerApplication,
) -> OfficerApplicationApplicantResponse:
    docs = list(
        db.scalars(
            select(OfficerVerificationDocument)
            .where(OfficerVerificationDocument.application_id == application.id)
            .order_by(OfficerVerificationDocument.created_at.asc())
        ).all()
    )
    return OfficerApplicationApplicantResponse(
        id=application.id,
        application_reference=application.application_reference,
        full_name=application.full_name,
        official_email=application.official_email,
        contact_number=application.contact_number,
        designation=application.designation,
        department=application.department,
        office_location=application.office_location,
        state=application.state,
        district=application.district,
        jurisdiction_area=application.jurisdiction_area,
        employee_id=application.employee_id,
        status=OfficerApplicationStatus(application.status),
        public_status_message=application.public_status_message,
        additional_info_request=application.additional_info_request,
        submitted_at=application.submitted_at,
        updated_at=application.updated_at,
        documents=[OfficerDocumentResponse.model_validate(d) for d in docs],
    )


def _build_admin_response(
    db: Session,
    application: OfficerApplication,
) -> OfficerApplicationAdminResponse:
    base = _build_applicant_response(db, application)
    reviews = list(
        db.scalars(
            select(OfficerApplicationReview)
            .where(OfficerApplicationReview.application_id == application.id)
            .order_by(OfficerApplicationReview.created_at.desc())
        ).all()
    )
    return OfficerApplicationAdminResponse(
        **base.model_dump(),
        user_id=application.user_id,
        applicant_notes=application.applicant_notes,
        reviewed_at=application.reviewed_at,
        reviewed_by_admin_id=application.reviewed_by_admin_id,
        reviews=[OfficerReviewHistoryResponse.model_validate(r) for r in reviews],
    )


async def submit_application(
    db: Session,
    *,
    full_name: str,
    official_email: str,
    password: Optional[str],
    contact_number: str,
    designation: str,
    department: str,
    office_location: str,
    state: str,
    district: str,
    jurisdiction_area: str,
    employee_id: Optional[str],
    applicant_notes: Optional[str],
    official_id_card: UploadFile,
    employment_proof: UploadFile,
    authorization_letter: Optional[UploadFile] = None,
    current_user: Optional[User] = None,
    request: Optional[Request] = None,
) -> OfficerApplicationApplicantResponse:
    """Validate and submit a new Government Officer verification application."""
    cleaned_name = full_name.strip()
    cleaned_email = official_email.strip().lower()
    cleaned_phone = contact_number.strip()
    cleaned_designation = designation.strip()
    cleaned_dept = department.strip()
    cleaned_office = office_location.strip()
    cleaned_state = state.strip()
    cleaned_district = district.strip()
    cleaned_jurisdiction = jurisdiction_area.strip()

    if (
        len(cleaned_name) < 2
        or "@" not in cleaned_email
        or len(cleaned_phone) < 7
        or len(cleaned_designation) < 2
        or len(cleaned_dept) < 2
        or len(cleaned_office) < 2
        or len(cleaned_state) < 2
        or len(cleaned_district) < 2
        or len(cleaned_jurisdiction) < 2
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Please complete all required personal, employment, and jurisdiction fields.",
        )

    # Read and validate required + optional verification documents BEFORE touching DB
    uploads_to_store: List[Tuple[OfficerDocumentType, str, bytes, str, str, str, int]] = []
    doc_inputs: List[Tuple[OfficerDocumentType, UploadFile]] = [
        (OfficerDocumentType.OFFICIAL_ID_CARD, official_id_card),
        (OfficerDocumentType.EMPLOYMENT_PROOF, employment_proof),
    ]
    if authorization_letter is not None and authorization_letter.filename:
        doc_inputs.append((OfficerDocumentType.AUTHORIZATION_LETTER, authorization_letter))

    for doc_type, upload in doc_inputs:
        raw_bytes = await upload.read()
        orig_name = _sanitize_original_filename(upload.filename)
        stored_name, mime_type, checksum, size = _validate_and_prepare_document(
            raw_bytes,
            filename=orig_name,
            content_type=upload.content_type,
            doc_type=doc_type,
        )
        uploads_to_store.append((doc_type, orig_name, raw_bytes, stored_name, mime_type, checksum, size))

    # Resolve or create submitting user (NEVER grants official role before admin approval!)
    applicant_user: User
    if current_user is not None:
        if current_user.role == UserRole.ADMIN.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Administrator accounts cannot submit officer applications.",
            )
        applicant_user = current_user
    else:
        if not password:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="A strong account password is required when submitting a new officer application.",
            )
        try:
            _validate_password_strength(password)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))

        existing_user = user_repository.get_by_email(db, cleaned_email)
        if existing_user is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists. Sign in first to check or manage your application.",
            )
        applicant_user = User(
            full_name=cleaned_name,
            email=cleaned_email,
            hashed_password=hash_password(password),
            role=UserRole.CITIZEN.value,  # Remains 'public' until approved by an Administrator
            is_active=True,
            is_verified=False,
            officer_status=OfficerApplicationStatus.PENDING_APPROVAL.value,
            mfa_required=True,
        )
        db.add(applicant_user)
        db.flush()

    # Duplicate active application check
    existing_app = db.scalar(
        select(OfficerApplication).where(
            OfficerApplication.user_id == applicant_user.id,
            OfficerApplication.status.in_(_ACTIVE_APPLICATION_STATUSES),
        )
    )
    if existing_app is not None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An active officer application ({existing_app.application_reference}) already exists for this account.",
        )

    storage = get_officer_document_storage()
    written_files: List[str] = []
    try:
        for _, _, raw_bytes, stored_name, _, _, _ in uploads_to_store:
            storage.save_bytes(stored_name, raw_bytes)
            written_files.append(stored_name)

        applicant_user.officer_status = OfficerApplicationStatus.PENDING_APPROVAL.value
        applicant_user.mfa_required = True

        application = OfficerApplication(
            application_reference=_generate_application_reference(),
            user_id=applicant_user.id,
            full_name=cleaned_name,
            official_email=cleaned_email,
            contact_number=cleaned_phone,
            designation=cleaned_designation,
            department=cleaned_dept,
            office_location=cleaned_office,
            state=cleaned_state,
            district=cleaned_district,
            jurisdiction_area=cleaned_jurisdiction,
            employee_id=(employee_id.strip()[:80] if employee_id and employee_id.strip() else None),
            status=OfficerApplicationStatus.PENDING_APPROVAL.value,
            applicant_notes=(applicant_notes.strip()[:2000] if applicant_notes and applicant_notes.strip() else None),
            public_status_message=(
                "Your officer verification application has been received and is awaiting administrator review."
            ),
        )
        db.add(application)
        db.flush()

        for doc_type, orig_name, _, stored_name, mime_type, checksum, size in uploads_to_store:
            db.add(
                OfficerVerificationDocument(
                    application_id=application.id,
                    uploaded_by_user_id=applicant_user.id,
                    document_type=doc_type.value,
                    original_filename=orig_name,
                    stored_filename=stored_name,
                    mime_type=mime_type,
                    file_size_bytes=size,
                    sha256_checksum=checksum,
                )
            )

        audit_service.record_security_event(
            db,
            event_type="OFFICER_APPLICATION_SUBMITTED",
            outcome="SUCCESS",
            actor_user_id=applicant_user.id,
            target_user_id=applicant_user.id,
            target_application_id=application.id,
            metadata={
                "application_reference": application.application_reference,
                "department": cleaned_dept,
                "state": cleaned_state,
                "district": cleaned_district,
                "documents_count": len(uploads_to_store),
            },
            request=request,
        )
        db.commit()
        db.refresh(application)
        return _build_applicant_response(db, application)
    except HTTPException:
        db.rollback()
        for fname in written_files:
            storage.delete(fname)
        raise
    except Exception:
        db.rollback()
        for fname in written_files:
            storage.delete(fname)
        raise


def get_own_application(db: Session, *, current_user: User) -> OfficerApplicationApplicantResponse:
    application = db.scalar(
        select(OfficerApplication)
        .where(OfficerApplication.user_id == current_user.id)
        .order_by(OfficerApplication.submitted_at.desc())
    )
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No officer verification application was found for your account.",
        )
    return _build_applicant_response(db, application)


async def submit_additional_information(
    db: Session,
    *,
    current_user: User,
    clarification_notes: Optional[str],
    supporting_document: Optional[UploadFile] = None,
    request: Optional[Request] = None,
) -> OfficerApplicationApplicantResponse:
    """Allow an applicant to respond when status is ADDITIONAL_INFORMATION_REQUIRED."""
    application = db.scalar(
        select(OfficerApplication)
        .where(OfficerApplication.user_id == current_user.id)
        .order_by(OfficerApplication.submitted_at.desc())
    )
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No officer application found for your account.",
        )
    if application.status != OfficerApplicationStatus.ADDITIONAL_INFORMATION_REQUIRED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Additional information can only be submitted when requested by an administrator.",
        )

    cleaned_notes = clarification_notes.strip() if clarification_notes else ""
    has_doc = supporting_document is not None and bool(supporting_document.filename)
    if not cleaned_notes and not has_doc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide either clarification notes or a supporting document.",
        )

    storage = get_officer_document_storage()
    stored_filename: Optional[str] = None
    try:
        if has_doc and supporting_document is not None:
            raw_bytes = await supporting_document.read()
            orig_name = _sanitize_original_filename(supporting_document.filename)
            stored_filename, mime_type, checksum, size = _validate_and_prepare_document(
                raw_bytes,
                filename=orig_name,
                content_type=supporting_document.content_type,
                doc_type=OfficerDocumentType.ADDITIONAL_SUPPORTING_DOCUMENT,
            )
            storage.save_bytes(stored_filename, raw_bytes)
            db.add(
                OfficerVerificationDocument(
                    application_id=application.id,
                    uploaded_by_user_id=current_user.id,
                    document_type=OfficerDocumentType.ADDITIONAL_SUPPORTING_DOCUMENT.value,
                    original_filename=orig_name,
                    stored_filename=stored_filename,
                    mime_type=mime_type,
                    file_size_bytes=size,
                    sha256_checksum=checksum,
                )
            )

        if cleaned_notes:
            prefix = f"{application.applicant_notes}\n\n" if application.applicant_notes else ""
            application.applicant_notes = f"{prefix}[Applicant Resubmission] {cleaned_notes}"[:4000]

        application.status = OfficerApplicationStatus.UNDER_REVIEW.value
        application.additional_info_request = None
        application.public_status_message = (
            "Additional information received. Your application has been returned for administrator review."
        )
        current_user.officer_status = OfficerApplicationStatus.UNDER_REVIEW.value

        audit_service.record_security_event(
            db,
            event_type="OFFICER_APPLICATION_RESUBMITTED",
            outcome="SUCCESS",
            actor_user_id=current_user.id,
            target_user_id=current_user.id,
            target_application_id=application.id,
            metadata={"document_attached": has_doc},
            request=request,
        )
        db.commit()
        db.refresh(application)
        return _build_applicant_response(db, application)
    except Exception:
        db.rollback()
        if stored_filename:
            storage.delete(stored_filename)
        raise


def list_applications_admin(
    db: Session,
    *,
    status_filter: Optional[OfficerApplicationStatus] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> OfficerApplicationListResponse:
    conditions = []
    if status_filter is not None:
        conditions.append(OfficerApplication.status == status_filter.value)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                OfficerApplication.application_reference.ilike(pattern),
                OfficerApplication.full_name.ilike(pattern),
                OfficerApplication.official_email.ilike(pattern),
                OfficerApplication.department.ilike(pattern),
                OfficerApplication.district.ilike(pattern),
                OfficerApplication.state.ilike(pattern),
            )
        )

    total = db.scalar(select(func.count()).select_from(OfficerApplication).where(*conditions)) or 0
    rows = list(
        db.scalars(
            select(OfficerApplication)
            .where(*conditions)
            .order_by(OfficerApplication.submitted_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    items = [_build_admin_response(db, app) for app in rows]
    return OfficerApplicationListResponse(
        items=items,
        total=int(total),
        page=page,
        page_size=page_size,
    )


def get_application_admin(db: Session, *, application_id: int) -> OfficerApplicationAdminResponse:
    application = db.scalar(select(OfficerApplication).where(OfficerApplication.id == application_id))
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Officer application not found.")
    return _build_admin_response(db, application)


def retrieve_private_document_admin(
    db: Session,
    *,
    application_id: int,
    document_id: int,
    acting_admin: User,
    request: Optional[Request] = None,
) -> Tuple[bytes, OfficerVerificationDocument]:
    doc = db.scalar(
        select(OfficerVerificationDocument).where(
            OfficerVerificationDocument.id == document_id,
            OfficerVerificationDocument.application_id == application_id,
        )
    )
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verification document not found.")

    storage = get_officer_document_storage()
    try:
        content = storage.read_bytes(doc.stored_filename)
    except (FileNotFoundError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored verification document file is unavailable.",
        )

    actual_hash = hashlib.sha256(content).hexdigest()
    if actual_hash != doc.sha256_checksum:
        audit_service.record_security_event(
            db,
            event_type="OFFICER_DOCUMENT_INTEGRITY_ERROR",
            outcome="FAILURE",
            actor_user_id=acting_admin.id,
            target_application_id=application_id,
            reason="SHA-256 checksum mismatch on stored verification document.",
            metadata={"document_id": document_id},
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Document integrity verification failed.",
        )

    audit_service.record_security_event(
        db,
        event_type="OFFICER_DOCUMENT_ACCESSED",
        outcome="SUCCESS",
        actor_user_id=acting_admin.id,
        target_application_id=application_id,
        metadata={"document_id": document_id, "document_type": doc.document_type},
        request=request,
        commit=True,
    )
    return content, doc


def transition_application_status_admin(
    db: Session,
    *,
    application_id: int,
    target_status: OfficerApplicationStatus,
    acting_admin: User,
    reason: str,
    applicant_message: Optional[str] = None,
    request: Optional[Request] = None,
) -> OfficerApplicationAdminResponse:
    """Transactionally execute a validated officer application status transition with audit trail."""
    application = db.scalar(select(OfficerApplication).where(OfficerApplication.id == application_id))
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Officer application not found.")

    if application.user_id == acting_admin.id:
        audit_service.record_security_event(
            db,
            event_type="OFFICER_SELF_REVIEW_BLOCKED",
            outcome="DENIED",
            actor_user_id=acting_admin.id,
            target_user_id=application.user_id,
            target_application_id=application.id,
            reason="Administrators cannot review or approve their own officer application.",
            request=request,
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Applicants cannot review or approve their own officer application.",
        )

    current_status = OfficerApplicationStatus(application.status)
    allowed_next = ALLOWED_STATUS_TRANSITIONS.get(current_status, set())
    if target_status not in allowed_next:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid application status transition from '{current_status.value}' "
                f"to '{target_status.value}'."
            ),
        )

    applicant_user = user_repository.get_by_id(db, application.user_id)
    if applicant_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated applicant user not found.")

    now = datetime.now(timezone.utc)
    default_public_messages = {
        OfficerApplicationStatus.UNDER_REVIEW: (
            "Your application is currently under review by an UrbaSight administrator."
        ),
        OfficerApplicationStatus.APPROVED: (
            "Your officer verification application has been approved. Sign in via Officer Login and complete TOTP MFA enrollment to access your workspace."
        ),
        OfficerApplicationStatus.REJECTED: (
            "Your officer verification application was not approved."
        ),
        OfficerApplicationStatus.ADDITIONAL_INFORMATION_REQUIRED: (
            "Additional information or supporting documentation has been requested."
        ),
        OfficerApplicationStatus.SUSPENDED: (
            "Your government officer access has been suspended by an administrator."
        ),
    }

    event_map = {
        OfficerApplicationStatus.UNDER_REVIEW: "OFFICER_APPLICATION_REVIEWED",
        OfficerApplicationStatus.APPROVED: "OFFICER_APPLICATION_APPROVED",
        OfficerApplicationStatus.REJECTED: "OFFICER_APPLICATION_REJECTED",
        OfficerApplicationStatus.ADDITIONAL_INFORMATION_REQUIRED: "OFFICER_ADDITIONAL_INFO_REQUESTED",
        OfficerApplicationStatus.SUSPENDED: "OFFICER_SUSPENDED",
    }

    application.status = target_status.value
    application.reviewed_at = now
    application.reviewed_by_admin_id = acting_admin.id
    application.public_status_message = applicant_message or default_public_messages[target_status]

    if target_status == OfficerApplicationStatus.ADDITIONAL_INFORMATION_REQUIRED:
        application.additional_info_request = applicant_message or default_public_messages[target_status]
    elif target_status != OfficerApplicationStatus.ADDITIONAL_INFORMATION_REQUIRED:
        application.additional_info_request = None

    applicant_user.officer_status = target_status.value

    if target_status == OfficerApplicationStatus.APPROVED:
        applicant_user.role = UserRole.OFFICIAL.value
        applicant_user.is_active = True
        applicant_user.is_verified = True
        applicant_user.mfa_required = True
        applicant_user.jurisdiction_state = application.state
        applicant_user.jurisdiction_district = application.district
        # Revoke pre-approval sessions so the approved officer must re-authenticate & complete MFA
        session_service.revoke_all_user_sessions(
            db, user=applicant_user, reason="officer_approved_reauth_required"
        )
    elif target_status == OfficerApplicationStatus.SUSPENDED:
        applicant_user.is_active = False
        session_service.revoke_all_user_sessions(
            db, user=applicant_user, reason="officer_suspended"
        )
    elif target_status == OfficerApplicationStatus.UNDER_REVIEW and current_status == OfficerApplicationStatus.SUSPENDED:
        # Reactivate account for review without restoring workspace access (status is UNDER_REVIEW, not APPROVED)
        applicant_user.is_active = True

    db.add(
        OfficerApplicationReview(
            application_id=application.id,
            previous_status=current_status.value,
            new_status=target_status.value,
            acting_admin_id=acting_admin.id,
            reason=reason,
            applicant_message=applicant_message,
        )
    )
    audit_service.record_security_event(
        db,
        event_type=event_map[target_status],
        outcome="SUCCESS",
        actor_user_id=acting_admin.id,
        target_user_id=applicant_user.id,
        target_application_id=application.id,
        reason=reason,
        metadata={
            "previous_status": current_status.value,
            "new_status": target_status.value,
            "application_reference": application.application_reference,
        },
        request=request,
    )
    db.commit()
    db.refresh(application)
    return _build_admin_response(db, application)
