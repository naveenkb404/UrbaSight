from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.officer_auth import OfficerApplicationStatus
from app.schemas.auth import UserResponse


class OfficerDocumentResponse(BaseModel):
    """Metadata for a privately stored officer verification document (never exposes storage paths)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    document_type: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    sha256_checksum: str
    created_at: datetime


class OfficerReviewHistoryResponse(BaseModel):
    """Immutable administrator review decision entry (Admin-only)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    previous_status: str
    new_status: str
    acting_admin_id: Optional[int] = None
    reason: str
    applicant_message: Optional[str] = None
    created_at: datetime


class OfficerApplicationApplicantResponse(BaseModel):
    """Applicant-safe view of an officer application (never exposes internal admin review reasons)."""

    id: int
    application_reference: str
    full_name: str
    official_email: str
    contact_number: str
    designation: str
    department: str
    office_location: str
    state: str
    district: str
    jurisdiction_area: str
    employee_id: Optional[str] = None
    status: OfficerApplicationStatus
    public_status_message: Optional[str] = None
    additional_info_request: Optional[str] = None
    submitted_at: datetime
    updated_at: datetime
    documents: List[OfficerDocumentResponse] = Field(default_factory=list)


class OfficerApplicationAdminResponse(OfficerApplicationApplicantResponse):
    """Administrator view of an officer application including review audit trail."""

    user_id: int
    applicant_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    reviewed_by_admin_id: Optional[int] = None
    reviews: List[OfficerReviewHistoryResponse] = Field(default_factory=list)


class OfficerApplicationListResponse(BaseModel):
    items: List[OfficerApplicationAdminResponse]
    total: int
    page: int
    page_size: int


class AdminReviewActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=5, max_length=2000)
    applicant_message: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 5:
            raise ValueError("Review reason must be at least 5 characters.")
        return cleaned

    @field_validator("applicant_message")
    @classmethod
    def clean_applicant_message(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned if cleaned else None


class AdminStatusTransitionRequest(AdminReviewActionRequest):
    target_status: OfficerApplicationStatus


class MFAEnrollResponse(BaseModel):
    issuer: str
    account_name: str
    manual_setup_key: str
    otpauth_uri: str
    qr_code_data_uri: str
    message: str


class MFACodeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=12)


class MFARecoveryCodeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recovery_code: str = Field(min_length=8, max_length=32)


class MFAConfirmResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    mfa_enabled: bool = True
    recovery_codes: List[str]
    recovery_codes_warning: str = (
        "Store these single-use recovery codes in a secure offline location now. "
        "They will not be displayed again."
    )
    user: UserResponse


class MFAVerifyResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    mfa_verified: bool = True
    remaining_recovery_codes: Optional[int] = None
    user: UserResponse


class MFARecoveryRegenerateResponse(BaseModel):
    recovery_codes: List[str]
    warning: str = (
        "Previous unused recovery codes have been invalidated. Store these new codes securely; "
        "they will not be shown again."
    )


class AdminMFAResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=5, max_length=1000)


class AdminMFAResetResponse(BaseModel):
    user_id: int
    mfa_reset: bool
    revoked_sessions: int
    message: str


class UserSessionItemResponse(BaseModel):
    id: int
    jti_prefix: str
    mfa_verified: bool
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    created_at: datetime
    expires_at: datetime
    last_activity_at: datetime
    revoked_at: Optional[datetime] = None
    revocation_reason: Optional[str] = None
    is_current: bool = False
    is_active: bool = True


class UserSessionListResponse(BaseModel):
    items: List[UserSessionItemResponse]
    total: int


class SessionRevokeResponse(BaseModel):
    revoked: bool
    revoked_count: int = 1
    message: str


class SecurityAuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    actor_user_id: Optional[int] = None
    target_user_id: Optional[int] = None
    target_application_id: Optional[int] = None
    outcome: Literal["SUCCESS", "FAILURE", "DENIED"]
    reason: Optional[str] = None
    metadata_json: Dict[str, Any]
    request_id: Optional[str] = None
    ip_address: Optional[str] = None
    created_at: datetime


class SecurityAuditLogListResponse(BaseModel):
    items: List[SecurityAuditLogResponse]
    total: int
    page: int
    page_size: int
