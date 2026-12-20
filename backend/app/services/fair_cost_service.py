from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.project_auth import (
    ensure_official_project_access,
    resolve_official_geo_filters,
)
from app.models.project import Project
from app.models.user import User
from app.repositories import project_repository
from app.schemas.fair_cost import (
    CategoryBenchmarkSummary,
    CostIndicatorSeverity,
    CostRiskClassification,
    CostRiskIndicator,
    FairCostAnalysisResponse,
    FairCostSummaryResponse,
    PublicFairCostResponse,
)

ANALYSIS_DISCLAIMER = (
    "FairCost indicators are deterministic financial and statistical signals intended "
    "for human audit examination, not proof of fraud or wrongdoing."
)

_SEVERITY_ORDER: Dict[CostIndicatorSeverity, int] = {
    "INSUFFICIENT_DATA": 0,
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}


@dataclass(frozen=True)
class FinancialMetrics:
    sanctioned: Decimal
    expenditure: Decimal
    remaining: Decimal
    variance: Decimal
    utilization_pct: Optional[Decimal]
    variance_pct: Optional[Decimal]
    reported_progress: Decimal


def _q2(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _compute_financial_metrics(project: Project) -> FinancialMetrics:
    """Stages 1-3: Validate financial inputs and compute deterministic budget ratios."""
    sanctioned = _q2(Decimal(project.sanctioned_amount or 0))
    expenditure = _q2(Decimal(project.expenditure_amount or 0))
    reported_progress = _q2(Decimal(project.reported_progress or 0))

    remaining = _q2(sanctioned - expenditure)
    variance = _q2(expenditure - sanctioned)

    if sanctioned > Decimal("0.00"):
        utilization_pct = _q2((expenditure / sanctioned) * Decimal("100"))
        variance_pct = _q2((variance / sanctioned) * Decimal("100"))
    else:
        utilization_pct = None
        variance_pct = None

    return FinancialMetrics(
        sanctioned=sanctioned,
        expenditure=expenditure,
        remaining=remaining,
        variance=variance,
        utilization_pct=utilization_pct,
        variance_pct=variance_pct,
        reported_progress=reported_progress,
    )


def _compute_category_benchmark(
    project: Project,
    peers: List[Project],
) -> CategoryBenchmarkSummary:
    """Compute peer statistics across active projects in the same category."""
    valid_peers = [p for p in peers if Decimal(p.sanctioned_amount or 0) > Decimal("0.00")]
    if len(valid_peers) < 2:
        return CategoryBenchmarkSummary(
            category=project.project_category,
            peer_comparison_status="INSUFFICIENT_PEERS",
            peer_count=len(valid_peers),
        )

    sanctioned_vals = [Decimal(p.sanctioned_amount) for p in valid_peers]
    mean_sanctioned = _q2(sum(sanctioned_vals) / Decimal(len(sanctioned_vals)))
    med_sanctioned = _q2(Decimal(str(median(sanctioned_vals))))

    util_vals = [
        (Decimal(p.expenditure_amount or 0) / Decimal(p.sanctioned_amount)) * Decimal("100")
        for p in valid_peers
    ]
    mean_util = _q2(sum(util_vals) / Decimal(len(util_vals)))

    target_sanctioned = Decimal(project.sanctioned_amount or 0)
    alloc_var_pct: Optional[Decimal] = None
    if target_sanctioned > Decimal("0.00") and med_sanctioned > Decimal("0.00"):
        alloc_var_pct = _q2(((target_sanctioned - med_sanctioned) / med_sanctioned) * Decimal("100"))

    return CategoryBenchmarkSummary(
        category=project.project_category,
        peer_comparison_status="AVAILABLE",
        peer_count=len(valid_peers),
        category_mean_sanctioned=mean_sanctioned,
        category_median_sanctioned=med_sanctioned,
        category_mean_utilization_pct=mean_util,
        allocation_variance_vs_median_pct=alloc_var_pct,
    )


def _detect_cost_indicators(
    metrics: FinancialMetrics,
    benchmark: CategoryBenchmarkSummary,
) -> List[CostRiskIndicator]:
    """Stage 4: Detect traceable cost overruns, utilization mismatches, and peer outliers."""
    indicators: List[CostRiskIndicator] = []

    if metrics.sanctioned == Decimal("0.00"):
        if metrics.expenditure > Decimal("0.00"):
            indicators.append(
                CostRiskIndicator(
                    code="EXPENDITURE_WITHOUT_SANCTIONED_BUDGET",
                    title="Expenditure Recorded Without Sanctioned Budget",
                    severity="CRITICAL",
                    metric=f"₹{metrics.expenditure}L spent / ₹0.00L sanctioned",
                    detail=(
                        f"Expenditure of ₹{metrics.expenditure} Lakhs is recorded while "
                        "sanctioned_amount is ₹0.00 Lakhs."
                    ),
                )
            )
        else:
            indicators.append(
                CostRiskIndicator(
                    code="ZERO_SANCTIONED_BUDGET",
                    title="Missing or Zero Sanctioned Budget",
                    severity="INSUFFICIENT_DATA",
                    metric="₹0.00L sanctioned",
                    detail=(
                        "Sanctioned budget is ₹0.00 Lakhs; expenditure utilization and variance "
                        "percentages cannot be computed."
                    ),
                )
            )
        return indicators

    # Cost overrun above sanctioned budget
    if metrics.expenditure > metrics.sanctioned:
        overrun_pct = metrics.variance_pct or Decimal("0.00")
        sev: CostIndicatorSeverity = "CRITICAL" if overrun_pct > Decimal("20.00") else "HIGH"
        indicators.append(
            CostRiskIndicator(
                code="COST_OVERRUN",
                title="Expenditure Exceeds Sanctioned Budget",
                severity=sev,
                metric=f"+{overrun_pct}% (+₹{metrics.variance}L)",
                detail=(
                    f"Recorded expenditure (₹{metrics.expenditure} Lakhs) exceeds sanctioned "
                    f"budget (₹{metrics.sanctioned} Lakhs) by ₹{metrics.variance} Lakhs (+{overrun_pct}%)."
                ),
            )
        )

    # Utilization vs physical progress mismatch
    if (
        metrics.utilization_pct is not None
        and metrics.utilization_pct >= Decimal("80.00")
        and metrics.reported_progress <= Decimal("50.00")
    ):
        indicators.append(
            CostRiskIndicator(
                code="HIGH_UTILIZATION_LOW_PROGRESS",
                title="High Budget Utilization Relative to Reported Progress",
                severity="HIGH",
                metric=f"{metrics.utilization_pct}% utilized at {metrics.reported_progress}% progress",
                detail=(
                    f"{metrics.utilization_pct}% of the sanctioned budget has been disbursed while "
                    f"reported physical progress is {metrics.reported_progress}%."
                ),
            )
        )
    elif (
        metrics.utilization_pct is not None
        and Decimal("90.00") <= metrics.utilization_pct <= Decimal("100.00")
        and metrics.reported_progress < Decimal("85.00")
    ):
        indicators.append(
            CostRiskIndicator(
                code="NEAR_BUDGET_EXHAUSTION",
                title="Budget Approaching Full Exhaustion Before Completion",
                severity="MEDIUM",
                metric=f"₹{metrics.remaining}L remaining ({metrics.utilization_pct}% used)",
                detail=(
                    f"Only ₹{metrics.remaining} Lakhs remain ({metrics.utilization_pct}% utilized) "
                    f"while project progress is {metrics.reported_progress}%."
                ),
            )
        )
    elif (
        metrics.utilization_pct is not None
        and metrics.utilization_pct < Decimal("20.00")
        and metrics.reported_progress >= Decimal("60.00")
    ):
        indicators.append(
            CostRiskIndicator(
                code="UNDERUTILIZATION_LATE_STAGE",
                title="Low Recorded Expenditure Despite High Reported Progress",
                severity="MEDIUM",
                metric=f"{metrics.utilization_pct}% utilized at {metrics.reported_progress}% progress",
                detail=(
                    f"Only {metrics.utilization_pct}% expenditure is recorded despite "
                    f"{metrics.reported_progress}% reported progress, indicating potential billing lag or incomplete vouchers."
                ),
            )
        )

    # Category peer allocation outlier
    if (
        benchmark.peer_comparison_status == "AVAILABLE"
        and benchmark.allocation_variance_vs_median_pct is not None
        and abs(benchmark.allocation_variance_vs_median_pct) >= Decimal("50.00")
    ):
        abs_var = abs(benchmark.allocation_variance_vs_median_pct)
        sev = "HIGH" if abs_var >= Decimal("100.00") else "MEDIUM"
        direction = "above" if benchmark.allocation_variance_vs_median_pct > 0 else "below"
        sign = "+" if benchmark.allocation_variance_vs_median_pct > 0 else ""
        indicators.append(
            CostRiskIndicator(
                code="UNUSUAL_CATEGORY_ALLOCATION",
                title="Sanctioned Budget Diverges From Category Peer Median",
                severity=sev,
                metric=f"{sign}{benchmark.allocation_variance_vs_median_pct}% vs {benchmark.peer_count} peers",
                detail=(
                    f"Sanctioned budget (₹{metrics.sanctioned} Lakhs) is {abs_var}% {direction} "
                    f"the median (₹{benchmark.category_median_sanctioned} Lakhs) across "
                    f"{benchmark.peer_count} active '{benchmark.category}' projects."
                ),
            )
        )

    return indicators


def _classify_cost_risk(indicators: List[CostRiskIndicator]) -> CostRiskClassification:
    """Stage 5: Map highest indicator severity to an objective risk classification."""
    if not indicators:
        return "NORMAL"

    non_data = [ind for ind in indicators if ind.severity != "INSUFFICIENT_DATA"]
    if not non_data:
        return "INSUFFICIENT_DATA"

    max_sev = max(non_data, key=lambda ind: _SEVERITY_ORDER[ind.severity]).severity
    if max_sev == "CRITICAL":
        return "HIGH_COST_ANOMALY"
    if max_sev == "HIGH":
        return "ELEVATED_RISK"
    if max_sev == "MEDIUM":
        return "MODERATE_VARIANCE"
    return "NORMAL"


def _build_explanation_and_recommendations(
    project: Project,
    metrics: FinancialMetrics,
    benchmark: CategoryBenchmarkSummary,
    risk_classification: CostRiskClassification,
    indicators: List[CostRiskIndicator],
) -> Tuple[str, List[str]]:
    """Stages 6-7: Generate traceable financial explanation and audit review steps."""
    if metrics.utilization_pct is not None:
        base = (
            f"Project {project.project_code} ({project.project_name}) has sanctioned budget "
            f"₹{metrics.sanctioned} Lakhs and recorded expenditure ₹{metrics.expenditure} Lakhs "
            f"({metrics.utilization_pct}% utilization, remaining budget ₹{metrics.remaining} Lakhs)."
        )
    else:
        base = (
            f"Project {project.project_code} ({project.project_name}) has sanctioned budget "
            f"₹{metrics.sanctioned} Lakhs and recorded expenditure ₹{metrics.expenditure} Lakhs."
        )

    parts = [base]
    if benchmark.peer_comparison_status == "AVAILABLE":
        parts.append(
            f"Across {benchmark.peer_count} active '{benchmark.category}' projects, median sanctioned "
            f"budget is ₹{benchmark.category_median_sanctioned} Lakhs "
            f"(variance {benchmark.allocation_variance_vs_median_pct}%)."
        )
    else:
        parts.append(
            f"Category peer comparison is unavailable ({benchmark.peer_count} active peer record(s) "
            f"in '{benchmark.category}')."
        )

    non_info = [ind for ind in indicators if ind.severity != "INSUFFICIENT_DATA"]
    if non_info:
        parts.append(
            f"Classification is {risk_classification} based on {len(non_info)} financial signal(s): "
            + "; ".join(f"{ind.title} ({ind.metric})" for ind in non_info)
            + "."
        )
    else:
        parts.append(f"Classification is {risk_classification} with no expenditure anomalies detected.")

    codes = {ind.code for ind in indicators}
    recommendations: List[str] = []
    if "ZERO_SANCTIONED_BUDGET" in codes or "EXPENDITURE_WITHOUT_SANCTIONED_BUDGET" in codes:
        recommendations.append(
            "Verify and record the official administrative sanction order and approved budget ceiling."
        )
    if "COST_OVERRUN" in codes:
        recommendations.append(
            "Examine revised administrative sanction orders, variation bills, and escalation approvals for expenditure above budget."
        )
    if "HIGH_UTILIZATION_LOW_PROGRESS" in codes or "NEAR_BUDGET_EXHAUSTION" in codes:
        recommendations.append(
            "Reconcile mobilization advances and stage-wise payment vouchers against verified physical measurement books."
        )
    if "UNDERUTILIZATION_LATE_STAGE" in codes:
        recommendations.append(
            "Confirm pending contractor invoices and treasury disbursement logs are updated in the financial ledger."
        )
    if "UNUSUAL_CATEGORY_ALLOCATION" in codes:
        recommendations.append(
            "Review bill of quantities (BoQ), unit rates, and site-specific scope justifying allocation variance against peer category works."
        )
    if not recommendations:
        recommendations.append(
            "Maintain routine expenditure ledger reconciliation and milestone-linked disbursement verification."
        )

    return " ".join(parts), recommendations


def _get_category_peers(db: Session, project_category: str) -> List[Project]:
    stmt = select(Project).where(
        Project.is_archived.is_(False),
        func.lower(Project.project_category) == project_category.strip().lower(),
    )
    return list(db.execute(stmt).scalars().all())


def analyze_project(
    project: Project,
    *,
    category_peers: List[Project],
) -> FairCostAnalysisResponse:
    """Run deterministic FairCost AI analysis on a single persisted Project."""
    now_utc = datetime.now(timezone.utc)
    metrics = _compute_financial_metrics(project)
    benchmark = _compute_category_benchmark(project, category_peers)
    indicators = _detect_cost_indicators(metrics, benchmark)
    risk_classification = _classify_cost_risk(indicators)
    explanation, recommendations = _build_explanation_and_recommendations(
        project, metrics, benchmark, risk_classification, indicators
    )

    return FairCostAnalysisResponse(
        project_id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        project_category=project.project_category,
        project_status=project.project_status,
        district=project.district,
        state=project.state,
        sanctioned_amount=metrics.sanctioned,
        expenditure_amount=metrics.expenditure,
        remaining_budget=metrics.remaining,
        expenditure_utilization_pct=metrics.utilization_pct,
        budget_variance=metrics.variance,
        budget_variance_pct=metrics.variance_pct,
        reported_progress=metrics.reported_progress,
        category_benchmark=benchmark,
        risk_classification=risk_classification,
        risk_indicators=indicators,
        explanation=explanation,
        recommended_actions=recommendations,
        supporting_data_references={
            "project_id": project.id,
            "project_code": project.project_code,
            "project_category": project.project_category,
            "sanctioned_amount": str(metrics.sanctioned),
            "expenditure_amount": str(metrics.expenditure),
            "remaining_budget": str(metrics.remaining),
            "reported_progress": str(metrics.reported_progress),
            "peer_count": benchmark.peer_count,
            "peer_comparison_status": benchmark.peer_comparison_status,
        },
        analysis_disclaimer=ANALYSIS_DISCLAIMER,
        evaluated_at=now_utc,
    )


def get_fair_cost_for_id(
    db: Session,
    *,
    project_id: int,
    current_user: Optional[User] = None,
) -> FairCostAnalysisResponse:
    """Fetch project and active category peers from PostgreSQL and analyze cost."""
    project = project_repository.get_by_id(db, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    if current_user is not None:
        ensure_official_project_access(
            db,
            project=project,
            current_user=current_user,
            enforce_unscoped_ownership=False,
        )
    peers = _get_category_peers(db, project.project_category)
    return analyze_project(project, category_peers=peers)


def get_public_fair_cost_for_id(db: Session, *, project_id: int) -> PublicFairCostResponse:
    """Return permitted public transparency budget utilization for an active project."""
    project = project_repository.get_by_id(db, project_id)
    if project is None or project.is_archived:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    peers = _get_category_peers(db, project.project_category)
    full = analyze_project(project, category_peers=peers)
    return PublicFairCostResponse(
        project_id=full.project_id,
        project_code=full.project_code,
        project_name=full.project_name,
        project_category=full.project_category,
        district=full.district,
        state=full.state,
        sanctioned_amount=full.sanctioned_amount,
        expenditure_amount=full.expenditure_amount,
        remaining_budget=full.remaining_budget,
        expenditure_utilization_pct=full.expenditure_utilization_pct,
        risk_classification=full.risk_classification,
        explanation=full.explanation,
        evaluated_at=full.evaluated_at,
    )


def get_fair_cost_summary(
    db: Session,
    *,
    current_user: Optional[User] = None,
    search: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
) -> FairCostSummaryResponse:
    """Evaluate active projects in PostgreSQL and return portfolio FairCost summary."""
    eff_state, eff_district, force_empty = resolve_official_geo_filters(
        current_user, state=state, district=district
    )
    if force_empty:
        projects = []
    else:
        projects, _total = project_repository.list_projects(
            db,
            search=search,
            state=eff_state,
            district=eff_district,
            category=category,
            include_archived=False,
            page=1,
            page_size=200,
        )

    # Fetch active projects by category once per distinct category for peer benchmarks
    peers_by_cat: Dict[str, List[Project]] = {}
    for p in projects:
        key = p.project_category.strip().lower()
        if key not in peers_by_cat:
            peers_by_cat[key] = _get_category_peers(db, p.project_category)

    items = [
        analyze_project(p, category_peers=peers_by_cat[p.project_category.strip().lower()])
        for p in projects
    ]
    total_sanctioned = _q2(sum((i.sanctioned_amount for i in items), Decimal("0.00")))
    total_expenditure = _q2(sum((i.expenditure_amount for i in items), Decimal("0.00")))
    portfolio_util = (
        _q2((total_expenditure / total_sanctioned) * Decimal("100"))
        if total_sanctioned > Decimal("0.00")
        else None
    )

    return FairCostSummaryResponse(
        total_projects_analyzed=len(items),
        total_sanctioned_amount=total_sanctioned,
        total_expenditure_amount=total_expenditure,
        portfolio_utilization_pct=portfolio_util,
        overrun_project_count=sum(1 for i in items if i.expenditure_amount > i.sanctioned_amount),
        elevated_or_high_risk_count=sum(
            1 for i in items if i.risk_classification in ("ELEVATED_RISK", "HIGH_COST_ANOMALY")
        ),
        insufficient_data_count=sum(1 for i in items if i.risk_classification == "INSUFFICIENT_DATA"),
        items=items,
        evaluated_at=datetime.now(timezone.utc),
    )
