from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.core.risk_fusion_config import RISK_FUSION_DISCLAIMER

SourceEngine = Literal[
    "PROJECT_PULSE",
    "FAIR_COST",
    "GEO_TEMPORAL",
    "VISION_VERIFY",
    "NETWORK_GUARD",
    "TERRA_VERIFY",
]
RiskDimensionKey = Literal[
    "PROJECT_EXECUTION",
    "FINANCIAL",
    "GEOGRAPHICAL",
    "EVIDENCE_VERIFICATION",
    "NETWORK_RELATIONSHIPS",
    "DATA_RELIABILITY",
]
NormalizedSeverity = Literal["INSUFFICIENT_DATA", "INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"]
EvidenceQualityType = Literal[
    "VERIFIED_EVIDENCE",
    "ANALYTICAL_OBSERVATION",
    "UNVERIFIED_OBSERVATION",
    "INSUFFICIENT_INFORMATION",
]
RiskClassification = Literal["INSUFFICIENT_DATA", "LOW", "MODERATE", "HIGH", "CRITICAL"]
ConfidenceLevel = Literal["LOW", "MODERATE", "HIGH"]


class NormalizedRiskSignal(BaseModel):
    signal_id: str
    project_id: int
    source_engine: SourceEngine
    dimension: RiskDimensionKey
    finding_type: str
    severity: NormalizedSeverity
    confidence: Optional[float] = None
    evidence_quality: EvidenceQualityType
    observation: str
    explanation: str
    supporting_references: Dict[str, Any] = Field(default_factory=dict)
    source_timestamp: datetime
    data_completeness: Dict[str, Any] = Field(default_factory=dict)
    is_verified: bool = False
    requires_human_review: bool = True
    is_duplicate_excluded: bool = False
    duplicate_reason: Optional[str] = None


class DimensionScoreDetail(BaseModel):
    dimension: RiskDimensionKey
    label: str
    configured_weight_pct: float
    effective_weight_pct: Optional[float] = None
    available: bool
    raw_score: Optional[float] = None
    weighted_contribution: Optional[float] = None
    signal_count: int = 0
    excluded_duplicate_count: int = 0
    status: Literal["AVAILABLE", "UNAVAILABLE"]
    rationale: str


class CorrelatedFindingGroup(BaseModel):
    correlation_code: str
    title: str
    severity: Literal["LOW", "MEDIUM", "HIGH"]
    source_engines: List[SourceEngine]
    signal_ids: List[str]
    rationale: str
    interpretation: str


class DuplicateSignalRecord(BaseModel):
    excluded_signal_id: str
    retained_signal_id: str
    source_engine: SourceEngine
    finding_type: str
    reason: str


class RiskAssessmentResponse(BaseModel):
    assessment_id: int
    assessment_uid: str
    project_id: int
    project_code: str
    project_name: str
    version_number: int
    scoring_config_version: str

    overall_risk_score: Optional[float] = None
    risk_classification: RiskClassification
    confidence_score: float
    confidence_level: ConfidenceLevel
    data_coverage_pct: float
    evidence_verification_pct: Optional[float] = None
    partial_coverage_disclosed: bool

    available_dimensions: List[RiskDimensionKey]
    unavailable_dimensions: List[RiskDimensionKey]
    dimension_scores: List[DimensionScoreDetail]
    contributing_engines: List[SourceEngine]
    contributing_signal_ids: List[str]
    signals: List[NormalizedRiskSignal]
    correlated_groups: List[CorrelatedFindingGroup]
    duplicate_signals_excluded: List[DuplicateSignalRecord]
    missing_information: List[str]
    recommended_priorities: List[str]
    methodology_summary: Dict[str, Any]
    disclaimer: str = RISK_FUSION_DISCLAIMER
    assessed_at: datetime


class RiskAssessmentHistoryItem(BaseModel):
    assessment_id: int
    assessment_uid: str
    version_number: int
    scoring_config_version: str
    overall_risk_score: Optional[float] = None
    risk_classification: RiskClassification
    confidence_score: float
    confidence_level: ConfidenceLevel
    data_coverage_pct: float
    evidence_verification_pct: Optional[float] = None
    contributing_engines: List[str]
    signal_count: int
    correlation_count: int
    is_latest: bool
    assessed_at: datetime


class RiskAssessmentHistoryResponse(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    total_versions: int
    items: List[RiskAssessmentHistoryItem]


class PortfolioRiskItem(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    district: str
    state: str
    project_category: str
    assessment_uid: str
    version_number: int
    overall_risk_score: Optional[float] = None
    risk_classification: RiskClassification
    confidence_score: float
    confidence_level: ConfidenceLevel
    data_coverage_pct: float
    evidence_verification_pct: Optional[float] = None
    correlation_count: int
    missing_info_count: int
    latest_review_status: Optional[str] = None
    assessed_at: datetime


class RiskFusionPortfolioResponse(BaseModel):
    items: List[PortfolioRiskItem]
    total: int
    page: int
    page_size: int
    disclaimer: str = RISK_FUSION_DISCLAIMER
    evaluated_at: datetime


class RiskFusionSummaryResponse(BaseModel):
    total_projects: int
    assessed_projects: int
    insufficient_data_count: int
    low_risk_count: int
    moderate_risk_count: int
    high_risk_count: int
    critical_risk_count: int
    high_priority_count: int
    projects_requiring_info_count: int
    avg_data_coverage_pct: Optional[float] = None
    avg_confidence_score: Optional[float] = None
    dimension_averages: Dict[str, Optional[float]]
    priority_projects: List[PortfolioRiskItem]
    recent_assessments: List[PortfolioRiskItem]
    scoring_config_version: str
    disclaimer: str = RISK_FUSION_DISCLAIMER
    evaluated_at: datetime


class RiskDimensionsConfigResponse(BaseModel):
    scoring_config_version: str
    dimensions: List[Dict[str, Any]]
    classification_thresholds: Dict[str, List[float]]
    confidence_thresholds: Dict[str, List[float]]
    min_coverage_pct_for_scoring: float
    min_available_dimensions_for_scoring: int
    disclaimer: str = RISK_FUSION_DISCLAIMER


class PortfolioCorrelationItem(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    assessment_uid: str
    correlation: CorrelatedFindingGroup


class RiskCorrelationsListResponse(BaseModel):
    items: List[PortfolioCorrelationItem]
    total: int
    page: int
    page_size: int
    disclaimer: str = RISK_FUSION_DISCLAIMER
    evaluated_at: datetime
