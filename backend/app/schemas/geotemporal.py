from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal, Optional

from pydantic import BaseModel

GeoSeverity = Literal["INSUFFICIENT_DATA", "LOW", "MEDIUM", "HIGH", "CRITICAL"]
AnalysisStatus = Literal["AVAILABLE", "INSUFFICIENT_DATA"]
InvestigationPriority = Literal["INSUFFICIENT_DATA", "LOW", "MODERATE", "ELEVATED", "HIGH"]
TemporalGranularity = Literal["monthly", "quarterly"]


class GeoTemporalFinding(BaseModel):
    """Explainable, traceable spatial or temporal analytical finding."""

    finding_id: str
    classification: str
    severity: GeoSeverity
    supporting_project_codes: List[str]
    methodology: str
    explanation: str
    data_limitations: List[str]


class RegionCountItem(BaseModel):
    """Geographic distribution aggregate for a state, district, or city."""

    name: str
    parent_region: Optional[str] = None
    project_count: int
    geocoded_count: int
    share_pct: Decimal
    total_sanctioned: Decimal
    total_expenditure: Decimal


class GeoDistributionResponse(BaseModel):
    """Geographic distribution summary across active projects."""

    total_projects: int
    geocoded_projects: int
    missing_coordinate_projects: int
    coordinate_completeness_pct: Optional[Decimal] = None
    by_state: List[RegionCountItem]
    by_district: List[RegionCountItem]
    by_city: List[RegionCountItem]
    concentration_status: AnalysisStatus
    findings: List[GeoTemporalFinding]
    analysis_disclaimer: str
    evaluated_at: datetime


class PublicGeoDistributionResponse(BaseModel):
    """Public transparency geographic distribution (no internal audit findings or admin metadata)."""

    total_projects: int
    geocoded_projects: int
    coordinate_completeness_pct: Optional[Decimal] = None
    by_state: List[RegionCountItem]
    by_district: List[RegionCountItem]
    by_city: List[RegionCountItem]
    evaluated_at: datetime


class ClusterProjectItem(BaseModel):
    """Project member within a PostGIS spatial cluster or isolated set."""

    project_id: int
    project_code: str
    project_name: str
    project_category: str
    district: str
    state: str
    latitude: Decimal
    longitude: Decimal
    sanctioned_amount: Decimal
    reported_progress: Decimal
    pulse_risk_severity: str
    cost_risk_classification: str


class SpatialClusterItem(BaseModel):
    """Geodesic DBSCAN cluster derived from PostGIS ST_DWithin / ST_Distance."""

    cluster_id: int
    project_count: int
    centroid_latitude: Decimal
    centroid_longitude: Decimal
    max_span_meters: Decimal
    districts: List[str]
    categories: List[str]
    mean_progress_pct: Decimal
    progress_spread_pct: Decimal
    mean_sanctioned_amount: Decimal
    high_risk_count: int
    has_performance_disparity: bool
    projects: List[ClusterProjectItem]


class SpatialClustersResponse(BaseModel):
    """PostGIS spatial clustering result."""

    eps_meters: float
    min_points: int
    total_geocoded_projects: int
    clustered_project_count: int
    isolated_project_count: int
    missing_coordinate_count: int
    cluster_status: AnalysisStatus
    clusters: List[SpatialClusterItem]
    isolated_projects: List[ClusterProjectItem]
    findings: List[GeoTemporalFinding]
    analysis_disclaimer: str
    evaluated_at: datetime


class RegionalRiskBucket(BaseModel):
    """Spatial concentration of ProjectPulse + FairCost risk indicators by district."""

    state: str
    district: str
    total_projects: int
    delayed_count: int
    overdue_count: int
    stalled_count: int
    overrun_count: int
    high_utilization_count: int
    incomplete_data_count: int
    high_or_critical_risk_count: int
    risk_concentration_pct: Decimal
    investigation_priority: InvestigationPriority


class SpatialRisksResponse(BaseModel):
    """Regional risk aggregation combining ProjectPulse AI and FairCost AI."""

    total_projects_evaluated: int
    high_risk_projects_count: int
    regions: List[RegionalRiskBucket]
    findings: List[GeoTemporalFinding]
    analysis_disclaimer: str
    evaluated_at: datetime


class TemporalPeriodBucket(BaseModel):
    """Monthly or quarterly project lifecycle counts."""

    period: str
    created_count: int
    started_count: int
    expected_completion_count: int
    delayed_or_overdue_count: int
    total_sanctioned: Decimal


class TemporalTrendsResponse(BaseModel):
    """Temporal distribution and lifecycle activity summary."""

    granularity: TemporalGranularity
    total_projects: int
    completed_count: int
    ongoing_count: int
    not_started_count: int
    delayed_or_overdue_count: int
    missing_start_date_count: int
    missing_completion_date_count: int
    trend_status: AnalysisStatus
    buckets: List[TemporalPeriodBucket]
    findings: List[GeoTemporalFinding]
    analysis_disclaimer: str
    evaluated_at: datetime


class RegionalComparisonItem(BaseModel):
    """District-level progress, expenditure utilization, and delay comparison."""

    state: str
    district: str
    project_count: int
    avg_reported_progress: Decimal
    avg_budget_utilization_pct: Optional[Decimal] = None
    delayed_share_pct: Decimal
    overrun_share_pct: Decimal
    total_sanctioned: Decimal
    total_expenditure: Decimal


class RegionalComparisonResponse(BaseModel):
    """GeoTemporal correlation & regional performance comparison."""

    total_regions: int
    comparison_status: AnalysisStatus
    regions: List[RegionalComparisonItem]
    correlation_note: str
    findings: List[GeoTemporalFinding]
    analysis_disclaimer: str
    evaluated_at: datetime


class NearbyProjectItem(BaseModel):
    """Nearby project discovered via PostGIS ST_DWithin & ST_Distance on WGS84 geography."""

    project_id: int
    project_code: str
    project_name: str
    project_category: str
    district: str
    state: str
    distance_meters: Decimal
    start_date: Optional[date] = None
    expected_completion_date: Optional[date] = None
    time_gap_days: Optional[int] = None
    sanctioned_amount: Decimal
    reported_progress: Decimal
    progress_difference_pct: Decimal
    budget_difference: Decimal
    same_category: bool


class ProjectGeoTemporalResponse(BaseModel):
    """Project-level GeoTemporal proximity, overlap, and regional context analysis."""

    project_id: int
    project_code: str
    project_name: str
    project_category: str
    district: str
    state: str
    latitude: Optional[Decimal] = None
    longitude: Optional[Decimal] = None
    has_coordinates: bool
    search_radius_meters: float

    nearby_project_count: int
    same_category_nearby_count: int
    nearby_projects: List[NearbyProjectItem]

    district_project_count: int
    district_avg_progress: Optional[Decimal] = None
    district_avg_utilization_pct: Optional[Decimal] = None
    pulse_timeline_condition: str
    cost_risk_classification: str

    findings: List[GeoTemporalFinding]
    explanation: str
    recommended_actions: List[str]
    data_limitations: List[str]
    analysis_disclaimer: str
    evaluated_at: datetime


class GeoTemporalSummaryResponse(BaseModel):
    """Combined GeoTemporal AI executive overview."""

    total_projects: int
    geocoded_projects: int
    coordinate_completeness_pct: Optional[Decimal] = None
    total_states: int
    total_districts: int
    cluster_count: int
    clustered_projects: int
    isolated_projects: int
    elevated_risk_regions_count: int
    delayed_or_overdue_projects: int
    top_findings: List[GeoTemporalFinding]
    analysis_disclaimer: str
    evaluated_at: datetime
