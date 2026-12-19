"""Normalizes findings from all six UrbaSight intelligence engines into a common
traceable RiskSignal format, deduplicates overlapping observations, and identifies
cross-engine correlations without conflating correlation with causation or fraud.
"""

from datetime import datetime, timezone
import hashlib
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.user import User
from app.repositories import geotemporal_repository
from app.schemas.risk_fusion import (
    CorrelatedFindingGroup,
    DuplicateSignalRecord,
    EvidenceQualityType,
    NormalizedRiskSignal,
    NormalizedSeverity,
    SourceEngine,
)
from app.services import (
    fair_cost_service,
    geotemporal_service,
    network_guard_service,
    project_pulse_service,
    terra_verify_service,
    vision_verify_service,
)


def _sig_id(engine: str, project_id: int, code: str) -> str:
    digest = hashlib.sha256(f"{engine}|{project_id}|{code}".encode("utf-8")).hexdigest()[:8].upper()
    return f"SIG-{engine[:2]}-{digest}"


def _norm_severity(raw: Optional[str]) -> NormalizedSeverity:
    val = (raw or "INFO").strip().upper()
    if val in ("INSUFFICIENT_DATA", "INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"):
        return val  # type: ignore[return-value]
    if val in ("MODERATE", "WATCH"):
        return "MEDIUM"
    if val in ("ELEVATED", "AT_RISK"):
        return "HIGH"
    return "INFO"


def collect_and_normalize_signals(
    db: Session,
    *,
    project: Project,
    current_user: User,
) -> Dict[str, Any]:
    """Invoke all six independent engines and normalize their outputs into common signals."""
    now = datetime.now(timezone.utc)
    signals: List[NormalizedRiskSignal] = []
    missing_info: List[str] = []
    engine_availability: Dict[SourceEngine, bool] = {
        "PROJECT_PULSE": False,
        "FAIR_COST": False,
        "GEO_TEMPORAL": False,
        "VISION_VERIFY": False,
        "NETWORK_GUARD": False,
        "TERRA_VERIFY": False,
    }

    # 1. ProjectPulse AI
    pulse = project_pulse_service.analyze_project(project)
    pulse_has_timeline = pulse.timeline_condition != "INSUFFICIENT_DATA"
    engine_availability["PROJECT_PULSE"] = pulse_has_timeline
    if not pulse_has_timeline:
        missing_info.append("Project start_date or expected_completion_date missing (ProjectPulse timeline unavailable).")
    for ind in pulse.risk_indicators:
        sev = _norm_severity(ind.severity)
        eq: EvidenceQualityType = (
            "INSUFFICIENT_INFORMATION" if sev == "INSUFFICIENT_DATA" else "ANALYTICAL_OBSERVATION"
        )
        signals.append(
            NormalizedRiskSignal(
                signal_id=_sig_id("PROJECT_PULSE", project.id, ind.code),
                project_id=project.id,
                source_engine="PROJECT_PULSE",
                dimension="DATA_RELIABILITY" if sev == "INSUFFICIENT_DATA" else "PROJECT_EXECUTION",
                finding_type=ind.code,
                severity=sev,
                confidence=None,  # ProjectPulse is deterministic and does not emit probabilistic confidence
                evidence_quality=eq,
                observation=f"{ind.title} ({ind.metric})",
                explanation=ind.detail,
                supporting_references={
                    "original_code": ind.code,
                    "timeline_condition": pulse.timeline_condition,
                    "reported_progress": str(pulse.reported_progress),
                    "expected_progress": str(pulse.expected_progress) if pulse.expected_progress is not None else None,
                },
                source_timestamp=pulse.evaluated_at,
                data_completeness={"timeline_available": pulse_has_timeline},
                is_verified=False,
                requires_human_review=sev in ("MEDIUM", "HIGH", "CRITICAL"),
            )
        )

    # 2. FairCost AI
    peers_map = geotemporal_repository.fetch_category_peers_map(db, [project])
    peers = peers_map.get(project.project_category.strip().lower(), [])
    fair_cost = fair_cost_service.analyze_project(project, category_peers=peers)
    fc_available = fair_cost.risk_classification != "INSUFFICIENT_DATA"
    engine_availability["FAIR_COST"] = fc_available
    if not fc_available:
        missing_info.append("Sanctioned budget is zero or missing (FairCost financial assessment unavailable).")
    if fair_cost.category_benchmark.peer_comparison_status == "INSUFFICIENT_PEERS":
        missing_info.append(
            f"Fewer than 2 active peer projects in category '{project.project_category}' for FairCost peer benchmarking."
        )
    for ind in fair_cost.risk_indicators:
        sev = _norm_severity(ind.severity)
        eq = "INSUFFICIENT_INFORMATION" if sev == "INSUFFICIENT_DATA" else "ANALYTICAL_OBSERVATION"
        signals.append(
            NormalizedRiskSignal(
                signal_id=_sig_id("FAIR_COST", project.id, ind.code),
                project_id=project.id,
                source_engine="FAIR_COST",
                dimension="DATA_RELIABILITY" if sev == "INSUFFICIENT_DATA" else "FINANCIAL",
                finding_type=ind.code,
                severity=sev,
                confidence=None,
                evidence_quality=eq,
                observation=f"{ind.title} ({ind.metric})",
                explanation=ind.detail,
                supporting_references={
                    "original_code": ind.code,
                    "risk_classification": fair_cost.risk_classification,
                    "sanctioned_amount": str(fair_cost.sanctioned_amount),
                    "expenditure_amount": str(fair_cost.expenditure_amount),
                    "utilization_pct": str(fair_cost.expenditure_utilization_pct)
                    if fair_cost.expenditure_utilization_pct is not None
                    else None,
                },
                source_timestamp=fair_cost.evaluated_at,
                data_completeness={
                    "budget_available": fc_available,
                    "peer_status": fair_cost.category_benchmark.peer_comparison_status,
                },
                is_verified=False,
                requires_human_review=sev in ("MEDIUM", "HIGH", "CRITICAL"),
            )
        )

    # 3. GeoTemporal AI
    geo = geotemporal_service.get_project_geotemporal(db, project_id=project.id)
    engine_availability["GEO_TEMPORAL"] = geo.has_coordinates
    if not geo.has_coordinates:
        missing_info.append("WGS84 latitude/longitude coordinates missing (PostGIS spatial analysis unavailable).")
    for f in geo.findings:
        sev = _norm_severity(f.severity)
        eq = "INSUFFICIENT_INFORMATION" if sev == "INSUFFICIENT_DATA" else "ANALYTICAL_OBSERVATION"
        signals.append(
            NormalizedRiskSignal(
                signal_id=_sig_id("GEO_TEMPORAL", project.id, f.finding_id),
                project_id=project.id,
                source_engine="GEO_TEMPORAL",
                dimension="DATA_RELIABILITY" if sev == "INSUFFICIENT_DATA" else "GEOGRAPHICAL",
                finding_type=f.classification,
                severity=sev,
                confidence=None,
                evidence_quality=eq,
                observation=f.classification.replace("_", " "),
                explanation=f.explanation,
                supporting_references={
                    "original_finding_id": f.finding_id,
                    "supporting_project_codes": f.supporting_project_codes,
                    "methodology": f.methodology,
                },
                source_timestamp=geo.evaluated_at,
                data_completeness={"has_coordinates": geo.has_coordinates},
                is_verified=False,
                requires_human_review=sev in ("MEDIUM", "HIGH", "CRITICAL"),
            )
        )

    # 4. VisionVerify AI (Evidence Management & Progress Comparison)
    vis_summary = vision_verify_service.get_project_vision_summary(
        db, project_id=project.id, current_user=current_user
    )
    vis_comp = vision_verify_service.get_progress_comparison(
        db, project_id=project.id, current_user=current_user
    )
    has_evidence = vis_summary.total_evidence > 0
    engine_availability["VISION_VERIFY"] = has_evidence or vis_comp.consistency_status == "POTENTIAL_INCONSISTENCY"
    evidence_verification_pct: Optional[float] = (
        round((vis_summary.verified_count / vis_summary.total_evidence) * 100.0, 2)
        if vis_summary.total_evidence > 0
        else None
    )
    if vis_summary.total_evidence == 0:
        missing_info.append("No photographic or document evidence submitted for VisionVerify inspection.")
    elif vis_summary.verified_count == 0:
        missing_info.append(
            f"{vis_summary.total_evidence} evidence item(s) submitted but none have completed human verification."
        )

    for vf in vis_comp.findings:
        code = str(vf.get("code", "VISION_FINDING"))
        sev = _norm_severity(str(vf.get("severity", "INFO")))
        is_verified_sig = code == "HUMAN_VERIFIED_VISUAL_EVIDENCE_PRESENT" and vis_summary.verified_count > 0
        if is_verified_sig:
            eq = "VERIFIED_EVIDENCE"
        elif code == "NO_ANALYZED_VISUAL_EVIDENCE":
            eq = "INSUFFICIENT_INFORMATION"
        elif vis_summary.verified_count > 0:
            eq = "VERIFIED_EVIDENCE"
        else:
            eq = "UNVERIFIED_OBSERVATION"

        signals.append(
            NormalizedRiskSignal(
                signal_id=_sig_id("VISION_VERIFY", project.id, code),
                project_id=project.id,
                source_engine="VISION_VERIFY",
                dimension="DATA_RELIABILITY" if code == "NO_ANALYZED_VISUAL_EVIDENCE" else "EVIDENCE_VERIFICATION",
                finding_type=code,
                severity=sev,
                confidence=None,
                evidence_quality=eq,
                observation=f"VisionVerify: {vis_comp.consistency_status}",
                explanation=str(vf.get("detail", vis_comp.explanation)),
                supporting_references={
                    "original_code": code,
                    "consistency_status": vis_comp.consistency_status,
                    "total_evidence": vis_summary.total_evidence,
                    "verified_count": vis_summary.verified_count,
                    "evidence_uids": [e.evidence_uid for e in vis_summary.evidence_items[:10]],
                },
                source_timestamp=vis_comp.evaluated_at,
                data_completeness={
                    "total_evidence": vis_summary.total_evidence,
                    "analyzed_count": vis_summary.analyzed_count,
                    "verified_count": vis_summary.verified_count,
                },
                is_verified=is_verified_sig,
                requires_human_review=not is_verified_sig,
            )
        )

    # 5. NetworkGuard AI
    net = network_guard_service.get_project_network(
        db, current_user=current_user, project_id=project.id
    )
    net_available = net.analysis_status != "INSUFFICIENT_DATA"
    engine_availability["NETWORK_GUARD"] = net_available
    if net.contractor_name is None:
        missing_info.append("Contractor name missing (contractor concentration & shared-contractor checks unavailable).")
    if net.implementing_authority is None:
        missing_info.append("Implementing authority missing (authority association checks unavailable).")
    for nf in net.findings:
        sev = _norm_severity(nf.severity)
        eq = "INSUFFICIENT_INFORMATION" if nf.finding_type == "INSUFFICIENT_NETWORK_DATA" else "ANALYTICAL_OBSERVATION"
        signals.append(
            NormalizedRiskSignal(
                signal_id=_sig_id("NETWORK_GUARD", project.id, nf.finding_id),
                project_id=project.id,
                source_engine="NETWORK_GUARD",
                dimension="DATA_RELIABILITY" if nf.finding_type == "INSUFFICIENT_NETWORK_DATA" else "NETWORK_RELATIONSHIPS",
                finding_type=nf.finding_type,
                severity=sev,
                confidence=None,
                evidence_quality=eq,
                observation=nf.title,
                explanation=nf.explanation,
                supporting_references={
                    "original_finding_id": nf.finding_id,
                    "related_project_ids": nf.related_project_ids,
                    "related_entities": [e.model_dump() for e in nf.related_entities],
                    "methodology": nf.calculation_methodology,
                },
                source_timestamp=net.evaluated_at,
                data_completeness=nf.data_completeness,
                is_verified=False,
                requires_human_review=sev in ("MEDIUM", "HIGH", "CRITICAL"),
            )
        )

    # 6. TerraVerify AI
    terra = terra_verify_service.get_project_verification(
        db, current_user=current_user, project_id=project.id
    )
    engine_availability["TERRA_VERIFY"] = terra.location_consistency.has_coordinates
    if terra.terrain_analysis.terrain_data_status == "INSUFFICIENT_TERRAIN_DATA":
        missing_info.append("Authoritative DEM terrain dataset not configured (TerraVerify elevation/slope unavailable).")
    if terra.location_consistency.boundary_verification_status == "INSUFFICIENT_BOUNDARY_DATA":
        missing_info.append(
            "Authoritative administrative boundary dataset not configured (TerraVerify polygon check unavailable)."
        )
    for tf in terra.findings:
        sev = _norm_severity(tf.severity)
        eq = (
            "INSUFFICIENT_INFORMATION"
            if tf.finding_type == "INSUFFICIENT_GEOGRAPHICAL_DATA"
            else "ANALYTICAL_OBSERVATION"
        )
        signals.append(
            NormalizedRiskSignal(
                signal_id=_sig_id("TERRA_VERIFY", project.id, tf.finding_id),
                project_id=project.id,
                source_engine="TERRA_VERIFY",
                dimension="DATA_RELIABILITY" if tf.finding_type == "INSUFFICIENT_GEOGRAPHICAL_DATA" else "GEOGRAPHICAL",
                finding_type=tf.finding_type,
                severity=sev,
                confidence=None,
                evidence_quality=eq,
                observation=tf.title,
                explanation=tf.explanation,
                supporting_references={
                    "original_finding_id": tf.finding_id,
                    "project_ids": tf.project_ids,
                    "methodology": tf.methodology,
                },
                source_timestamp=terra.evaluated_at,
                data_completeness={
                    "has_coordinates": terra.location_consistency.has_coordinates,
                    "terrain_status": terra.terrain_analysis.terrain_data_status,
                    "boundary_status": terra.location_consistency.boundary_verification_status,
                },
                is_verified=False,
                requires_human_review=sev in ("MEDIUM", "HIGH", "CRITICAL"),
            )
        )

    # Deduplicate overlapping observations derived from identical underlying project fields
    deduped_signals, excluded_duplicates = _deduplicate_overlapping_signals(signals)

    # Detect genuine cross-engine correlations (distinguishing correlation from causation)
    correlations = _detect_cross_engine_correlations(deduped_signals)

    # Deduplicate missing_info preserving order
    unique_missing = list(dict.fromkeys(missing_info))

    return {
        "signals": deduped_signals,
        "excluded_duplicates": excluded_duplicates,
        "correlations": correlations,
        "missing_information": unique_missing,
        "engine_availability": engine_availability,
        "evidence_verification_pct": evidence_verification_pct,
        "vision_summary": vis_summary,
        "pulse": pulse,
        "fair_cost": fair_cost,
        "geo": geo,
        "net": net,
        "terra": terra,
        "evaluated_at": now,
    }


def _deduplicate_overlapping_signals(
    signals: List[NormalizedRiskSignal],
) -> Tuple[List[NormalizedRiskSignal], List[DuplicateSignalRecord]]:
    """Prevent double-counting identical underlying observations reported by two engines."""
    excluded: List[DuplicateSignalRecord] = []

    # Rule 1: ProjectPulse PROGRESS_SPEND_DIVERGENCE vs FairCost HIGH_UTILIZATION_LOW_PROGRESS
    fc_high_util = next(
        (s for s in signals if s.source_engine == "FAIR_COST" and s.finding_type == "HIGH_UTILIZATION_LOW_PROGRESS"),
        None,
    )
    if fc_high_util is not None:
        for s in signals:
            if s.source_engine == "PROJECT_PULSE" and s.finding_type == "PROGRESS_SPEND_DIVERGENCE":
                reason = (
                    "Overlaps with FairCost HIGH_UTILIZATION_LOW_PROGRESS derived from the same "
                    "sanctioned/expenditure vs reported_progress fields; retained once under FINANCIAL."
                )
                s.is_duplicate_excluded = True
                s.duplicate_reason = reason
                excluded.append(
                    DuplicateSignalRecord(
                        excluded_signal_id=s.signal_id,
                        retained_signal_id=fc_high_util.signal_id,
                        source_engine=s.source_engine,
                        finding_type=s.finding_type,
                        reason=reason,
                    )
                )

    # Rule 2: TerraVerify DUPLICATE_OR_NEAR_DUPLICATE_PROJECT_LOCATION vs GeoTemporal proximity finding
    tv_dup = next(
        (
            s
            for s in signals
            if s.source_engine == "TERRA_VERIFY"
            and s.finding_type == "DUPLICATE_OR_NEAR_DUPLICATE_PROJECT_LOCATION"
        ),
        None,
    )
    if tv_dup is not None:
        for s in signals:
            if s.source_engine == "GEO_TEMPORAL" and "PROXIMITY" in s.finding_type.upper():
                reason = (
                    "Overlaps with TerraVerify DUPLICATE_OR_NEAR_DUPLICATE_PROJECT_LOCATION computed "
                    "on identical PostGIS WGS84 project coordinates; excluded from duplicate scoring."
                )
                s.is_duplicate_excluded = True
                s.duplicate_reason = reason
                excluded.append(
                    DuplicateSignalRecord(
                        excluded_signal_id=s.signal_id,
                        retained_signal_id=tv_dup.signal_id,
                        source_engine=s.source_engine,
                        finding_type=s.finding_type,
                        reason=reason,
                    )
                )

    # Rule 3: Missing coordinates reported by both GeoTemporal and TerraVerify
    geo_no_coord = next(
        (
            s
            for s in signals
            if s.source_engine == "GEO_TEMPORAL"
            and s.severity == "INSUFFICIENT_DATA"
            and not s.data_completeness.get("has_coordinates", True)
        ),
        None,
    )
    if geo_no_coord is not None:
        for s in signals:
            if (
                s.source_engine == "TERRA_VERIFY"
                and s.finding_type == "INSUFFICIENT_GEOGRAPHICAL_DATA"
                and not s.data_completeness.get("has_coordinates", True)
            ):
                reason = (
                    "Missing WGS84 coordinates already captured by GeoTemporal; deduplicated under DATA_RELIABILITY."
                )
                s.is_duplicate_excluded = True
                s.duplicate_reason = reason
                excluded.append(
                    DuplicateSignalRecord(
                        excluded_signal_id=s.signal_id,
                        retained_signal_id=geo_no_coord.signal_id,
                        source_engine=s.source_engine,
                        finding_type=s.finding_type,
                        reason=reason,
                    )
                )

    return signals, excluded


def _detect_cross_engine_correlations(
    signals: List[NormalizedRiskSignal],
) -> List[CorrelatedFindingGroup]:
    """Identify meaningful cross-engine patterns while distinguishing correlation from causation."""
    active_risk = [
        s
        for s in signals
        if s.severity in ("MEDIUM", "HIGH", "CRITICAL") and not s.is_duplicate_excluded
    ]
    by_engine: Dict[str, List[NormalizedRiskSignal]] = {}
    for s in active_risk:
        by_engine.setdefault(s.source_engine, []).append(s)

    correlations: List[CorrelatedFindingGroup] = []

    # 1. Financial + Progress Correlation (FairCost + ProjectPulse)
    if "FAIR_COST" in by_engine and "PROJECT_PULSE" in by_engine:
        fc_sigs = by_engine["FAIR_COST"]
        pp_sigs = by_engine["PROJECT_PULSE"]
        correlations.append(
            CorrelatedFindingGroup(
                correlation_code="FINANCIAL_PROGRESS_CORRELATION",
                title="Financial Expenditure & Schedule Progress Divergence",
                severity="HIGH"
                if any(s.severity in ("HIGH", "CRITICAL") for s in fc_sigs + pp_sigs)
                else "MEDIUM",
                source_engines=["FAIR_COST", "PROJECT_PULSE"],
                signal_ids=[s.signal_id for s in fc_sigs[:2] + pp_sigs[:2]],
                rationale="FairCost flagged expenditure/budget variance while ProjectPulse flagged schedule lag or deadline overrun.",
                interpretation=(
                    "Financial utilization appears elevated relative to reported schedule execution. "
                    "This correlation warrants bill-of-quantities and milestone verification and does not prove misconduct."
                ),
            )
        )

    # 2. Evidence + Progress Correlation (ProjectPulse + VisionVerify)
    if "PROJECT_PULSE" in by_engine and "VISION_VERIFY" in by_engine:
        pp_sigs = by_engine["PROJECT_PULSE"]
        vv_sigs = by_engine["VISION_VERIFY"]
        correlations.append(
            CorrelatedFindingGroup(
                correlation_code="EVIDENCE_PROGRESS_CORRELATION",
                title="Reported Progress & Visual Evidence Gap",
                severity="HIGH"
                if any(s.severity in ("HIGH", "CRITICAL") for s in vv_sigs)
                else "MEDIUM",
                source_engines=["PROJECT_PULSE", "VISION_VERIFY"],
                signal_ids=[s.signal_id for s in pp_sigs[:2] + vv_sigs[:2]],
                rationale="ProjectPulse reported timeline risk alongside VisionVerify evidence inconsistency or absence.",
                interpretation=(
                    "Reported progress lacks corroborated verified visual evidence; field site inspection "
                    "and georeferenced photography review are recommended."
                ),
            )
        )

    # 3. Network + Financial Correlation (NetworkGuard + FairCost)
    if "NETWORK_GUARD" in by_engine and "FAIR_COST" in by_engine:
        ng_sigs = by_engine["NETWORK_GUARD"]
        fc_sigs = by_engine["FAIR_COST"]
        correlations.append(
            CorrelatedFindingGroup(
                correlation_code="NETWORK_FINANCIAL_CORRELATION",
                title="Entity Concentration & Financial Variance Alignment",
                severity="HIGH",
                source_engines=["NETWORK_GUARD", "FAIR_COST"],
                signal_ids=[s.signal_id for s in ng_sigs[:2] + fc_sigs[:2]],
                rationale="NetworkGuard detected contractor/authority concentration or repeated patterns on a project with FairCost anomalies.",
                interpretation=(
                    "The related contractor-authority portfolio warrants procurement and expenditure review; "
                    "correlation does not establish collusion or wrongdoing."
                ),
            )
        )

    # 4. Geographical + Network Correlation (TerraVerify/GeoTemporal + NetworkGuard)
    geo_sigs = by_engine.get("TERRA_VERIFY", []) + by_engine.get("GEO_TEMPORAL", [])
    if "NETWORK_GUARD" in by_engine and geo_sigs:
        ng_sigs = by_engine["NETWORK_GUARD"]
        engines_used: List[SourceEngine] = ["NETWORK_GUARD"]
        if "TERRA_VERIFY" in by_engine:
            engines_used.append("TERRA_VERIFY")
        if "GEO_TEMPORAL" in by_engine:
            engines_used.append("GEO_TEMPORAL")
        correlations.append(
            CorrelatedFindingGroup(
                correlation_code="GEOGRAPHICAL_NETWORK_CORRELATION",
                title="Spatial Proximity/Location Pattern & Shared Entity Network",
                severity="MEDIUM",
                source_engines=engines_used,
                signal_ids=[s.signal_id for s in ng_sigs[:2] + geo_sigs[:2]],
                rationale="Geographical proximity or location concentration coincides with shared contractor/authority links.",
                interpretation=(
                    "Co-located projects involving linked entities require physical scope boundary review "
                    "to verify non-overlapping deliverables."
                ),
            )
        )

    return correlations
