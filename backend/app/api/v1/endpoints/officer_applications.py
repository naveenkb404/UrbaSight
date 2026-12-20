from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import (
    bearer_scheme,
    get_current_user,
    require_active_user,
    require_role,
)
from app.models.officer_auth import OfficerApplicationStatus, SecurityAuditLog
from app.models.user import User, UserRole
from app.schemas.officer_auth import (
    AdminReviewActionRequest,
    AdminStatusTransitionRequest,
    OfficerApplicationAdminResponse,
    OfficerApplicationApplicantResponse,
    OfficerApplicationListResponse,
    SecurityAuditLogListResponse,
    SecurityAuditLogResponse,
)
from app.services import officer_application_service

router = APIRouter(tags=["officer-verification"])


def _optional_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    has_cookie = bool(request.cookies.get("urbasight_session"))
    if credentials is None and not has_cookie:
        return None
    return get_current_user(request=request, credentials=credentials, db=db)


# ---- Officer Applicant Endpoints ----


@router.post(
    "/officer-applications",
    response_model=OfficerApplicationApplicantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a Government Officer verification application with private documents",
)
async def submit_officer_application(
    request: Request,
    full_name: str = Form(...),
    official_email: str = Form(...),
    password: Optional[str] = Form(default=None),
    contact_number: str = Form(...),
    designation: str = Form(...),
    department: str = Form(...),
    office_location: str = Form(...),
    state: str = Form(...),
    district: str = Form(...),
    jurisdiction_area: str = Form(...),
    employee_id: Optional[str] = Form(default=None),
    applicant_notes: Optional[str] = Form(default=None),
    official_id_card: UploadFile = File(...),
    employment_proof: UploadFile = File(...),
    authorization_letter: Optional[UploadFile] = File(default=None),
    current_user: Optional[User] = Depends(_optional_current_user),
    db: Session = Depends(get_db),
) -> OfficerApplicationApplicantResponse:
    return await officer_application_service.submit_application(
        db,
        full_name=full_name,
        official_email=official_email,
        password=password,
        contact_number=contact_number,
        designation=designation,
        department=department,
        office_location=office_location,
        state=state,
        district=district,
        jurisdiction_area=jurisdiction_area,
        employee_id=employee_id,
        applicant_notes=applicant_notes,
        official_id_card=official_id_card,
        employment_proof=employment_proof,
        authorization_letter=authorization_letter,
        current_user=current_user,
        request=request,
    )


@router.get(
    "/officer-applications/me",
    response_model=OfficerApplicationApplicantResponse,
    summary="Retrieve the authenticated applicant's officer application status",
)
def get_my_officer_application(
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> OfficerApplicationApplicantResponse:
    return officer_application_service.get_own_application(db, current_user=current_user)


@router.post(
    "/officer-applications/me/additional-info",
    response_model=OfficerApplicationApplicantResponse,
    summary="Submit requested additional information or supporting document",
)
async def submit_my_additional_info(
    request: Request,
    clarification_notes: Optional[str] = Form(default=None),
    supporting_document: Optional[UploadFile] = File(default=None),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> OfficerApplicationApplicantResponse:
    return await officer_application_service.submit_additional_information(
        db,
        current_user=current_user,
        clarification_notes=clarification_notes,
        supporting_document=supporting_document,
        request=request,
    )


# ---- Administrator Officer Application Review Endpoints ----


@router.get(
    "/admin/officer-applications",
    response_model=OfficerApplicationListResponse,
    summary="List officer verification applications (Admin only)",
)
def admin_list_officer_applications(
    status_filter: Optional[OfficerApplicationStatus] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OfficerApplicationListResponse:
    return officer_application_service.list_applications_admin(
        db, status_filter=status_filter, search=search, page=page, page_size=page_size
    )


@router.get(
    "/admin/officer-applications/{application_id}",
    response_model=OfficerApplicationAdminResponse,
    summary="Retrieve full officer application details and review history (Admin only)",
)
def admin_get_officer_application(
    application_id: int,
    _admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OfficerApplicationAdminResponse:
    return officer_application_service.get_application_admin(db, application_id=application_id)


@router.get(
    "/admin/officer-applications/{application_id}/documents/{document_id}",
    summary="Download a privately stored officer verification document (Admin only, audited)",
)
def admin_download_officer_document(
    application_id: int,
    document_id: int,
    request: Request,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> Response:
    content, doc = officer_application_service.retrieve_private_document_admin(
        db,
        application_id=application_id,
        document_id=document_id,
        acting_admin=admin_user,
        request=request,
    )
    return Response(
        content=content,
        media_type=doc.mime_type,
        headers={
            "Cache-Control": "private, no-store, max-age=0",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'attachment; filename="{doc.original_filename}"',
        },
    )


@router.post(
    "/admin/officer-applications/{application_id}/start-review",
    response_model=OfficerApplicationAdminResponse,
    summary="Transition application to UNDER_REVIEW (Admin only)",
)
def admin_start_review(
    application_id: int,
    payload: AdminReviewActionRequest,
    request: Request,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OfficerApplicationAdminResponse:
    return officer_application_service.transition_application_status_admin(
        db,
        application_id=application_id,
        target_status=OfficerApplicationStatus.UNDER_REVIEW,
        acting_admin=admin_user,
        reason=payload.reason,
        applicant_message=payload.applicant_message,
        request=request,
    )


@router.post(
    "/admin/officer-applications/{application_id}/approve",
    response_model=OfficerApplicationAdminResponse,
    summary="Approve an officer application under review (Admin only)",
)
def admin_approve_application(
    application_id: int,
    payload: AdminReviewActionRequest,
    request: Request,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OfficerApplicationAdminResponse:
    return officer_application_service.transition_application_status_admin(
        db,
        application_id=application_id,
        target_status=OfficerApplicationStatus.APPROVED,
        acting_admin=admin_user,
        reason=payload.reason,
        applicant_message=payload.applicant_message,
        request=request,
    )


@router.post(
    "/admin/officer-applications/{application_id}/reject",
    response_model=OfficerApplicationAdminResponse,
    summary="Reject an officer application under review (Admin only)",
)
def admin_reject_application(
    application_id: int,
    payload: AdminReviewActionRequest,
    request: Request,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OfficerApplicationAdminResponse:
    return officer_application_service.transition_application_status_admin(
        db,
        application_id=application_id,
        target_status=OfficerApplicationStatus.REJECTED,
        acting_admin=admin_user,
        reason=payload.reason,
        applicant_message=payload.applicant_message,
        request=request,
    )


@router.post(
    "/admin/officer-applications/{application_id}/request-info",
    response_model=OfficerApplicationAdminResponse,
    summary="Request additional information from an officer applicant (Admin only)",
)
def admin_request_additional_info(
    application_id: int,
    payload: AdminReviewActionRequest,
    request: Request,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OfficerApplicationAdminResponse:
    return officer_application_service.transition_application_status_admin(
        db,
        application_id=application_id,
        target_status=OfficerApplicationStatus.ADDITIONAL_INFORMATION_REQUIRED,
        acting_admin=admin_user,
        reason=payload.reason,
        applicant_message=payload.applicant_message,
        request=request,
    )


@router.post(
    "/admin/officer-applications/{application_id}/suspend",
    response_model=OfficerApplicationAdminResponse,
    summary="Suspend an approved government officer and revoke all active sessions (Admin only)",
)
def admin_suspend_officer(
    application_id: int,
    payload: AdminReviewActionRequest,
    request: Request,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OfficerApplicationAdminResponse:
    return officer_application_service.transition_application_status_admin(
        db,
        application_id=application_id,
        target_status=OfficerApplicationStatus.SUSPENDED,
        acting_admin=admin_user,
        reason=payload.reason,
        applicant_message=payload.applicant_message,
        request=request,
    )


@router.patch(
    "/admin/officer-applications/{application_id}/status",
    response_model=OfficerApplicationAdminResponse,
    summary="Perform a validated status transition on an officer application (Admin only)",
)
def admin_transition_application_status(
    application_id: int,
    payload: AdminStatusTransitionRequest,
    request: Request,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OfficerApplicationAdminResponse:
    return officer_application_service.transition_application_status_admin(
        db,
        application_id=application_id,
        target_status=payload.target_status,
        acting_admin=admin_user,
        reason=payload.reason,
        applicant_message=payload.applicant_message,
        request=request,
    )


# ---- Append-Only Security Audit Log Read Endpoint (Admin Only) ----


@router.get(
    "/admin/audit-logs",
    response_model=SecurityAuditLogListResponse,
    summary="Read append-only security audit events (Admin only)",
)
def admin_list_security_audit_logs(
    event_type: Optional[str] = Query(default=None, max_length=80),
    actor_user_id: Optional[int] = Query(default=None),
    outcome: Optional[str] = Query(default=None, max_length=24),
    search: Optional[str] = Query(default=None, max_length=120),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    _admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> SecurityAuditLogListResponse:
    conditions = []
    if event_type and event_type.strip():
        conditions.append(SecurityAuditLog.event_type == event_type.strip())
    if actor_user_id is not None:
        conditions.append(SecurityAuditLog.actor_user_id == actor_user_id)
    if outcome and outcome.strip():
        conditions.append(SecurityAuditLog.outcome == outcome.strip().upper())
    if date_from is not None:
        conditions.append(SecurityAuditLog.created_at >= date_from)
    if date_to is not None:
        conditions.append(SecurityAuditLog.created_at <= date_to)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                SecurityAuditLog.event_type.ilike(pattern),
                SecurityAuditLog.reason.ilike(pattern),
                SecurityAuditLog.request_id.ilike(pattern),
            )
        )

    total = db.scalar(select(func.count()).select_from(SecurityAuditLog).where(*conditions)) or 0
    rows = list(
        db.scalars(
            select(SecurityAuditLog)
            .where(*conditions)
            .order_by(SecurityAuditLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return SecurityAuditLogListResponse(
        items=[SecurityAuditLogResponse.model_validate(r) for r in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )
