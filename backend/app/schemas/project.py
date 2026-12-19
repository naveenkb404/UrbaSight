from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SortableProjectField = Literal[
    "created_at",
    "updated_at",
    "project_code",
    "project_name",
    "sanctioned_amount",
    "expenditure_amount",
    "reported_progress",
    "expected_completion_date",
]
SortOrder = Literal["asc", "desc"]


def _clean_required_text(value: str, field_label: str, min_len: int = 2) -> str:
    cleaned = value.strip()
    if len(cleaned) < min_len:
        raise ValueError(f"{field_label} must be at least {min_len} characters.")
    return cleaned


def _clean_optional_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class ProjectCreateRequest(BaseModel):
    """Payload for creating a new public infrastructure project."""

    model_config = ConfigDict(extra="forbid")

    project_code: str = Field(min_length=2, max_length=32)
    project_name: str = Field(min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, max_length=4000)
    project_category: str = Field(min_length=2, max_length=120)
    contractor_name: Optional[str] = Field(default=None, max_length=255)
    implementing_authority: Optional[str] = Field(default=None, max_length=255)

    project_location: str = Field(min_length=2, max_length=255)
    latitude: Optional[Decimal] = Field(default=None, ge=Decimal("-90"), le=Decimal("90"))
    longitude: Optional[Decimal] = Field(default=None, ge=Decimal("-180"), le=Decimal("180"))
    district: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    city: Optional[str] = Field(default=None, max_length=100)
    local_area: Optional[str] = Field(default=None, max_length=120)
    pincode: Optional[str] = Field(default=None, max_length=16)

    sanctioned_amount: Decimal = Field(ge=Decimal("0"))
    expenditure_amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    start_date: Optional[date] = None
    expected_completion_date: Optional[date] = None
    reported_progress: Decimal = Field(
        default=Decimal("0.00"), ge=Decimal("0"), le=Decimal("100")
    )
    project_status: str = Field(default="Sanctioned", min_length=2, max_length=64)

    @field_validator("project_code")
    @classmethod
    def normalize_project_code(cls, value: str) -> str:
        cleaned = _clean_required_text(value, "project_code", 2).upper()
        if " " in cleaned:
            raise ValueError("project_code must not contain spaces.")
        return cleaned

    @field_validator("project_name", "project_category", "project_location", "district", "state", "project_status")
    @classmethod
    def clean_required_fields(cls, value: str) -> str:
        return _clean_required_text(value, "field", 2)

    @field_validator("description", "contractor_name", "implementing_authority", "city", "local_area", "pincode")
    @classmethod
    def clean_optional_fields(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional_text(value)

    @model_validator(mode="after")
    def validate_dates_and_coordinates(self) -> "ProjectCreateRequest":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Both latitude and longitude must be provided together.")
        if (
            self.start_date is not None
            and self.expected_completion_date is not None
            and self.expected_completion_date < self.start_date
        ):
            raise ValueError("expected_completion_date cannot be earlier than start_date.")
        return self


class ProjectUpdateRequest(BaseModel):
    """Partial update payload for an existing project."""

    model_config = ConfigDict(extra="forbid")

    project_code: Optional[str] = Field(default=None, min_length=2, max_length=32)
    project_name: Optional[str] = Field(default=None, min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, max_length=4000)
    project_category: Optional[str] = Field(default=None, min_length=2, max_length=120)
    contractor_name: Optional[str] = Field(default=None, max_length=255)
    implementing_authority: Optional[str] = Field(default=None, max_length=255)

    project_location: Optional[str] = Field(default=None, min_length=2, max_length=255)
    latitude: Optional[Decimal] = Field(default=None, ge=Decimal("-90"), le=Decimal("90"))
    longitude: Optional[Decimal] = Field(default=None, ge=Decimal("-180"), le=Decimal("180"))
    district: Optional[str] = Field(default=None, min_length=2, max_length=100)
    state: Optional[str] = Field(default=None, min_length=2, max_length=100)
    city: Optional[str] = Field(default=None, max_length=100)
    local_area: Optional[str] = Field(default=None, max_length=120)
    pincode: Optional[str] = Field(default=None, max_length=16)

    sanctioned_amount: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    expenditure_amount: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    start_date: Optional[date] = None
    expected_completion_date: Optional[date] = None
    reported_progress: Optional[Decimal] = Field(
        default=None, ge=Decimal("0"), le=Decimal("100")
    )
    project_status: Optional[str] = Field(default=None, min_length=2, max_length=64)

    @field_validator("project_code")
    @classmethod
    def normalize_project_code(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = _clean_required_text(value, "project_code", 2).upper()
        if " " in cleaned:
            raise ValueError("project_code must not contain spaces.")
        return cleaned

    @field_validator("project_name", "project_category", "project_location", "district", "state", "project_status")
    @classmethod
    def clean_non_empty(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return _clean_required_text(value, "field", 2)

    @field_validator("description", "contractor_name", "implementing_authority", "city", "local_area", "pincode")
    @classmethod
    def clean_optional_fields(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional_text(value)


class ProjectResponse(BaseModel):
    """Full project response for authorized administrative/official users."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_code: str
    project_name: str
    description: Optional[str] = None
    project_category: str
    contractor_name: Optional[str] = None
    implementing_authority: Optional[str] = None

    project_location: str
    latitude: Optional[Decimal] = None
    longitude: Optional[Decimal] = None
    district: str
    state: str
    city: Optional[str] = None
    local_area: Optional[str] = None
    pincode: Optional[str] = None

    sanctioned_amount: Decimal
    expenditure_amount: Decimal
    start_date: Optional[date] = None
    expected_completion_date: Optional[date] = None
    reported_progress: Decimal
    project_status: str

    is_archived: bool
    archived_at: Optional[datetime] = None
    created_by_user_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class PublicProjectResponse(BaseModel):
    """Public transparency project representation for citizens."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_code: str
    project_name: str
    description: Optional[str] = None
    project_category: str
    implementing_authority: Optional[str] = None

    project_location: str
    latitude: Optional[Decimal] = None
    longitude: Optional[Decimal] = None
    district: str
    state: str
    city: Optional[str] = None
    local_area: Optional[str] = None
    pincode: Optional[str] = None

    sanctioned_amount: Decimal
    expenditure_amount: Decimal
    start_date: Optional[date] = None
    expected_completion_date: Optional[date] = None
    reported_progress: Decimal
    project_status: str
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(BaseModel):
    """Paginated list of projects for authenticated users."""

    items: List[ProjectResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class PublicProjectListResponse(BaseModel):
    """Paginated list of public transparency projects."""

    items: List[PublicProjectResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ProjectArchiveResponse(BaseModel):
    """Response confirming safe project archival."""

    id: int
    project_code: str
    is_archived: bool
    archived_at: datetime
    message: str
