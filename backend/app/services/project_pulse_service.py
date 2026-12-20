from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.project_auth import (
    ensure_official_project_access,
    resolve_official_geo_filters,
)
from app.models.project import Project
from app.models.user import User
from app.repositories import project_repository
from app.schemas.project_pulse import (
    HealthIndicator,
    ProjectPulseAnalysisResponse,
    ProjectPulseSummaryResponse,
    PublicProjectPulseResponse,
    PulseRiskIndicator,
    RiskSeverity,
    TimelineCondition,
)

ANALYSIS_DISCLAIMER = (
    "ProjectPulse indicators are deterministic monitoring signals intended for human review "
    "and verification, not proof of wrongdoing."
)

_SEVERITY_ORDER: Dict[RiskSeverity, int] = {
    "INSUFFICIENT_DATA": 0,
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}


@dataclass(frozen=True)
class PulseMetrics:
    reported_progress: Decimal
    expected_progress: Optional[Decimal]
    progress_gap: Optional[Decimal]
    days_remaining: Optional[int]
    elapsed_days: Optional[int]
    days_since_last_update: int
    budget_utilization_pct: Optional[Decimal]
    missing_fields: Tuple[str, ...]


def _q2(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _compute_metrics(project: Project, as_of_date: date, now_utc: datetime) -> PulseMetrics:
    """Stage 1-3: Validate inputs and compute deterministic schedule/progress metrics."""
    reported = _q2(Decimal(project.reported_progress or 0))
    missing: List[str] = []

    if project.start_date is None:
        missing.append("start_date")
    if project.expected_completion_date is None:
        missing.append("expected_completion_date")

    expected_progress: Optional[Decimal] = None
    progress_gap: Optional[Decimal] = None
    days_remaining: Optional[int] = None
    elapsed_days: Optional[int] = None

    if project.expected_completion_date is not None:
        days_remaining = (project.expected_completion_date - as_of_date).days

    if project.start_date is not None:
        elapsed_days = (as_of_date - project.start_date).days

    if (
        project.start_date is not None
        and project.expected_completion_date is not None
        and project.expected_completion_date > project.start_date
    ):
        total_days = (project.expected_completion_date - project.start_date).days
        if as_of_date <= project.start_date:
            expected_progress = Decimal("0.00")
        elif as_of_date >= project.expected_completion_date:
            expected_progress = Decimal("100.00")
        else:
            ratio = (Decimal(elapsed_days or 0) / Decimal(total_days)) * Decimal("100")
            expected_progress = _q2(ratio)
        progress_gap = _q2(reported - expected_progress)

    updated_at = project.updated_at or now_utc
    if updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=timezone.utc)
    days_since_update = max(0, (now_utc - updated_at).days)

    sanctioned = Decimal(project.sanctioned_amount or 0)
    expenditure = Decimal(project.expenditure_amount or 0)
    budget_utilization_pct = (
        _q2((expenditure / sanctioned) * Decimal("100")) if sanctioned > 0 else None
    )

    return PulseMetrics(
        reported_progress=reported,
        expected_progress=expected_progress,
        progress_gap=progress_gap,
        days_remaining=days_remaining,
        elapsed_days=elapsed_days,
        days_since_last_update=days_since_update,
        budget_utilization_pct=budget_utilization_pct,
        missing_fields=tuple(missing),
    )


def _detect_indicators(
    project: Project,
    metrics: PulseMetrics,
) -> List[PulseRiskIndicator]:
    """Stage 4: Detect traceable schedule, progress, inactivity, and consistency anomalies."""
    indicators: List[PulseRiskIndicator] = []
    status_lower = (project.project_status or "").strip().lower()
    is_completed = metrics.reported_progress >= Decimal("100.00") or status_lower == "completed"

    if metrics.missing_fields and not is_completed:
        indicators.append(
            PulseRiskIndicator(
                code="TIMELINE_INSUFFICIENT_DATA",
                title="Incomplete Project Timeline Metadata",
                severity="INSUFFICIENT_DATA",
                metric=", ".join(metrics.missing_fields),
                detail=(
                    f"Missing timeline field(s): {', '.join(metrics.missing_fields)}. "
                    "Expected progress cannot be computed without fabricating schedule dates."
                ),
            )
        )

    if status_lower == "completed" and metrics.reported_progress < Decimal("100.00"):
        indicators.append(
            PulseRiskIndicator(
                code="STATUS_PROGRESS_INCONSISTENCY",
                title="Status Marked Completed Below 100% Progress",
                severity="MEDIUM",
                metric=f"{metrics.reported_progress}% vs Completed",
                detail=(
                    f"Project status is '{project.project_status}' while reported physical progress "
                    f"is {metrics.reported_progress}%."
                ),
            )
        )
    elif metrics.reported_progress >= Decimal("100.00") and status_lower in ("sanctioned", "not started"):
        indicators.append(
            PulseRiskIndicator(
                code="STATUS_PROGRESS_INCONSISTENCY",
                title="Progress Reached 100% Without Status Update",
                severity="MEDIUM",
                metric=f"100% vs {project.project_status}",
                detail=(
                    f"Reported progress is {metrics.reported_progress}% while project status "
                    f"remains '{project.project_status}'."
                ),
            )
        )

    if not is_completed:
        if metrics.days_remaining is not None and metrics.days_remaining < 0:
            overdue_days = abs(metrics.days_remaining)
            sev: RiskSeverity = "CRITICAL" if overdue_days > 60 or metrics.reported_progress < Decimal("70") else "HIGH"
            indicators.append(
                PulseRiskIndicator(
                    code="DEADLINE_EXCEEDED",
                    title="Expected Completion Deadline Exceeded",
                    severity=sev,
                    metric=f"+{overdue_days} days overdue",
                    detail=(
                        f"Project is {overdue_days} day(s) past expected completion date "
                        f"({project.expected_completion_date}) at {metrics.reported_progress}% progress."
                    ),
                )
            )
        elif (
            metrics.days_remaining is not None
            and 0 <= metrics.days_remaining <= 30
            and metrics.reported_progress < Decimal("85.00")
        ):
            indicators.append(
                PulseRiskIndicator(
                    code="DEADLINE_APPROACHING_LOW_PROGRESS",
                    title="Approaching Deadline With Significant Remaining Work",
                    severity="HIGH",
                    metric=f"{metrics.days_remaining}d left / {metrics.reported_progress}% done",
                    detail=(
                        f"Only {metrics.days_remaining} day(s) remain until {project.expected_completion_date} "
                        f"while reported progress is {metrics.reported_progress}%."
                    ),
                )
            )

        if metrics.progress_gap is not None and metrics.progress_gap <= Decimal("-10.00"):
            sev = "HIGH" if metrics.progress_gap <= Decimal("-25.00") else "MEDIUM"
            indicators.append(
                PulseRiskIndicator(
                    code="PROGRESS_BEHIND_SCHEDULE",
                    title="Reported Progress Trails Linear Timeline Baseline",
                    severity=sev,
                    metric=f"{metrics.progress_gap}% variance",
                    detail=(
                        f"Reported progress ({metrics.reported_progress}%) trails elapsed-time "
                        f"baseline ({metrics.expected_progress}%) by {abs(metrics.progress_gap)} percentage points."
                    ),
                )
            )

        if (
            metrics.elapsed_days is not None
            and metrics.elapsed_days >= 30
            and metrics.reported_progress == Decimal("0.00")
        ):
            indicators.append(
                PulseRiskIndicator(
                    code="ZERO_PROGRESS_PAST_START",
                    title="No Reported Progress After Start Date",
                    severity="HIGH",
                    metric=f"{metrics.elapsed_days} days elapsed / 0%",
                    detail=(
                        f"{metrics.elapsed_days} day(s) have elapsed since start_date "
                        f"({project.start_date}) with 0% reported progress."
                    ),
                )
            )

        if (
            metrics.elapsed_days is not None
            and metrics.elapsed_days < 0
            and metrics.reported_progress > Decimal("0.00")
        ):
            indicators.append(
                PulseRiskIndicator(
                    code="PREMATURE_PROGRESS_BEFORE_START",
                    title="Progress Reported Before Scheduled Start Date",
                    severity="MEDIUM",
                    metric=f"{metrics.reported_progress}% before {project.start_date}",
                    detail=(
                        f"Reported progress is {metrics.reported_progress}% even though start_date "
                        f"({project.start_date}) is in the future."
                    ),
                )
            )

        if (
            metrics.days_since_last_update >= 45
            and Decimal("0.00") < metrics.reported_progress < Decimal("100.00")
        ):
            sev = "HIGH" if metrics.days_since_last_update >= 90 else "MEDIUM"
            indicators.append(
                PulseRiskIndicator(
                    code="PROGRESS_STALLED_INACTIVE",
                    title="Potentially Stalled Project Record",
                    severity=sev,
                    metric=f"{metrics.days_since_last_update} days since update",
                    detail=(
                        f"No progress update recorded for {metrics.days_since_last_update} days "
                        f"while project remains incomplete at {metrics.reported_progress}%."
                    ),
                )
            )

        if (
            metrics.budget_utilization_pct is not None
            and (metrics.budget_utilization_pct - metrics.reported_progress) >= Decimal("25.00")
        ):
            delta = _q2(metrics.budget_utilization_pct - metrics.reported_progress)
            indicators.append(
                PulseRiskIndicator(
                    code="PROGRESS_SPEND_DIVERGENCE",
                    title="Expenditure Utilization Outpaces Physical Progress",
                    severity="HIGH",
                    metric=f"{metrics.budget_utilization_pct}% spent vs {metrics.reported_progress}% progress",
                    detail=(
                        f"Budget utilization ({metrics.budget_utilization_pct}%) exceeds reported "
                        f"progress ({metrics.reported_progress}%) by {delta} percentage points."
                    ),
                )
            )

    return indicators


def _classify_timeline_and_risk(
    project: Project,
    metrics: PulseMetrics,
    indicators: List[PulseRiskIndicator],
) -> Tuple[TimelineCondition, RiskSeverity, HealthIndicator, Optional[int]]:
    """Stage 5: Derive timeline condition, risk severity, and deterministic health score."""
    status_lower = (project.project_status or "").strip().lower()
    is_completed = metrics.reported_progress >= Decimal("100.00") and status_lower == "completed"

    if is_completed:
        condition: TimelineCondition = "COMPLETED"
    elif metrics.reported_progress >= Decimal("100.00"):
        condition = "COMPLETED"
    elif metrics.days_remaining is not None and metrics.days_remaining < 0:
        condition = "OVERDUE"
    elif (
        metrics.days_remaining is not None
        and 0 <= metrics.days_remaining <= 30
        and metrics.reported_progress < Decimal("85.00")
    ):
        condition = "DEADLINE_APPROACHING"
    elif metrics.expected_progress is None and metrics.days_remaining is None:
        condition = "INSUFFICIENT_DATA"
    elif metrics.elapsed_days is not None and metrics.elapsed_days < 0 and metrics.reported_progress == Decimal("0.00"):
        condition = "NOT_STARTED"
    elif metrics.progress_gap is not None and metrics.progress_gap <= Decimal("-25.00"):
        condition = "SEVERELY_DELAYED"
    elif metrics.progress_gap is not None and metrics.progress_gap <= Decimal("-10.00"):
        condition = "DELAYED"
    elif metrics.days_since_last_update >= 45 and Decimal("0.00") < metrics.reported_progress < Decimal("100.00"):
        condition = "STALLED"
    elif metrics.expected_progress is None:
        condition = "INSUFFICIENT_DATA"
    else:
        condition = "ON_TRACK"

    non_data_indicators = [ind for ind in indicators if ind.severity != "INSUFFICIENT_DATA"]
    if not non_data_indicators:
        if condition == "INSUFFICIENT_DATA":
            return condition, "INSUFFICIENT_DATA", "INSUFFICIENT_DATA", None
        return condition, "LOW", "HEALTHY", 95 if condition != "COMPLETED" else 100

    max_sev = max(non_data_indicators, key=lambda ind: _SEVERITY_ORDER[ind.severity]).severity

    penalties = {"LOW": 5, "MEDIUM": 15, "HIGH": 30, "CRITICAL": 45, "INSUFFICIENT_DATA": 0}
    total_penalty = sum(penalties[ind.severity] for ind in non_data_indicators)
    score = max(10, min(100, 100 - total_penalty))

    if max_sev == "CRITICAL":
        health: HealthIndicator = "CRITICAL"
    elif max_sev == "HIGH":
        health = "AT_RISK"
    elif max_sev == "MEDIUM":
        health = "WATCH"
    else:
        health = "HEALTHY"

    return condition, max_sev, health, score


def _build_explanation_and_recommendations(
    project: Project,
    metrics: PulseMetrics,
    condition: TimelineCondition,
    indicators: List[PulseRiskIndicator],
) -> Tuple[str, List[str]]:
    """Stages 6-7: Generate traceable human-readable explanation and follow-up actions."""
    parts = [
        f"Project {project.project_code} ({project.project_name}) reports {metrics.reported_progress}% "
        f"progress with status '{project.project_status}'."
    ]
    if metrics.expected_progress is not None:
        parts.append(
            f"Based on its schedule ({project.start_date} to {project.expected_completion_date}), "
            f"linear expected progress is {metrics.expected_progress}% (variance {metrics.progress_gap}%)."
        )
    elif condition == "INSUFFICIENT_DATA":
        parts.append(
            "Schedule baseline dates (start_date and/or expected_completion_date) are incomplete, "
            "so expected progress is intentionally omitted."
        )

    non_info = [ind for ind in indicators if ind.severity != "INSUFFICIENT_DATA"]
    if non_info:
        parts.append(
            f"Detected {len(non_info)} monitoring signal(s): "
            + "; ".join(f"{ind.title} ({ind.metric})" for ind in non_info)
            + "."
        )
    else:
        parts.append(f"Timeline assessment is {condition} with no schedule anomalies detected.")

    recommendations: List[str] = []
    codes = {ind.code for ind in indicators}
    if "TIMELINE_INSUFFICIENT_DATA" in codes:
        recommendations.append(
            "Populate sanctioned start_date and expected_completion_date in the project record to enable schedule variance tracking."
        )
    if "DEADLINE_EXCEEDED" in codes:
        recommendations.append(
            "Conduct a site progress inspection and review formal time-extension approvals or liquidated-damage clauses."
        )
    if "DEADLINE_APPROACHING_LOW_PROGRESS" in codes:
        recommendations.append(
            "Request an updated milestone recovery schedule from the implementing authority before the target deadline."
        )
    if "PROGRESS_BEHIND_SCHEDULE" in codes or "ZERO_PROGRESS_PAST_START" in codes:
        recommendations.append(
            "Verify work-order mobilization records and physical site readiness to identify execution bottlenecks."
        )
    if "PROGRESS_STALLED_INACTIVE" in codes:
        recommendations.append(
            "Verify whether site execution is paused and log an updated field inspection progress report."
        )
    if "PROGRESS_SPEND_DIVERGENCE" in codes:
        recommendations.append(
            "Cross-check measurement books and milestone disbursement vouchers against verified physical work completed."
        )
    if "STATUS_PROGRESS_INCONSISTENCY" in codes:
        recommendations.append(
            "Reconcile the project's lifecycle status field against verified physical progress records."
        )
    if not recommendations:
        recommendations.append(
            "Continue periodic milestone reporting and standard field verification."
        )

    return " ".join(parts), recommendations


def analyze_project(
    project: Project,
    *,
    reference_date: Optional[date] = None,
) -> ProjectPulseAnalysisResponse:
    """Run deterministic ProjectPulse AI analysis on a single persisted Project."""
    now_utc = datetime.now(timezone.utc)
    as_of = reference_date or now_utc.date()

    metrics = _compute_metrics(project, as_of, now_utc)
    indicators = _detect_indicators(project, metrics)
    condition, risk_severity, health_indicator, health_score = _classify_timeline_and_risk(
        project, metrics, indicators
    )
    explanation, recommendations = _build_explanation_and_recommendations(
        project, metrics, condition, indicators
    )

    return ProjectPulseAnalysisResponse(
        project_id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        project_category=project.project_category,
        project_status=project.project_status,
        district=project.district,
        state=project.state,
        reported_progress=metrics.reported_progress,
        expected_progress=metrics.expected_progress,
        progress_gap=metrics.progress_gap,
        start_date=project.start_date,
        expected_completion_date=project.expected_completion_date,
        days_remaining=metrics.days_remaining,
        days_since_last_update=metrics.days_since_last_update,
        budget_utilization_pct=metrics.budget_utilization_pct,
        timeline_condition=condition,
        health_indicator=health_indicator,
        health_score=health_score,
        risk_severity=risk_severity,
        risk_indicators=indicators,
        explanation=explanation,
        recommended_actions=recommendations,
        data_references={
            "project_id": project.id,
            "project_code": project.project_code,
            "start_date": project.start_date.isoformat() if project.start_date else None,
            "expected_completion_date": (
                project.expected_completion_date.isoformat()
                if project.expected_completion_date
                else None
            ),
            "reported_progress": str(metrics.reported_progress),
            "sanctioned_amount": str(project.sanctioned_amount),
            "expenditure_amount": str(project.expenditure_amount),
            "project_status": project.project_status,
            "updated_at": project.updated_at.isoformat() if project.updated_at else None,
            "as_of_date": as_of.isoformat(),
        },
        analysis_disclaimer=ANALYSIS_DISCLAIMER,
        evaluated_at=now_utc,
    )


def get_project_pulse_for_id(
    db: Session,
    *,
    project_id: int,
    current_user: Optional[User] = None,
    reference_date: Optional[date] = None,
) -> ProjectPulseAnalysisResponse:
    """Fetch a project from PostgreSQL and return full ProjectPulse analysis."""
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
    return analyze_project(project, reference_date=reference_date)


def get_public_project_pulse_for_id(
    db: Session,
    *,
    project_id: int,
    reference_date: Optional[date] = None,
) -> PublicProjectPulseResponse:
    """Return permitted public transparency progress assessment for an active project."""
    project = project_repository.get_by_id(db, project_id)
    if project is None or project.is_archived:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    full = analyze_project(project, reference_date=reference_date)
    return PublicProjectPulseResponse(
        project_id=full.project_id,
        project_code=full.project_code,
        project_name=full.project_name,
        project_category=full.project_category,
        project_status=full.project_status,
        district=full.district,
        state=full.state,
        reported_progress=full.reported_progress,
        expected_progress=full.expected_progress,
        expected_completion_date=full.expected_completion_date,
        timeline_condition=full.timeline_condition,
        health_indicator=full.health_indicator,
        explanation=full.explanation,
        evaluated_at=full.evaluated_at,
    )


def get_project_pulse_summary(
    db: Session,
    *,
    current_user: Optional[User] = None,
    search: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    reference_date: Optional[date] = None,
) -> ProjectPulseSummaryResponse:
    """Evaluate active projects in PostgreSQL and aggregate portfolio pulse counts."""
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
    items = [analyze_project(p, reference_date=reference_date) for p in projects]
    now_utc = datetime.now(timezone.utc)

    return ProjectPulseSummaryResponse(
        total_projects_analyzed=len(items),
        on_track_count=sum(1 for i in items if i.timeline_condition in ("ON_TRACK", "COMPLETED", "NOT_STARTED")),
        delayed_count=sum(
            1 for i in items if i.timeline_condition in ("DELAYED", "SEVERELY_DELAYED", "DEADLINE_APPROACHING")
        ),
        overdue_count=sum(1 for i in items if i.timeline_condition == "OVERDUE"),
        stalled_count=sum(1 for i in items if i.timeline_condition == "STALLED"),
        insufficient_data_count=sum(1 for i in items if i.timeline_condition == "INSUFFICIENT_DATA"),
        high_or_critical_risk_count=sum(1 for i in items if i.risk_severity in ("HIGH", "CRITICAL")),
        items=items,
        evaluated_at=now_utc,
    )
