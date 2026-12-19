from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

EvidenceType = Literal[
    "construction_photo",
    "infrastructure_photo",
    "before_photo",
    "after_photo",
    "progress_photo",
    "completion_photo",
    "supporting_document",
]

ProcessingStatus = Literal["UPLOADED", "VALIDATED", "PROCESSING", "ANALYZED", "FAILED"]
VerificationStatus = Literal["PENDING_REVIEW", "VERIFIED", "REJECTED", "NEEDS_FOLLOW_UP"]
ReviewDecision = Literal["VERIFIED", "REJECTED", "NEEDS_FOLLOW_UP"]
ImageQualityLevel = Literal["GOOD", "ACCEPTABLE", "LOW_QUALITY", "UNUSABLE", "NOT_APPLICABLE"]
ProgressConsistencyStatus = Literal[
    "CONSISTENT_WITH_REPORTED_PROGRESS",
    "POTENTIAL_INCONSISTENCY",
    "INSUFFICIENT_EVIDENCE",
    "REQUIRES_HUMAN_REVIEW",
]


class EvidenceItemResponse(BaseModel):
    """Evidence metadata record (never exposes filesystem paths or internal storage identifiers)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    evidence_uid: str
    project_id: int
    submitted_by_user_id: Optional[int] = None
    evidence_type: str
    title: Optional[str] = None
    notes: Optional[str] = None
    original_filename: str
    mime_type: str
    file_size_bytes: int
    sha256_checksum: str
    capture_timestamp: Optional[datetime] = None
    capture_latitude: Optional[Decimal] = None
    capture_longitude: Optional[Decimal] = None
    processing_status: str
    verification_status: str
    is_archived: bool
    uploaded_at: datetime
    updated_at: datetime


class EvidenceListResponse(BaseModel):
    items: List[EvidenceItemResponse]
    total: int
    page: int
    page_size: int


class EvidenceFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    finding_code: str
    severity: str
    title: str
    explanation: str
    supporting_metrics: Optional[Dict[str, Any]] = None
    created_at: datetime


class EvidenceAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    evidence_id: int
    pipeline_status: str
    image_quality: Optional[str] = None
    quality_score: Optional[Decimal] = None
    quality_explanation: Optional[str] = None
    image_width: Optional[int] = None
    image_height: Optional[int] = None
    blur_score: Optional[Decimal] = None
    brightness_mean: Optional[Decimal] = None
    contrast_std: Optional[Decimal] = None
    exif_metadata: Optional[Dict[str, Any]] = None
    predicted_category: Optional[str] = None
    classification_confidence: Optional[Decimal] = None
    model_info: Optional[str] = None
    classification_explanation: Optional[str] = None
    comparison_summary: Optional[Dict[str, Any]] = None
    pipeline_stages: Optional[List[Dict[str, Any]]] = None
    error_message: Optional[str] = None
    findings: List[EvidenceFindingResponse] = []
    analyzed_at: datetime
    analysis_disclaimer: str = (
        "Automated VisionVerify analysis supports human inspection and cannot independently "
        "verify project completion or prove wrongdoing."
    )


class EvidenceReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: ReviewDecision
    review_notes: str = Field(min_length=5, max_length=2000)

    @field_validator("review_notes")
    @classmethod
    def clean_notes(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Review notes must be at least 5 characters.")
        return cleaned


class EvidenceReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    evidence_id: int
    reviewer_user_id: Optional[int] = None
    decision: str
    review_notes: str
    reviewed_at: datetime


class EvidenceArchiveResponse(BaseModel):
    id: int
    evidence_uid: str
    is_archived: bool
    message: str


class ProjectVisionSummaryResponse(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    total_evidence: int
    analyzed_count: int
    pending_review_count: int
    verified_count: int
    rejected_count: int
    needs_follow_up_count: int
    duplicate_or_similar_count: int
    low_quality_or_unusable_count: int
    before_after_available: bool
    before_after_comparison: Optional[Dict[str, Any]] = None
    evidence_items: List[EvidenceItemResponse]
    evaluated_at: datetime


class ProgressComparisonResponse(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    reported_progress: Decimal
    pulse_timeline_condition: str
    total_active_evidence: int
    verified_evidence_count: int
    analyzed_image_count: int
    consistency_status: ProgressConsistencyStatus
    reliability_note: str
    findings: List[Dict[str, Any]]
    explanation: str
    recommended_actions: List[str]
    evidence_references: List[Dict[str, Any]]
    analysis_disclaimer: str
    evaluated_at: datetime
