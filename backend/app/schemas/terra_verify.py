from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

TerraFindingType = Literal[
    "DUPLICATE_OR_NEAR_DUPLICATE_PROJECT_LOCATION",
    "UNUSUAL_PROJECT_LOCATION_CONCENTRATION",
    "PROJECT_LOCATION_METADATA_INCONSISTENCY",
    "GEOGRAPHICALLY_IMPLAUSIBLE_COORDINATES",
    "TERRAIN_DATA_INCONSISTENCY",
    "LOCATION_REQUIRES_VERIFICATION",
    "INSUFFICIENT_GEOGRAPHICAL_DATA",
]
TerraSeverity = Literal["INFO", "LOW", "MEDIUM", "HIGH"]
LocationConsistencyStatus = Literal[
    "CONSISTENT_BASIC_CHECKS",
    "POTENTIAL_INCONSISTENCY",
    "REQUIRES_VERIFICATION",
    "INSUFFICIENT_GEOGRAPHICAL_DATA",
]
TerrainSuitabilityStatus = Literal[
    "PRELIMINARY_FAVORABLE",
    "SUITABILITY_REQUIRES_EXPERT_REVIEW",
    "INSUFFICIENT_TERRAIN_DATA",
    "NOT_ASSESSED",
]

TERRA_VERIFY_DISCLAIMER = (
    "TerraVerify geographical and terrain assessments are preliminary deterministic checks "
    "to support human field verification. They do not constitute professional engineering "
    "certification, environmental clearance, or proof of irregularities."
)


class DatasetProvenanceResponse(BaseModel):
    provider_name: str
    dataset_identifier: str
    data_category: str
    spatial_resolution: Optional[str] = None
    coordinate_reference_system: str = "EPSG:4326"
    retrieved_at: Optional[datetime] = None
    coverage: str
    source_reliability: str
    available: bool
    notes: Optional[str] = None


class PersistedDataSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider_name: str
    dataset_identifier: str
    data_category: str
    spatial_resolution: Optional[str] = None
    coordinate_reference_system: str
    coverage_description: Optional[str] = None
    reliability_level: str
    notes: Optional[str] = None
    is_active: bool
    last_retrieved_at: Optional[datetime] = None
    created_at: datetime


class TerraDataSourcesResponse(BaseModel):
    active_provider_sources: List[DatasetProvenanceResponse]
    registered_database_sources: List[PersistedDataSourceResponse]
    postgis_engine: str
    evaluated_at: datetime


class TerraVerifyFinding(BaseModel):
    finding_id: str
    finding_type: TerraFindingType
    severity: TerraSeverity
    title: str
    project_ids: List[int] = Field(default_factory=list)
    supporting_observations: Dict[str, Any] = Field(default_factory=dict)
    methodology: str
    explanation: str
    data_provenance: Optional[DatasetProvenanceResponse] = None
    recommended_actions: List[str] = Field(default_factory=list)
    disclaimer: str = TERRA_VERIFY_DISCLAIMER


class TerrainAssessmentItem(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    project_category: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    terrain_data_status: str  # AVAILABLE | INSUFFICIENT_TERRAIN_DATA | PROVIDER_ERROR | NO_COORDINATES
    elevation_meters: Optional[float] = None
    slope_degrees: Optional[float] = None
    elevation_variation_meters: Optional[float] = None
    accessibility_indicator: Optional[str] = None
    suitability_status: TerrainSuitabilityStatus
    suitability_explanation: str
    provenance: Optional[DatasetProvenanceResponse] = None
    disclaimer: str = TERRA_VERIFY_DISCLAIMER


class LocationConsistencyItem(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    state: str
    district: str
    city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    has_coordinates: bool
    coordinates_valid_wgs84: bool
    coordinates_plausible: Optional[bool] = None
    boundary_verification_status: str
    near_duplicate_count: int
    concentration_nearby_count: int
    consistency_status: LocationConsistencyStatus
    notes: List[str] = Field(default_factory=list)


class ProjectTerraVerifyResponse(BaseModel):
    project_id: int
    project_code: str
    project_name: str
    project_category: str
    state: str
    district: str
    city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_consistency: LocationConsistencyItem
    nearby_location_matches: List[Dict[str, Any]]
    terrain_analysis: TerrainAssessmentItem
    findings: List[TerraVerifyFinding]
    data_sources: List[DatasetProvenanceResponse]
    disclaimer: str = TERRA_VERIFY_DISCLAIMER
    evaluated_at: datetime


class TerraVerifySummaryResponse(BaseModel):
    total_projects: int
    geocoded_projects: int
    missing_coordinates_count: int
    coordinate_coverage_pct: Optional[float] = None
    duplicate_location_projects_count: int
    high_concentration_projects_count: int
    implausible_coordinates_count: int
    terrain_data_available: bool
    boundary_data_available: bool
    findings_count: int
    high_severity_findings_count: int
    recent_findings: List[TerraVerifyFinding]
    data_sources: List[DatasetProvenanceResponse]
    thresholds: Dict[str, Any]
    disclaimer: str = TERRA_VERIFY_DISCLAIMER
    evaluated_at: datetime


class LocationConsistencyListResponse(BaseModel):
    items: List[LocationConsistencyItem]
    total: int
    page: int
    page_size: int
    boundary_data_available: bool
    disclaimer: str = TERRA_VERIFY_DISCLAIMER
    evaluated_at: datetime


class TerrainAnalysisListResponse(BaseModel):
    items: List[TerrainAssessmentItem]
    total: int
    page: int
    page_size: int
    terrain_data_available: bool
    data_sources: List[DatasetProvenanceResponse]
    disclaimer: str = TERRA_VERIFY_DISCLAIMER
    evaluated_at: datetime


class TerraFindingsListResponse(BaseModel):
    items: List[TerraVerifyFinding]
    total: int
    page: int
    page_size: int
    thresholds: Dict[str, Any]
    disclaimer: str = TERRA_VERIFY_DISCLAIMER
    evaluated_at: datetime


class PublicLocationSummaryResponse(BaseModel):
    """Public-safe aggregate geographical coverage summary (zero internal findings or contractor info)."""

    total_active_projects: int
    geocoded_projects: int
    coordinate_coverage_pct: Optional[float] = None
    states_covered: int
    districts_covered: int
    terrain_dataset_status: str
    boundary_dataset_status: str
    evaluated_at: datetime
