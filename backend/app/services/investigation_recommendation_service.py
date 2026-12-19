"""Deterministic investigation recommendation generator tied directly to actual findings."""

import hashlib
from typing import List

from app.schemas.explain_audit import InvestigationRecommendation
from app.schemas.risk_fusion import RiskAssessmentResponse


def _rec_id(project_id: int, category: str, seed: str) -> str:
    h = hashlib.sha256(f"{project_id}|{category}|{seed}".encode("utf-8")).hexdigest()[:8].upper()
    return f"REC-{h}"


def generate_recommendations(
    assessment: RiskAssessmentResponse,
) -> List[InvestigationRecommendation]:
    """Generate prioritized, finding-linked recommendations without generic allegations."""
    recs: List[InvestigationRecommendation] = []
    active_signals = [s for s in assessment.signals if not s.is_duplicate_excluded]

    # 1. Financial signals (FairCost)
    fin_sigs = [
        s
        for s in active_signals
        if s.source_engine == "FAIR_COST" and s.severity in ("MEDIUM", "HIGH", "CRITICAL")
    ]
    if fin_sigs:
        recs.append(
            InvestigationRecommendation(
                recommendation_id=_rec_id(assessment.project_id, "FINANCIAL", fin_sigs[0].signal_id),
                priority="HIGH" if any(s.severity in ("HIGH", "CRITICAL") for s in fin_sigs) else "MEDIUM",
                category="Financial & Expenditure Review",
                action="Review project expenditure vouchers, bills of quantities, and approved cost revisions against reported physical progress.",
                rationale="; ".join(s.observation for s in fin_sigs[:2]),
                source_engines=["FAIR_COST"],
                linked_signal_ids=[s.signal_id for s in fin_sigs],
            )
        )

    # 2. Execution / Schedule signals (ProjectPulse)
    exec_sigs = [
        s
        for s in active_signals
        if s.source_engine == "PROJECT_PULSE" and s.severity in ("MEDIUM", "HIGH", "CRITICAL")
    ]
    if exec_sigs:
        recs.append(
            InvestigationRecommendation(
                recommendation_id=_rec_id(assessment.project_id, "EXECUTION", exec_sigs[0].signal_id),
                priority="HIGH" if any(s.severity in ("HIGH", "CRITICAL") for s in exec_sigs) else "MEDIUM",
                category="Schedule & Milestone Verification",
                action="Examine milestone measurement books, site diaries, and formal extension-of-time approvals for schedule delays.",
                rationale="; ".join(s.observation for s in exec_sigs[:2]),
                source_engines=["PROJECT_PULSE"],
                linked_signal_ids=[s.signal_id for s in exec_sigs],
            )
        )

    # 3. Evidence signals (VisionVerify)
    ev_sigs = [
        s
        for s in active_signals
        if s.source_engine == "VISION_VERIFY" and (s.severity in ("MEDIUM", "HIGH", "CRITICAL") or not s.is_verified)
    ]
    if ev_sigs:
        recs.append(
            InvestigationRecommendation(
                recommendation_id=_rec_id(assessment.project_id, "EVIDENCE", ev_sigs[0].signal_id),
                priority="HIGH" if any(s.severity in ("HIGH", "CRITICAL") for s in ev_sigs) else "MEDIUM",
                category="Visual Evidence & Human Review",
                action="Request clear, stage-wise site progress photographs and complete authorized human verification review.",
                rationale="; ".join(s.explanation for s in ev_sigs[:2]),
                source_engines=["VISION_VERIFY"],
                linked_signal_ids=[s.signal_id for s in ev_sigs],
            )
        )

    # 4. Geographical & Terrain signals (GeoTemporal + TerraVerify)
    geo_sigs = [
        s
        for s in active_signals
        if s.source_engine in ("GEO_TEMPORAL", "TERRA_VERIFY") and s.severity in ("MEDIUM", "HIGH", "CRITICAL")
    ]
    if geo_sigs:
        engines = sorted({s.source_engine for s in geo_sigs})
        recs.append(
            InvestigationRecommendation(
                recommendation_id=_rec_id(assessment.project_id, "GEOGRAPHICAL", geo_sigs[0].signal_id),
                priority="HIGH" if any(s.severity in ("HIGH", "CRITICAL") for s in geo_sigs) else "MEDIUM",
                category="Geographical & Site Boundary Verification",
                action="Verify project GPS coordinates, site boundaries, and non-overlapping physical scopes against authoritative maps.",
                rationale="; ".join(s.observation for s in geo_sigs[:2]),
                source_engines=engines,
                linked_signal_ids=[s.signal_id for s in geo_sigs],
            )
        )

    # 5. Network signals (NetworkGuard)
    net_sigs = [
        s
        for s in active_signals
        if s.source_engine == "NETWORK_GUARD" and s.severity in ("MEDIUM", "HIGH", "CRITICAL")
    ]
    if net_sigs:
        recs.append(
            InvestigationRecommendation(
                recommendation_id=_rec_id(assessment.project_id, "NETWORK", net_sigs[0].signal_id),
                priority="HIGH" if any(s.severity in ("HIGH", "CRITICAL") for s in net_sigs) else "MEDIUM",
                category="Procurement & Entity Relationship Review",
                action="Review competitive bidding logs, contractor mobilization capacity, and concurrent awards across linked projects.",
                rationale="; ".join(s.observation for s in net_sigs[:2]),
                source_engines=["NETWORK_GUARD"],
                linked_signal_ids=[s.signal_id for s in net_sigs],
            )
        )

    # 6. Data Completeness gaps
    if assessment.missing_information:
        missing_sigs = [s for s in active_signals if s.dimension == "DATA_RELIABILITY"]
        recs.append(
            InvestigationRecommendation(
                recommendation_id=_rec_id(assessment.project_id, "DATA_COMPLETENESS", str(len(assessment.missing_information))),
                priority="HIGH" if assessment.risk_classification == "INSUFFICIENT_DATA" else "LOW",
                category="Data Completeness & Documentation",
                action="Obtain missing baseline project records (timeline dates, verified WGS84 coordinates, contractor/authority metadata, or site photographs).",
                rationale=f"{len(assessment.missing_information)} missing data item(s) currently reduce assessment coverage ({assessment.data_coverage_pct}%) and confidence ({assessment.confidence_score}%).",
                source_engines=sorted({s.source_engine for s in missing_sigs}) or ["PROJECT_PULSE"],
                linked_signal_ids=[s.signal_id for s in missing_sigs[:5]],
            )
        )

    if not recs:
        recs.append(
            InvestigationRecommendation(
                recommendation_id=_rec_id(assessment.project_id, "ROUTINE", assessment.assessment_uid),
                priority="LOW",
                category="Routine Oversight",
                action="Maintain standard periodic progress tracking and milestone documentation.",
                rationale="All available analytical dimensions currently sit within baseline screening tolerances.",
                source_engines=list(assessment.contributing_engines),
                linked_signal_ids=[],
            )
        )

    priority_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    recs.sort(key=lambda r: (priority_order.get(r.priority, 9), r.category))
    return recs
