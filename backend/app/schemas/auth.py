from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole


def _validate_password_strength(password: str) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not any(ch.isupper() for ch in password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not any(ch.islower() for ch in password):
        raise ValueError("Password must include at least one lowercase letter.")
    if not any(ch.isdigit() for ch in password):
        raise ValueError("Password must include at least one digit.")
    return password


class CitizenRegisterRequest(BaseModel):
    """Public citizen self-registration payload (role is strictly assigned server-side)."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class LoginRequest(BaseModel):
    """Email and password login payload."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class OfficialAccountCreateRequest(BaseModel):
    """Administrator-only payload for provisioning a Government Official account."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    is_active: bool = True
    is_verified: bool = True

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class UserStatusUpdateRequest(BaseModel):
    """Administrator payload for activating/deactivating or verifying user accounts."""

    model_config = ConfigDict(extra="forbid")

    is_active: bool
    is_verified: Optional[bool] = None


class UserResponse(BaseModel):
    """Public-safe user representation (never exposes hashed_password)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    role: UserRole
    is_active: bool
    is_verified: bool
    officer_status: Optional[str] = None
    mfa_required: bool = False
    mfa_enabled: bool = False

    @field_validator("mfa_required", "mfa_enabled", mode="before")
    @classmethod
    def coerce_bool_default(cls, v) -> bool:
        return bool(v)
    jurisdiction_state: Optional[str] = None
    jurisdiction_district: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime] = None


class TokenResponse(BaseModel):
    """JWT access token or pre-MFA challenge response."""

    access_token: str = ""
    token_type: str = "bearer"
    expires_in: int = 0
    mfa_status: str = "NONE"
    mfa_token: Optional[str] = None
    user: UserResponse


class LogoutResponse(BaseModel):
    """Logout acknowledgement."""

    message: str
