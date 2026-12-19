from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

NodeType = Literal["PROJECT", "CONTRACTOR", "IMPLEMENTING_AUTHORITY", "DISTRICT"]
RelationshipType = Literal[
    "EXECUTES",
    "IMPLEMENTS",
    "LOCATED_IN",
    "SHARES_CONTRACTOR",
    "SHARES_AUTHORITY",
    "GEOGRAPHICALLY_NEAR",
]
NetworkFindingType = Literal[
    "HIGH_CONTRACTOR_PROJECT_CONCENTRATION",
    "REPEATED_CONTRACTOR_AUTHORITY_ASSOCIATION",
    "MULTI_DISTRICT_CONTRACTOR_CONCENTRATION",
    "FINANCIAL_ANOMALY_CLUSTER",
    "DELAYED_PROJECT_NETWORK",
    "UNUSUAL_PROJECT_RELATIONSHIP_PATTERN",
    "INSUFFICIENT_NETWORK_DATA",
]
NetworkSeverity = Literal["INFO", "LOW", "MEDIUM", "HIGH"]
NetworkAnalysisStatus = Literal["AVAILABLE", "PARTIAL_DATA", "INSUFFICIENT_DATA"]

NETWORK_GUARD_DISCLAIMER = (
    "NetworkGuard findings are deterministic entity relationship and statistical concentration "
    "indicators intended to support human audit review. High project participation, repeated "
    "contractor-authority associations, or shared networks are not proof of collusion, "
    "misconduct, or fraud."
)


class NetworkEntityRef(BaseModel):
    entity_id: str
    entity_type: NodeType
    name: str


class NetworkNode(BaseModel):
    node_id: str
    node_type: NodeType
    label: str
    degree: int
    connected_project_ids: List[int] = Field(default_factory=list)
    metrics: Dict[str, Any] = Field(default_factory=dict)


class NetworkRelationship(BaseModel):
    relationship_id: str
    relationship_type: RelationshipType
    source_node_id: str
    target_node_id: str
    source_label: str
    target_label: str
    weight: int = 1
    supporting_project_ids: List[int] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class NetworkDataCompleteness(BaseModel):
    total_projects: int
    projects_with_contractor: int
    projects_missing_contractor: int
    projects_with_authority: int
    projects_missing_authority: int
    contractor_completeness_pct: Optional[float] = None
    authority_completeness_pct: Optional[float] = None


class NetworkGuardFinding(BaseModel):
    finding_id: str
    finding_type: NetworkFindingType
    severity: NetworkSeverity
    title: str
    related_entities: List[NetworkEntityRef] = Field(default_factory=list)
    related_project_ids: List[int] = Field(default_factory=list)
    supporting_observations: Dict[str, Any] = Field(default_factory=dict)
    calculation_methodology: str
    explanation: str
    data_completeness: Dict[str, Any] = Field(default_factory=dict)
    recommended_actions: List[str] = Field(default_factory=list)
    disclaimer: str = NETWORK_GUARD_DISCLAIMER


class ContractorSummaryItem(BaseModel):
    contractor_id: str
    contractor_name: str
    project_count: int
    portfolio_share_pct: float
    total_sanctioned: float
    total_expenditure: float
    avg_reported_progress: Optional[float] = None
    district_count: int
    districts: List[str] = Field(default_factory=list)
    authority_count: int
    authorities: List[str] = Field(default_factory=list)
    delayed_project_count: int
    financial_anomaly_count: int
    project_ids: List[int] = Field(default_factory=list)
    project_codes: List[str] = Field(default_factory=list)


class ContractorListResponse(BaseModel):
    analysis_status: NetworkAnalysisStatus
    items: List[ContractorSummaryItem]
    total: int
    page: int
    page_size: int
    data_completeness: NetworkDataCompleteness
    disclaimer: str = NETWORK_GUARD_DISCLAIMER
    evaluated_at: datetime


class ContractorProjectRef(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    project_category: str
    district: str
    state: str
    implementing_authority: Optional[str] = None
    sanctioned_amount: float
    expenditure_amount: float
    reported_progress: float
    pulse_condition: str
    fair_cost_classification: str


class ContractorDetailResponse(BaseModel):
    contractor: ContractorSummaryItem
    projects: List[ContractorProjectRef]
    authority_associations: List[Dict[str, Any]]
    findings: List[NetworkGuardFinding]
    disclaimer: str = NETWORK_GUARD_DISCLAIMER
    evaluated_at: datetime


class AuthoritySummaryItem(BaseModel):
    authority_id: str
    authority_name: str
    project_count: int
    portfolio_share_pct: float
    total_sanctioned: float
    total_expenditure: float
    avg_reported_progress: Optional[float] = None
    completed_project_count: int
    delayed_project_count: int
    financial_anomaly_count: int
    contractor_count: int
    top_contractors: List[Dict[str, Any]] = Field(default_factory=list)
    districts: List[str] = Field(default_factory=list)
    project_ids: List[int] = Field(default_factory=list)


class AuthorityListResponse(BaseModel):
    analysis_status: NetworkAnalysisStatus
    items: List[AuthoritySummaryItem]
    total: int
    page: int
    page_size: int
    data_completeness: NetworkDataCompleteness
    disclaimer: str = NETWORK_GUARD_DISCLAIMER
    evaluated_at: datetime


class NetworkGraphResponse(BaseModel):
    analysis_status: NetworkAnalysisStatus
    node_count: int
    relationship_count: int
    nodes: List[NetworkNode]
    relationships: List[NetworkRelationship]
    data_completeness: NetworkDataCompleteness
    methodology_thresholds: Dict[str, Any]
    disclaimer: str = NETWORK_GUARD_DISCLAIMER
    evaluated_at: datetime


class RelationshipListResponse(BaseModel):
    analysis_status: NetworkAnalysisStatus
    items: List[NetworkRelationship]
    total: int
    page: int
    page_size: int
    disclaimer: str = NETWORK_GUARD_DISCLAIMER
    evaluated_at: datetime


class NetworkFindingsResponse(BaseModel):
    analysis_status: NetworkAnalysisStatus
    items: List[NetworkGuardFinding]
    total: int
    page: int
    page_size: int
    data_completeness: NetworkDataCompleteness
    methodology_thresholds: Dict[str, Any]
    disclaimer: str = NETWORK_GUARD_DISCLAIMER
    evaluated_at: datetime


class NetworkGuardSummaryResponse(BaseModel):
    analysis_status: NetworkAnalysisStatus
    total_projects: int
    distinct_contractors: int
    distinct_authorities: int
    distinct_districts: int
    total_relationships: int
    findings_count: int
    high_severity_findings_count: int
    data_completeness: NetworkDataCompleteness
    top_contractors: List[ContractorSummaryItem]
    top_authorities: List[AuthoritySummaryItem]
    recent_findings: List[NetworkGuardFinding]
    methodology_thresholds: Dict[str, Any]
    disclaimer: str = NETWORK_GUARD_DISCLAIMER
    evaluated_at: datetime


class ProjectNetworkResponse(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    contractor_id: Optional[str] = None
    contractor_name: Optional[str] = None
    authority_id: Optional[str] = None
    implementing_authority: Optional[str] = None
    district: str
    state: str
    analysis_status: NetworkAnalysisStatus
    shared_contractor_projects: List[Dict[str, Any]]
    shared_authority_projects: List[Dict[str, Any]]
    nearby_projects: List[Dict[str, Any]]
    relationships: List[NetworkRelationship]
    findings: List[NetworkGuardFinding]
    disclaimer: str = NETWORK_GUARD_DISCLAIMER
    evaluated_at: datetime
