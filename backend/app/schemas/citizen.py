from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.project import PublicProjectResponse


def _clean_opt(val: Optional[str]) -> Optional[str]:
    if val is None:
        return None
    cleaned = val.strip()
    return cleaned if cleaned else None


class CitizenPreferenceUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: Optional[str] = Field(default=None, max_length=100)
    district: Optional[str] = Field(default=None, max_length=100)
    city: Optional[str] = Field(default=None, max_length=100)
    ward: Optional[str] = Field(default=None, max_length=120)
    pincode: Optional[str] = Field(default=None, max_length=16)
    preferred_categories: List[str] = Field(default_factory=list, max_length=12)

    @field_validator("state", "district", "city", "ward", "pincode")
    @classmethod
    def normalize_optional(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @field_validator("preferred_categories")
    @classmethod
    def normalize_categories(cls, items: List[str]) -> List[str]:
        cleaned = []
        seen = set()
        for raw in items:
            c = raw.strip()
            if c and c.lower() not in seen:
                seen.add(c.lower())
                cleaned.append(c[:60])
        return cleaned


class CitizenPreferenceResponse(BaseModel):
    user_id: int
    state: Optional[str] = None
    district: Optional[str] = None
    city: Optional[str] = None
    ward: Optional[str] = None
    pincode: Optional[str] = None
    preferred_categories: List[str] = Field(default_factory=list)
    last_alerts_read_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class SavedProjectItemResponse(BaseModel):
    saved_id: int
    project_id: int
    saved_at: datetime
    project: PublicProjectResponse


class SavedProjectListResponse(BaseModel):
    items: List[SavedProjectItemResponse]
    total: int


class SavedProjectActionResponse(BaseModel):
    project_id: int
    saved: bool
    message: str


class CitizenAlertItemResponse(BaseModel):
    alert_id: str
    source: Literal["SAVED_PROJECT", "LOCALITY_MATCH"]
    project_id: int
    project_code: str
    project_name: str
    project_status: str
    reported_progress: float
    district: str
    state: str
    summary: str
    updated_at: datetime
    is_read: bool


class CitizenAlertsResponse(BaseModel):
    items: List[CitizenAlertItemResponse]
    total: int
    unread_count: int
    last_alerts_read_at: Optional[datetime] = None
    alerts_basis_note: str = (
        "Alerts reflect actual recorded updates on your saved projects and preferred locality. "
        "No synthetic or speculative alerts are generated."
    )


class CitizenDashboardResponse(BaseModel):
    preferences: CitizenPreferenceResponse
    saved_projects: List[SavedProjectItemResponse]
    saved_count: int
    locality_projects: List[PublicProjectResponse]
    locality_projects_total: int
    recent_alerts: List[CitizenAlertItemResponse]
    unread_alerts_count: int
