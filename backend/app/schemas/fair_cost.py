from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel

CostRiskClassification = Literal[
    "INSUFFICIENT_DATA",
    "NORMAL",
    "MODERATE_VARIANCE",
    "ELEVATED_RISK",
    "HIGH_COST_ANOMALY",
]

CostIndicatorSeverity = Literal[
    "INSUFFICIENT_DATA",
    "LOW",
    "MEDIUM",
    "HIGH",
    "CRITICAL",
]

PeerComparisonStatus = Literal[
    "AVAILABLE",
    "INSUFFICIENT_PEERS",
]


class CostRiskIndicator(BaseModel):
    """Single traceable expenditure or budget allocation anomaly indicator."""

    code: str
    title: str
    severity: CostIndicatorSeverity
    metric: str
    detail: str


class CategoryBenchmarkSummary(BaseModel):
    """Deterministic peer benchmark computed across active projects in the same category."""

    category: str
    peer_comparison_status: PeerComparisonStatus
    peer_count: int
    category_mean_sanctioned: Optional[Decimal] = None
    category_median_sanctioned: Optional[Decimal] = None
    category_mean_utilization_pct: Optional[Decimal] = None
    allocation_variance_vs_median_pct: Optional[Decimal] = None


class FairCostAnalysisResponse(BaseModel):
    """Full FairCost AI expenditure analysis for Administrators and Government Officials."""

    project_id: int
    project_code: str
    project_name: str
    project_category: str
    project_status: str
    district: str
    state: str

    sanctioned_amount: Decimal
    expenditure_amount: Decimal
    remaining_budget: Decimal
    expenditure_utilization_pct: Optional[Decimal] = None
    budget_variance: Decimal
    budget_variance_pct: Optional[Decimal] = None
    reported_progress: Decimal

    category_benchmark: CategoryBenchmarkSummary
    risk_classification: CostRiskClassification
    risk_indicators: List[CostRiskIndicator]
    explanation: str
    recommended_actions: List[str]
    supporting_data_references: Dict[str, Any]
    analysis_disclaimer: str
    evaluated_at: datetime


class PublicFairCostResponse(BaseModel):
    """Permitted public transparency expenditure summary (no internal audit recommendations)."""

    project_id: int
    project_code: str
    project_name: str
    project_category: str
    district: str
    state: str
    sanctioned_amount: Decimal
    expenditure_amount: Decimal
    remaining_budget: Decimal
    expenditure_utilization_pct: Optional[Decimal] = None
    risk_classification: CostRiskClassification
    explanation: str
    evaluated_at: datetime


class FairCostSummaryResponse(BaseModel):
    """Portfolio-level FairCost AI summary."""

    total_projects_analyzed: int
    total_sanctioned_amount: Decimal
    total_expenditure_amount: Decimal
    portfolio_utilization_pct: Optional[Decimal] = None
    overrun_project_count: int
    elevated_or_high_risk_count: int
    insufficient_data_count: int
    items: List[FairCostAnalysisResponse]
    evaluated_at: datetime
