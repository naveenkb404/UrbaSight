from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.risk_fusion_config import RISK_FUSION_DISCLAIMER
from app.schemas.risk_fusion import (
    CorrelatedFindingGroup,
    DimensionScoreDetail,
    DuplicateSignalRecord,
    NormalizedRiskSignal,
    RiskAssessmentResponse,
)

AuditReviewStatus = Literal[
    "PENDING_REVIEW",
    "UNDER_INVESTIGATION",
    "ADDITIONAL_INFORMATION_REQUIRED",
    "REVIEWED",
    "CLOSED",
]
TimelineActorType = Literal["AUTOMATED_ANALYTICS", "HUMAN_REVIEWER"]
TimelineHistoryStatus = Literal["AVAILABLE", "INSUFFICIENT_HISTORY"]


class InvestigationRecommendation(BaseModel):
    recommendation_id: str
    priority: Literal["HIGH", "MEDIUM", "LOW"]
    category: str
    action: str
    rationale: str
    source_engines: List[str]
    linked_signal_ids: List[str]


class EvidenceSupportItem(BaseModel):
    signal_id: str
    source_engine: str
    finding_type: str
    severity: str
    evidence_quality: str
    is_verified: bool
    observation: str
    explanation: str
    supporting_references: Dict[str, Any] = Field(default_factory=dict)


class ProjectExplanationResponse(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    assessment_uid: str
    version_number: int
    overall_risk_score: Optional[float] = None
    risk_classification: str
    confidence_score: float
    confidence_level: str
    data_coverage_pct: float
    evidence_verification_pct: Optional[float] = None

    why_flagged_summary: str
    main_contributing_dimensions: List[DimensionScoreDetail]
    highest_impact_signals: List[NormalizedRiskSignal]
    supporting_evidence: List[EvidenceSupportItem]
    uncertain_or_unverified_indicators: List[str]
    missing_information: List[str]
    correlated_observations: List[CorrelatedFindingGroup]
    duplicate_signals_excluded: List[DuplicateSignalRecord]
    contributing_engines: List[str]
    explanation_method: str = "DETERMINISTIC_TEMPLATE_V1"
    disclaimer: str = RISK_FUSION_DISCLAIMER
    generated_at: datetime


class ProjectRecommendationsResponse(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    assessment_uid: str
    recommendations: List[InvestigationRecommendation]
    disclaimer: str = RISK_FUSION_DISCLAIMER
    generated_at: datetime


class TimelineEventItem(BaseModel):
    event_id: str
    event_type: Literal[
        "ASSESSMENT_CREATED",
        "CLASSIFICATION_CHANGED",
        "EVIDENCE_SUBMITTED",
        "EVIDENCE_REVIEWED",
        "HUMAN_AUDIT_REVIEW",
    ]
    actor_type: TimelineActorType
    title: str
    summary: str
    details: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime


class ProjectTimelineResponse(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    history_status: TimelineHistoryStatus
    assessment_versions_count: int
    events: List[TimelineEventItem]
    disclaimer: str = RISK_FUSION_DISCLAIMER
    generated_at: datetime


class AuditReviewCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: AuditReviewStatus
    rationale: str = Field(min_length=10, max_length=2000)
    investigation_notes: Optional[str] = Field(default=None, max_length=4000)
    flagged_finding_ids: List[str] = Field(default_factory=list)
    requested_documentation: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("rationale")
    @classmethod
    def clean_rationale(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 10:
            raise ValueError("Review rationale must be at least 10 characters.")
        return cleaned


class AuditReviewUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: Optional[AuditReviewStatus] = None
    rationale: str = Field(min_length=10, max_length=2000)
    investigation_notes: Optional[str] = Field(default=None, max_length=4000)
    flagged_finding_ids: Optional[List[str]] = None
    requested_documentation: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("rationale")
    @classmethod
    def clean_rationale(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 10:
            raise ValueError("Updated review rationale must be at least 10 characters.")
        return cleaned


class AuditReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    assessment_id: Optional[int] = None
    reviewer_user_id: Optional[int] = None
    reviewer_name: str
    reviewer_role: str
    review_status: AuditReviewStatus
    rationale: str
    investigation_notes: Optional[str] = None
    flagged_finding_ids: List[str] = Field(default_factory=list)
    requested_documentation: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AuditReviewListResponse(BaseModel):
    project_id: int
    project_code: str
    total: int
    latest_status: Optional[AuditReviewStatus] = None
    items: List[AuditReviewResponse]


class ExplainAuditDossierResponse(BaseModel):
    assessment: RiskAssessmentResponse
    explanation: ProjectExplanationResponse
    recommendations: List[InvestigationRecommendation]
    timeline: ProjectTimelineResponse
    latest_review: Optional[AuditReviewResponse] = None
    total_reviews: int
    disclaimer: str = RISK_FUSION_DISCLAIMER
    generated_at: datetime
