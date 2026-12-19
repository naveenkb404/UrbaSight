"""Risk Fusion Engine orchestration, deterministic weighted scoring, and persistence."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.risk_fusion_config import (
    CLASSIFICATION_THRESHOLDS,
    CONFIDENCE_THRESHOLDS,
    MIN_AVAILABLE_DIMENSIONS_FOR_SCORING,
    MIN_COVERAGE_PCT_FOR_SCORING,
    RISK_DIMENSIONS,
    RISK_FUSION_DISCLAIMER,
    SCORING_CONFIG_VERSION,
    SEVERITY_BASE_SCORE,
    classify_confidence,
    classify_risk_score,
)
from app.models.project import Project
from app.models.risk_fusion import RiskAssessment
from app.models.user import User
from app.repositories import risk_fusion_repository
from app.schemas.risk_fusion import (
    CorrelatedFindingGroup,
    DimensionScoreDetail,
    DuplicateSignalRecord,
    NormalizedRiskSignal,
    PortfolioCorrelationItem,
    PortfolioRiskItem,
    RiskAssessmentHistoryItem,
    RiskAssessmentHistoryResponse,
    RiskAssessmentResponse,
    RiskCorrelationsListResponse,
    RiskDimensionsConfigResponse,
    RiskFusionPortfolioResponse,
    RiskFusionSummaryResponse,
)
from app.services import evidence_service, risk_signal_normalizer


def _score_dimension_from_signals(
    signals: List[NormalizedRiskSignal],
    *,
    is_evidence_verified_only: bool = False,
) -> float:
    """Compute a bounded deterministic dimension score (0..100) from non-duplicate signals."""
    active = [
        s
        for s in signals
        if not s.is_duplicate_excluded and s.severity != "INSUFFICIENT_DATA"
    ]
    if not active:
        return 0.0
    if is_evidence_verified_only and all(s.is_verified and s.severity in ("INFO", "LOW") for s in active):
        return 5.0

    scores = sorted((SEVERITY_BASE_SCORE.get(s.severity, 0.0) for s in active), reverse=True)
    primary = scores[0]
    secondary_bonus = sum(val * 0.15 for val in scores[1:4])
    return round(min(100.0, primary + secondary_bonus), 2)


def _compute_data_reliability_score(project: Project, total_evidence: int) -> Tuple[float, float]:
    """Return (data_reliability_risk_score, core_metadata_completeness_pct)."""
    checks = [
        project.start_date is not None and project.expected_completion_date is not None,
        Decimal(project.sanctioned_amount or 0) > Decimal("0"),
        project.latitude is not None and project.longitude is not None,
        bool(project.contractor_name and project.contractor_name.strip()),
        bool(project.implementing_authority and project.implementing_authority.strip()),
        total_evidence > 0,
    ]
    present = sum(1 for c in checks if c)
    completeness_pct = round((present / len(checks)) * 100.0, 2)
    # Higher missingness -> higher DATA_RELIABILITY transparency-gap risk
    reliability_risk = round(((len(checks) - present) / len(checks)) * 100.0, 2)
    return reliability_risk, completeness_pct


def _compute_confidence(
    *,
    coverage_pct: float,
    core_completeness_pct: float,
    total_evidence: int,
    verified_evidence: int,
) -> Tuple[float, str]:
    """Separate confidence calculation (reliability of assessment, independent of risk severity)."""
    if total_evidence == 0:
        evidence_factor = 0.0
    elif verified_evidence == 0:
        evidence_factor = 45.0
    else:
        evidence_factor = min(100.0, 50.0 + (verified_evidence / total_evidence) * 50.0)

    conf = round(
        (0.50 * coverage_pct) + (0.25 * core_completeness_pct) + (0.25 * evidence_factor),
        2,
    )
    return conf, classify_confidence(conf)


def _build_priorities(
    *,
    classification: str,
    dimensions: List[DimensionScoreDetail],
    correlations: List[CorrelatedFindingGroup],
    missing_info: List[str],
) -> List[str]:
    priorities: List[str] = []
    if classification == "INSUFFICIENT_DATA":
        priorities.append(
            "Collect mandatory baseline project data (schedule dates, budget, WGS84 coordinates, and evidence) before assigning a risk rating."
        )
    for corr in correlations:
        priorities.append(f"[{corr.severity}] {corr.title}: {corr.interpretation}")
    for dim in sorted(
        [d for d in dimensions if d.available and (d.raw_score or 0) >= 45.0],
        key=lambda x: -(x.raw_score or 0),
    )[:3]:
        priorities.append(
            f"Inspect {dim.label} (dimension score {dim.raw_score}/100, weight {dim.effective_weight_pct}%)."
        )
    if missing_info:
        priorities.append(
            f"Close {len(missing_info)} data completeness gap(s) documented in missing_information."
        )
    if not priorities:
        priorities.append("Maintain routine periodic milestone and photo-documentation monitoring.")
    return priorities[:6]


def _serialize_assessment(
    assessment: RiskAssessment,
    project: Project,
) -> RiskAssessmentResponse:
    signals = [
        NormalizedRiskSignal(
            signal_id=s.signal_id,
            project_id=s.project_id,
            source_engine=s.source_engine,  # type: ignore[arg-type]
            dimension=s.dimension,  # type: ignore[arg-type]
            finding_type=s.finding_type,
            severity=s.severity,  # type: ignore[arg-type]
            confidence=float(s.confidence) if s.confidence is not None else None,
            evidence_quality=s.evidence_quality,  # type: ignore[arg-type]
            observation=s.observation,
            explanation=s.explanation,
            supporting_references=s.supporting_references or {},
            source_timestamp=s.source_timestamp,
            data_completeness=s.data_completeness or {},
            is_verified=s.is_verified,
            requires_human_review=s.requires_human_review,
            is_duplicate_excluded=s.is_duplicate_excluded,
            duplicate_reason=s.duplicate_reason,
        )
        for s in assessment.signals
    ]
    correlations = [
        CorrelatedFindingGroup(
            correlation_code=c.correlation_code,
            title=c.title,
            severity=c.severity,  # type: ignore[arg-type]
            source_engines=c.source_engines or [],
            signal_ids=c.signal_ids or [],
            rationale=c.rationale,
            interpretation=c.interpretation,
        )
        for c in assessment.correlations
    ]
    dim_details = [DimensionScoreDetail(**d) for d in (assessment.dimension_scores or [])]
    dup_records = [DuplicateSignalRecord(**d) for d in (assessment.duplicate_signals_excluded or [])]

    return RiskAssessmentResponse(
        assessment_id=assessment.id,
        assessment_uid=assessment.assessment_uid,
        project_id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        version_number=assessment.version_number,
        scoring_config_version=assessment.scoring_config_version,
        overall_risk_score=float(assessment.overall_risk_score)
        if assessment.overall_risk_score is not None
        else None,
        risk_classification=assessment.risk_classification,  # type: ignore[arg-type]
        confidence_score=float(assessment.confidence_score),
        confidence_level=assessment.confidence_level,  # type: ignore[arg-type]
        data_coverage_pct=float(assessment.data_coverage_pct),
        evidence_verification_pct=float(assessment.evidence_verification_pct)
        if assessment.evidence_verification_pct is not None
        else None,
        partial_coverage_disclosed=len(assessment.unavailable_dimensions or []) > 0,
        available_dimensions=assessment.available_dimensions or [],
        unavailable_dimensions=assessment.unavailable_dimensions or [],
        dimension_scores=dim_details,
        contributing_engines=assessment.contributing_engines or [],
        contributing_signal_ids=[s.signal_id for s in signals if not s.is_duplicate_excluded],
        signals=signals,
        correlated_groups=correlations,
        duplicate_signals_excluded=dup_records,
        missing_information=assessment.missing_information or [],
        recommended_priorities=assessment.recommended_priorities or [],
        methodology_summary=assessment.methodology_summary or {},
        disclaimer=RISK_FUSION_DISCLAIMER,
        assessed_at=assessment.assessed_at,
    )


def evaluate_and_persist_project_risk(
    db: Session,
    *,
    project_id: int,
    current_user: User,
) -> RiskAssessmentResponse:
    """Run all six engines, normalize/deduplicate/correlate signals, score, and persist new snapshot."""
    project = evidence_service.ensure_project_access(
        db, project_id=project_id, current_user=current_user
    )
    if project.is_archived:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    norm = risk_signal_normalizer.collect_and_normalize_signals(
        db, project=project, current_user=current_user
    )
    signals: List[NormalizedRiskSignal] = norm["signals"]
    excluded_dups: List[DuplicateSignalRecord] = norm["excluded_duplicates"]
    correlations: List[CorrelatedFindingGroup] = norm["correlations"]
    missing_info: List[str] = norm["missing_information"]
    engine_avail: Dict[str, bool] = norm["engine_availability"]
    vis_summary = norm["vision_summary"]

    reliability_risk, core_completeness_pct = _compute_data_reliability_score(
        project, vis_summary.total_evidence
    )

    dim_availability: Dict[str, bool] = {
        "PROJECT_EXECUTION": engine_avail["PROJECT_PULSE"],
        "FINANCIAL": engine_avail["FAIR_COST"],
        "GEOGRAPHICAL": engine_avail["GEO_TEMPORAL"] or engine_avail["TERRA_VERIFY"],
        "EVIDENCE_VERIFICATION": engine_avail["VISION_VERIFY"],
        "NETWORK_RELATIONSHIPS": engine_avail["NETWORK_GUARD"],
        "DATA_RELIABILITY": True,
    }

    available_dims = [d.key for d in RISK_DIMENSIONS if dim_availability[d.key]]
    unavailable_dims = [d.key for d in RISK_DIMENSIONS if not dim_availability[d.key]]

    available_weight_sum = sum(
        d.weight_pct for d in RISK_DIMENSIONS if dim_availability[d.key]
    )
    coverage_pct = round(available_weight_sum, 2)

    dim_details: List[DimensionScoreDetail] = []
    weighted_sum = 0.0
    can_score_overall = (
        coverage_pct >= MIN_COVERAGE_PCT_FOR_SCORING
        and len(available_dims) >= MIN_AVAILABLE_DIMENSIONS_FOR_SCORING
    )

    for d_cfg in RISK_DIMENSIONS:
        is_avail = dim_availability[d_cfg.key]
        dim_sigs = [s for s in signals if s.dimension == d_cfg.key]
        active_cnt = sum(1 for s in dim_sigs if not s.is_duplicate_excluded)
        dup_cnt = sum(1 for s in dim_sigs if s.is_duplicate_excluded)

        if not is_avail:
            dim_details.append(
                DimensionScoreDetail(
                    dimension=d_cfg.key,  # type: ignore[arg-type]
                    label=d_cfg.label,
                    configured_weight_pct=d_cfg.weight_pct,
                    effective_weight_pct=None,
                    available=False,
                    raw_score=None,
                    weighted_contribution=None,
                    signal_count=active_cnt,
                    excluded_duplicate_count=dup_cnt,
                    status="UNAVAILABLE",
                    rationale=f"{d_cfg.rationale} (Unavailable due to missing source data; not treated as zero risk.)",
                )
            )
            continue

        if d_cfg.key == "DATA_RELIABILITY":
            raw_score = reliability_risk
        elif d_cfg.key == "EVIDENCE_VERIFICATION":
            raw_score = _score_dimension_from_signals(
                dim_sigs, is_evidence_verified_only=vis_summary.verified_count > 0
            )
        else:
            raw_score = _score_dimension_from_signals(dim_sigs)

        eff_weight = (
            round((d_cfg.weight_pct / available_weight_sum) * 100.0, 2)
            if available_weight_sum > 0
            else 0.0
        )
        contrib = round((raw_score * eff_weight) / 100.0, 2) if can_score_overall else None
        if contrib is not None:
            weighted_sum += contrib

        dim_details.append(
            DimensionScoreDetail(
                dimension=d_cfg.key,  # type: ignore[arg-type]
                label=d_cfg.label,
                configured_weight_pct=d_cfg.weight_pct,
                effective_weight_pct=eff_weight,
                available=True,
                raw_score=raw_score,
                weighted_contribution=contrib,
                signal_count=active_cnt,
                excluded_duplicate_count=dup_cnt,
                status="AVAILABLE",
                rationale=d_cfg.rationale,
            )
        )

    overall_score: Optional[float] = None
    if can_score_overall:
        # Modest bounded correlation uplift (+3 per high / +1.5 per medium correlation, capped at +8)
        corr_uplift = min(
            8.0,
            sum(3.0 if c.severity == "HIGH" else 1.5 for c in correlations),
        )
        overall_score = round(min(100.0, weighted_sum + corr_uplift), 2)

    classification = classify_risk_score(
        overall_score,
        coverage_pct=coverage_pct,
        available_dimensions_count=len(available_dims),
    )

    confidence_score, confidence_level = _compute_confidence(
        coverage_pct=coverage_pct,
        core_completeness_pct=core_completeness_pct,
        total_evidence=vis_summary.total_evidence,
        verified_evidence=vis_summary.verified_count,
    )

    contributing_engines = sorted(
        {s.source_engine for s in signals if not s.is_duplicate_excluded}
        | {eng for eng, ok in engine_avail.items() if ok}
    )

    priorities = _build_priorities(
        classification=classification,
        dimensions=dim_details,
        correlations=correlations,
        missing_info=missing_info,
    )

    methodology_summary = {
        "scoring_config_version": SCORING_CONFIG_VERSION,
        "partial_coverage_renormalized": len(unavailable_dims) > 0,
        "available_weight_sum_pct": available_weight_sum,
        "min_coverage_pct_for_scoring": MIN_COVERAGE_PCT_FOR_SCORING,
        "min_available_dimensions_for_scoring": MIN_AVAILABLE_DIMENSIONS_FOR_SCORING,
        "duplicate_signals_excluded_count": len(excluded_dups),
        "cross_engine_correlations_count": len(correlations),
        "note": (
            "Weights are renormalized strictly across available dimensions when partial coverage applies "
            "and explicitly disclosed; unavailable dimensions are never scored as zero risk."
        ),
    }

    version_num = risk_fusion_repository.get_next_version_number(db, project.id)
    assessment_uid = f"RFA-{project.id}-V{version_num}-{uuid4().hex[:6].upper()}"

    persisted = risk_fusion_repository.persist_new_assessment_snapshot(
        db,
        assessment_fields={
            "assessment_uid": assessment_uid,
            "project_id": project.id,
            "version_number": version_num,
            "scoring_config_version": SCORING_CONFIG_VERSION,
            "triggered_by_user_id": current_user.id,
            "overall_risk_score": Decimal(str(overall_score)) if overall_score is not None else None,
            "risk_classification": classification,
            "confidence_score": Decimal(str(confidence_score)),
            "confidence_level": confidence_level,
            "data_coverage_pct": Decimal(str(coverage_pct)),
            "evidence_verification_pct": Decimal(str(norm["evidence_verification_pct"]))
            if norm["evidence_verification_pct"] is not None
            else None,
            "available_dimensions": available_dims,
            "unavailable_dimensions": unavailable_dims,
            "dimension_scores": [d.model_dump() for d in dim_details],
            "contributing_engines": contributing_engines,
            "missing_information": missing_info,
            "duplicate_signals_excluded": [d.model_dump() for d in excluded_dups],
            "recommended_priorities": priorities,
            "methodology_summary": methodology_summary,
            "is_latest": True,
        },
        signals_payloads=[
            {
                "project_id": project.id,
                "signal_id": s.signal_id,
                "source_engine": s.source_engine,
                "dimension": s.dimension,
                "finding_type": s.finding_type,
                "severity": s.severity,
                "confidence": Decimal(str(s.confidence)) if s.confidence is not None else None,
                "evidence_quality": s.evidence_quality,
                "observation": s.observation,
                "explanation": s.explanation,
                "supporting_references": s.supporting_references,
                "data_completeness": s.data_completeness,
                "is_verified": s.is_verified,
                "requires_human_review": s.requires_human_review,
                "is_duplicate_excluded": s.is_duplicate_excluded,
                "duplicate_reason": s.duplicate_reason,
                "source_timestamp": s.source_timestamp,
            }
            for s in signals
        ],
        correlations_payloads=[
            {
                "correlation_code": c.correlation_code,
                "title": c.title,
                "severity": c.severity,
                "source_engines": c.source_engines,
                "signal_ids": c.signal_ids,
                "rationale": c.rationale,
                "interpretation": c.interpretation,
            }
            for c in correlations
        ],
    )
    return _serialize_assessment(persisted, project)


def get_or_create_project_assessment(
    db: Session,
    *,
    project_id: int,
    current_user: User,
) -> RiskAssessmentResponse:
    project = evidence_service.ensure_project_access(
        db, project_id=project_id, current_user=current_user
    )
    if project.is_archived:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    latest = risk_fusion_repository.get_latest_assessment(db, project.id)
    if latest is None:
        return evaluate_and_persist_project_risk(
            db, project_id=project.id, current_user=current_user
        )
    return _serialize_assessment(latest, project)


def get_project_history(
    db: Session,
    *,
    project_id: int,
    current_user: User,
    limit: int = 50,
) -> RiskAssessmentHistoryResponse:
    project = evidence_service.ensure_project_access(
        db, project_id=project_id, current_user=current_user
    )
    if project.is_archived:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    rows = risk_fusion_repository.list_assessment_history(db, project.id, limit=limit)
    items = [
        RiskAssessmentHistoryItem(
            assessment_id=r.id,
            assessment_uid=r.assessment_uid,
            version_number=r.version_number,
            scoring_config_version=r.scoring_config_version,
            overall_risk_score=float(r.overall_risk_score)
            if r.overall_risk_score is not None
            else None,
            risk_classification=r.risk_classification,  # type: ignore[arg-type]
            confidence_score=float(r.confidence_score),
            confidence_level=r.confidence_level,  # type: ignore[arg-type]
            data_coverage_pct=float(r.data_coverage_pct),
            evidence_verification_pct=float(r.evidence_verification_pct)
            if r.evidence_verification_pct is not None
            else None,
            contributing_engines=r.contributing_engines or [],
            signal_count=len(r.signals),
            correlation_count=len(r.correlations),
            is_latest=r.is_latest,
            assessed_at=r.assessed_at,
        )
        for r in rows
    ]
    return RiskAssessmentHistoryResponse(
        project_id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        total_versions=len(items),
        items=items,
    )


def _ensure_portfolio_assessments(
    db: Session, *, current_user: User
) -> List[Tuple[Project, RiskAssessmentResponse]]:
    projects = risk_fusion_repository.fetch_authorized_active_projects(db, current_user=current_user)
    results: List[Tuple[Project, RiskAssessmentResponse]] = []
    for p in projects:
        latest = risk_fusion_repository.get_latest_assessment(db, p.id)
        if latest is None:
            resp = evaluate_and_persist_project_risk(db, project_id=p.id, current_user=current_user)
        else:
            resp = _serialize_assessment(latest, p)
        results.append((p, resp))
    return results


def get_portfolio_summary(db: Session, *, current_user: User) -> RiskFusionSummaryResponse:
    pairs = _ensure_portfolio_assessments(db, current_user=current_user)
    review_map = risk_fusion_repository.get_latest_review_status_map(
        db, [p.id for p, _ in pairs]
    )

    portfolio_items = [
        PortfolioRiskItem(
            project_id=p.id,
            project_code=p.project_code,
            project_name=p.project_name,
            district=p.district,
            state=p.state,
            project_category=p.project_category,
            assessment_uid=a.assessment_uid,
            version_number=a.version_number,
            overall_risk_score=a.overall_risk_score,
            risk_classification=a.risk_classification,
            confidence_score=a.confidence_score,
            confidence_level=a.confidence_level,
            data_coverage_pct=a.data_coverage_pct,
            evidence_verification_pct=a.evidence_verification_pct,
            correlation_count=len(a.correlated_groups),
            missing_info_count=len(a.missing_information),
            latest_review_status=review_map.get(p.id),
            assessed_at=a.assessed_at,
        )
        for p, a in pairs
    ]

    dim_accum: Dict[str, List[float]] = {d.key: [] for d in RISK_DIMENSIONS}
    for _, a in pairs:
        for ds in a.dimension_scores:
            if ds.available and ds.raw_score is not None:
                dim_accum[ds.dimension].append(ds.raw_score)
    dim_avgs = {
        k: round(sum(v) / len(v), 2) if v else None for k, v in dim_accum.items()
    }

    priority_rank = {"CRITICAL": 0, "HIGH": 1, "MODERATE": 2, "INSUFFICIENT_DATA": 3, "LOW": 4}
    priority_sorted = sorted(
        portfolio_items,
        key=lambda x: (priority_rank.get(x.risk_classification, 9), -(x.overall_risk_score or -1.0)),
    )
    recent_sorted = sorted(portfolio_items, key=lambda x: x.assessed_at, reverse=True)

    n = len(portfolio_items)
    return RiskFusionSummaryResponse(
        total_projects=n,
        assessed_projects=sum(1 for i in portfolio_items if i.risk_classification != "INSUFFICIENT_DATA"),
        insufficient_data_count=sum(1 for i in portfolio_items if i.risk_classification == "INSUFFICIENT_DATA"),
        low_risk_count=sum(1 for i in portfolio_items if i.risk_classification == "LOW"),
        moderate_risk_count=sum(1 for i in portfolio_items if i.risk_classification == "MODERATE"),
        high_risk_count=sum(1 for i in portfolio_items if i.risk_classification == "HIGH"),
        critical_risk_count=sum(1 for i in portfolio_items if i.risk_classification == "CRITICAL"),
        high_priority_count=sum(
            1 for i in portfolio_items if i.risk_classification in ("HIGH", "CRITICAL")
        ),
        projects_requiring_info_count=sum(1 for i in portfolio_items if i.missing_info_count > 0),
        avg_data_coverage_pct=round(sum(i.data_coverage_pct for i in portfolio_items) / n, 2)
        if n > 0
        else None,
        avg_confidence_score=round(sum(i.confidence_score for i in portfolio_items) / n, 2)
        if n > 0
        else None,
        dimension_averages=dim_avgs,
        priority_projects=priority_sorted[:10],
        recent_assessments=recent_sorted[:10],
        scoring_config_version=SCORING_CONFIG_VERSION,
        disclaimer=RISK_FUSION_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def get_portfolio_list(
    db: Session,
    *,
    current_user: User,
    classification: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> RiskFusionPortfolioResponse:
    summary = get_portfolio_summary(db, current_user=current_user)
    pairs = _ensure_portfolio_assessments(db, current_user=current_user)
    review_map = risk_fusion_repository.get_latest_review_status_map(
        db, [p.id for p, _ in pairs]
    )
    items = [
        PortfolioRiskItem(
            project_id=p.id,
            project_code=p.project_code,
            project_name=p.project_name,
            district=p.district,
            state=p.state,
            project_category=p.project_category,
            assessment_uid=a.assessment_uid,
            version_number=a.version_number,
            overall_risk_score=a.overall_risk_score,
            risk_classification=a.risk_classification,
            confidence_score=a.confidence_score,
            confidence_level=a.confidence_level,
            data_coverage_pct=a.data_coverage_pct,
            evidence_verification_pct=a.evidence_verification_pct,
            correlation_count=len(a.correlated_groups),
            missing_info_count=len(a.missing_information),
            latest_review_status=review_map.get(p.id),
            assessed_at=a.assessed_at,
        )
        for p, a in pairs
    ]
    if classification:
        cls_up = classification.strip().upper()
        items = [i for i in items if i.risk_classification == cls_up]

    items.sort(key=lambda x: -(x.overall_risk_score or -1.0))
    total = len(items)
    start = (page - 1) * page_size
    return RiskFusionPortfolioResponse(
        items=items[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        disclaimer=summary.disclaimer,
        evaluated_at=datetime.now(timezone.utc),
    )


def get_dimensions_config() -> RiskDimensionsConfigResponse:
    return RiskDimensionsConfigResponse(
        scoring_config_version=SCORING_CONFIG_VERSION,
        dimensions=[
            {
                "dimension": d.key,
                "label": d.label,
                "weight_pct": d.weight_pct,
                "source_engines": list(d.source_engines),
                "rationale": d.rationale,
            }
            for d in RISK_DIMENSIONS
        ],
        classification_thresholds={k: [v[0], v[1]] for k, v in CLASSIFICATION_THRESHOLDS.items()},
        confidence_thresholds={k: [v[0], v[1]] for k, v in CONFIDENCE_THRESHOLDS.items()},
        min_coverage_pct_for_scoring=MIN_COVERAGE_PCT_FOR_SCORING,
        min_available_dimensions_for_scoring=MIN_AVAILABLE_DIMENSIONS_FOR_SCORING,
        disclaimer=RISK_FUSION_DISCLAIMER,
    )


def list_portfolio_correlations(
    db: Session,
    *,
    current_user: User,
    page: int = 1,
    page_size: int = 25,
) -> RiskCorrelationsListResponse:
    pairs = _ensure_portfolio_assessments(db, current_user=current_user)
    all_corrs: List[PortfolioCorrelationItem] = []
    for p, a in pairs:
        for corr in a.correlated_groups:
            all_corrs.append(
                PortfolioCorrelationItem(
                    project_id=p.id,
                    project_code=p.project_code,
                    project_name=p.project_name,
                    assessment_uid=a.assessment_uid,
                    correlation=corr,
                )
            )
    total = len(all_corrs)
    start = (page - 1) * page_size
    return RiskCorrelationsListResponse(
        items=all_corrs[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        disclaimer=RISK_FUSION_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )
