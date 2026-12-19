from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel

TimelineCondition = Literal[
    "COMPLETED",
    "ON_TRACK",
    "NOT_STARTED",
    "DELAYED",
    "SEVERELY_DELAYED",
    "DEADLINE_APPROACHING",
    "OVERDUE",
    "STALLED",
    "INSUFFICIENT_DATA",
]

RiskSeverity = Literal[
    "INSUFFICIENT_DATA",
    "LOW",
    "MEDIUM",
    "HIGH",
    "CRITICAL",
]

HealthIndicator = Literal[
    "INSUFFICIENT_DATA",
    "HEALTHY",
    "WATCH",
    "AT_RISK",
    "CRITICAL",
]


class PulseRiskIndicator(BaseModel):
    """Single traceable progress or schedule anomaly indicator."""

    code: str
    title: str
    severity: RiskSeverity
    metric: str
    detail: str


class ProjectPulseAnalysisResponse(BaseModel):
    """Full ProjectPulse AI analysis for Administrators and Government Officials."""

    project_id: int
    project_code: str
    project_name: str
    project_category: str
    project_status: str
    district: str
    state: str

    reported_progress: Decimal
    expected_progress: Optional[Decimal] = None
    progress_gap: Optional[Decimal] = None
    start_date: Optional[date] = None
    expected_completion_date: Optional[date] = None
    days_remaining: Optional[int] = None
    days_since_last_update: int
    budget_utilization_pct: Optional[Decimal] = None

    timeline_condition: TimelineCondition
    health_indicator: HealthIndicator
    health_score: Optional[int] = None
    risk_severity: RiskSeverity
    risk_indicators: List[PulseRiskIndicator]
    explanation: str
    recommended_actions: List[str]
    data_references: Dict[str, Any]
    analysis_disclaimer: str
    evaluated_at: datetime


class PublicProjectPulseResponse(BaseModel):
    """Permitted public transparency progress summary for Citizens (no internal admin metadata)."""

    project_id: int
    project_code: str
    project_name: str
    project_category: str
    project_status: str
    district: str
    state: str
    reported_progress: Decimal
    expected_progress: Optional[Decimal] = None
    expected_completion_date: Optional[date] = None
    timeline_condition: TimelineCondition
    health_indicator: HealthIndicator
    explanation: str
    evaluated_at: datetime


class ProjectPulseSummaryResponse(BaseModel):
    """Portfolio-level ProjectPulse AI overview."""

    total_projects_analyzed: int
    on_track_count: int
    delayed_count: int
    overdue_count: int
    stalled_count: int
    insufficient_data_count: int
    high_or_critical_risk_count: int
    items: List[ProjectPulseAnalysisResponse]
    evaluated_at: datetime
