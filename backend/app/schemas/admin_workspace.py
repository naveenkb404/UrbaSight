from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.officer_auth import AdminInvitationStatus
from app.schemas.auth import UserResponse, _validate_password_strength
from app.schemas.officer_auth import (
    OfficerApplicationAdminResponse,
    SecurityAuditLogResponse,
)


class StepUpStatusResponse(BaseModel):
    step_up_verified: bool
    verified_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    window_minutes: int


class AdminOverviewResponse(BaseModel):
    pending_applications: int
    under_review_applications: int
    additional_info_applications: int
    approved_officers: int
    rejected_applications: int
    suspended_officers: int
    active_admin_invitations: int
    active_sessions: int
    total_users: int
    auth_failures_24h: int
    mfa_events_24h: int
    session_revocations_24h: int
    recent_applications: List[OfficerApplicationAdminResponse]
    recent_security_events: List[SecurityAuditLogResponse]


class AdminInvitationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipient_email: EmailStr
    recipient_full_name: str = Field(min_length=2, max_length=150)
    intended_role: Literal["admin"] = "admin"
    expires_in_hours: int = Field(default=24, ge=1, le=72)
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("recipient_email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("recipient_full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Recipient full name must be at least 2 characters.")
        return cleaned

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class AdminInvitationItemResponse(BaseModel):
    """Public-safe invitation metadata (never exposes token_hash or raw token)."""

    id: int
    recipient_email: str
    recipient_full_name: str
    intended_role: str
    issuing_admin_id: Optional[int] = None
    issuing_admin_email: Optional[str] = None
    accepted_by_user_id: Optional[int] = None
    status: AdminInvitationStatus
    delivery_status: str
    notes: Optional[str] = None
    created_at: datetime
    expires_at: datetime
    used_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    revocation_reason: Optional[str] = None


class AdminInvitationCreateResponse(BaseModel):
    invitation: AdminInvitationItemResponse
    delivery_status: str
    delivery_note: str
    dev_acceptance_url: Optional[str] = None


class AdminInvitationListResponse(BaseModel):
    items: List[AdminInvitationItemResponse]
    total: int
    page: int
    page_size: int


class AdminInvitationRevokeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=5, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 5:
            raise ValueError("Revocation reason must be at least 5 characters.")
        return cleaned


class AdminInvitationVerifyResponse(BaseModel):
    valid: bool
    recipient_email: str
    recipient_full_name: str
    intended_role: str
    status: AdminInvitationStatus
    expires_at: datetime


class AdminInvitationAcceptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=256)
    recipient_email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("recipient_email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class AdminInvitationAcceptResponse(BaseModel):
    user: UserResponse
    mfa_status: Literal["ENROLLMENT_REQUIRED"] = "ENROLLMENT_REQUIRED"
    mfa_token: str
    expires_in: int
    message: str


class AdminUserListItemResponse(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    is_active: bool
    is_verified: bool
    officer_status: Optional[str] = None
    mfa_required: bool
    mfa_enabled: bool
    jurisdiction_state: Optional[str] = None
    jurisdiction_district: Optional[str] = None
    is_permanent_admin: bool = False
    active_sessions_count: int = 0
    created_at: datetime
    last_login: Optional[datetime] = None


class AdminUserListResponse(BaseModel):
    items: List[AdminUserListItemResponse]
    total: int
    page: int
    page_size: int


class AdminUserDetailResponse(AdminUserListItemResponse):
    updated_at: datetime
    latest_officer_application: Optional[OfficerApplicationAdminResponse] = None
    recent_audit_events: List[SecurityAuditLogResponse] = Field(default_factory=list)


class AdminUserStatusChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool
    reason: str = Field(min_length=5, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 5:
            raise ValueError("Reason must be at least 5 characters.")
        return cleaned


class AdminSessionItemResponse(BaseModel):
    id: int
    user_id: int
    user_email: str
    user_full_name: str
    user_role: str
    mfa_verified: bool
    step_up_verified_at: Optional[datetime] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    created_at: datetime
    expires_at: datetime
    last_activity_at: datetime
    revoked_at: Optional[datetime] = None
    revocation_reason: Optional[str] = None
    is_current: bool = False
    is_active: bool = True


class AdminSessionListResponse(BaseModel):
    items: List[AdminSessionItemResponse]
    total: int
    page: int
    page_size: int
