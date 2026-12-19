"""Deterministic NetworkGuard AI entity relationship & anomaly analysis engine."""

from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import math
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.user import User
from app.repositories import network_guard_repository
from app.schemas.network_guard import (
    AuthorityListResponse,
    AuthoritySummaryItem,
    ContractorDetailResponse,
    ContractorListResponse,
    ContractorProjectRef,
    ContractorSummaryItem,
    NETWORK_GUARD_DISCLAIMER,
    NetworkAnalysisStatus,
    NetworkDataCompleteness,
    NetworkEntityRef,
    NetworkFindingsResponse,
    NetworkGraphResponse,
    NetworkGuardFinding,
    NetworkGuardSummaryResponse,
    NetworkNode,
    NetworkRelationship,
    ProjectNetworkResponse,
    RelationshipListResponse,
)
from app.services import evidence_service, fair_cost_service, project_pulse_service

# Documented deterministic thresholds (returned alongside findings for transparency)
MIN_PROJECTS_FOR_CONCENTRATION = 3
HIGH_CONCENTRATION_SHARE_PCT = 40.0
CONCENTRATION_ZSCORE_THRESHOLD = 1.5
REPEATED_PAIR_MIN_PROJECTS = 3
REPEATED_PAIR_SHARE_THRESHOLD_PCT = 50.0
MULTI_DISTRICT_MIN_DISTRICTS = 3
FINANCIAL_ANOMALY_CLUSTER_MIN = 2
DELAYED_NETWORK_MIN = 2
DEFAULT_NEAR_RADIUS_METERS = 1000.0

DELAYED_PULSE_CONDITIONS = {"DELAYED", "SIGNIFICANTLY_DELAYED", "OVERDUE", "STALLED"}
ELEVATED_COST_CLASSES = {"ELEVATED_RISK", "HIGH_COST_ANOMALY"}


def _thresholds_dict(near_radius_meters: float = DEFAULT_NEAR_RADIUS_METERS) -> Dict[str, Any]:
    return {
        "min_projects_for_concentration": MIN_PROJECTS_FOR_CONCENTRATION,
        "high_concentration_share_pct": HIGH_CONCENTRATION_SHARE_PCT,
        "concentration_zscore_threshold": CONCENTRATION_ZSCORE_THRESHOLD,
        "repeated_contractor_authority_min_projects": REPEATED_PAIR_MIN_PROJECTS,
        "repeated_contractor_authority_min_share_pct": REPEATED_PAIR_SHARE_THRESHOLD_PCT,
        "multi_district_min_districts": MULTI_DISTRICT_MIN_DISTRICTS,
        "financial_anomaly_cluster_min_projects": FINANCIAL_ANOMALY_CLUSTER_MIN,
        "delayed_project_network_min_projects": DELAYED_NETWORK_MIN,
        "geographically_near_radius_meters": near_radius_meters,
    }


def _slug_id(prefix: str, value: str) -> str:
    digest = hashlib.sha256(value.strip().lower().encode("utf-8")).hexdigest()[:10].upper()
    return f"{prefix}-{digest}"


def _clean_entity(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    cleaned = " ".join(value.strip().split())
    return cleaned if cleaned else None


def _compute_completeness(projects: List[Project]) -> NetworkDataCompleteness:
    total = len(projects)
    with_ctr = sum(1 for p in projects if _clean_entity(p.contractor_name) is not None)
    with_auth = sum(1 for p in projects if _clean_entity(p.implementing_authority) is not None)
    ctr_pct = round((with_ctr / total) * 100.0, 2) if total > 0 else None
    auth_pct = round((with_auth / total) * 100.0, 2) if total > 0 else None
    return NetworkDataCompleteness(
        total_projects=total,
        projects_with_contractor=with_ctr,
        projects_missing_contractor=total - with_ctr,
        projects_with_authority=with_auth,
        projects_missing_authority=total - with_auth,
        contractor_completeness_pct=ctr_pct,
        authority_completeness_pct=auth_pct,
    )


def _derive_analysis_status(completeness: NetworkDataCompleteness) -> NetworkAnalysisStatus:
    if completeness.total_projects == 0:
        return "INSUFFICIENT_DATA"
    if completeness.projects_with_contractor == 0 and completeness.projects_with_authority == 0:
        return "INSUFFICIENT_DATA"
    if (
        completeness.projects_missing_contractor > 0
        or completeness.projects_missing_authority > 0
    ):
        return "PARTIAL_DATA"
    return "AVAILABLE"


def _evaluate_project_signals(
    db: Session, projects: List[Project]
) -> Tuple[Dict[int, str], Dict[int, str]]:
    """Consume existing ProjectPulse and FairCost deterministic outputs without fusing scores."""
    peers_map = network_guard_repository.fetch_category_peers_map(db, projects)
    pulse_conditions: Dict[int, str] = {}
    cost_classes: Dict[int, str] = {}
    for p in projects:
        pulse = project_pulse_service.analyze_project(p)
        pulse_conditions[p.id] = pulse.timeline_condition
        peers = peers_map.get(p.project_category.strip().lower(), [])
        cost = fair_cost_service.analyze_project(p, category_peers=peers)
        cost_classes[p.id] = cost.risk_classification
    return pulse_conditions, cost_classes


def _build_network_model(
    db: Session,
    projects: List[Project],
    near_radius_meters: float = DEFAULT_NEAR_RADIUS_METERS,
) -> Dict[str, Any]:
    """Derive entities, graph nodes/relationships, summaries, and deterministic findings."""
    completeness = _compute_completeness(projects)
    analysis_status = _derive_analysis_status(completeness)
    pulse_conditions, cost_classes = _evaluate_project_signals(db, projects)

    project_by_id = {p.id: p for p in projects}
    near_adj = network_guard_repository.fetch_geographically_near_pairs(
        db,
        project_ids=[p.id for p in projects],
        radius_meters=near_radius_meters,
    )

    # Group projects by normalized contractor, authority, and district
    ctr_groups: Dict[str, Tuple[str, List[Project]]] = {}
    auth_groups: Dict[str, Tuple[str, List[Project]]] = {}
    dist_groups: Dict[str, Tuple[str, List[Project]]] = {}
    pair_groups: Dict[Tuple[str, str], List[Project]] = defaultdict(list)

    for p in projects:
        ctr_name = _clean_entity(p.contractor_name)
        auth_name = _clean_entity(p.implementing_authority)
        dist_label = f"{p.district.strip()}, {p.state.strip()}"
        dist_id = _slug_id("DIST", f"{p.state}|{p.district}")

        if dist_id not in dist_groups:
            dist_groups[dist_id] = (dist_label, [])
        dist_groups[dist_id][1].append(p)

        ctr_id: Optional[str] = None
        if ctr_name:
            ctr_id = _slug_id("CTR", ctr_name)
            if ctr_id not in ctr_groups:
                ctr_groups[ctr_id] = (ctr_name, [])
            ctr_groups[ctr_id][1].append(p)

        auth_id: Optional[str] = None
        if auth_name:
            auth_id = _slug_id("AUTH", auth_name)
            if auth_id not in auth_groups:
                auth_groups[auth_id] = (auth_name, [])
            auth_groups[auth_id][1].append(p)

        if ctr_id and auth_id:
            pair_groups[(ctr_id, auth_id)].append(p)

    # Build Contractor Summaries
    total_with_ctr = completeness.projects_with_contractor
    contractors: List[ContractorSummaryItem] = []
    contractor_map: Dict[str, ContractorSummaryItem] = {}

    for ctr_id, (ctr_name, grp) in ctr_groups.items():
        count = len(grp)
        share = round((count / total_with_ctr) * 100.0, 2) if total_with_ctr > 0 else 0.0
        total_sanctioned = float(sum((Decimal(p.sanctioned_amount or 0) for p in grp), Decimal("0.00")))
        total_exp = float(sum((Decimal(p.expenditure_amount or 0) for p in grp), Decimal("0.00")))
        avg_prog = round(sum(float(p.reported_progress or 0) for p in grp) / count, 2) if count else None
        districts = sorted({f"{p.district.strip()}, {p.state.strip()}" for p in grp})
        authorities = sorted({_clean_entity(p.implementing_authority) for p in grp if _clean_entity(p.implementing_authority)})
        delayed_cnt = sum(1 for p in grp if pulse_conditions.get(p.id) in DELAYED_PULSE_CONDITIONS)
        fin_anom_cnt = sum(1 for p in grp if cost_classes.get(p.id) in ELEVATED_COST_CLASSES)

        item = ContractorSummaryItem(
            contractor_id=ctr_id,
            contractor_name=ctr_name,
            project_count=count,
            portfolio_share_pct=share,
            total_sanctioned=round(total_sanctioned, 2),
            total_expenditure=round(total_exp, 2),
            avg_reported_progress=avg_prog,
            district_count=len(districts),
            districts=districts,
            authority_count=len(authorities),
            authorities=authorities,
            delayed_project_count=delayed_cnt,
            financial_anomaly_count=fin_anom_cnt,
            project_ids=[p.id for p in grp],
            project_codes=[p.project_code for p in grp],
        )
        contractors.append(item)
        contractor_map[ctr_id] = item

    contractors.sort(key=lambda c: (-c.project_count, -c.total_sanctioned, c.contractor_name))

    # Build Authority Summaries
    total_with_auth = completeness.projects_with_authority
    authorities_list: List[AuthoritySummaryItem] = []
    authority_map: Dict[str, AuthoritySummaryItem] = {}

    for auth_id, (auth_name, grp) in auth_groups.items():
        count = len(grp)
        share = round((count / total_with_auth) * 100.0, 2) if total_with_auth > 0 else 0.0
        total_sanctioned = float(sum((Decimal(p.sanctioned_amount or 0) for p in grp), Decimal("0.00")))
        total_exp = float(sum((Decimal(p.expenditure_amount or 0) for p in grp), Decimal("0.00")))
        avg_prog = round(sum(float(p.reported_progress or 0) for p in grp) / count, 2) if count else None
        completed_cnt = sum(
            1
            for p in grp
            if (p.project_status or "").strip().lower() == "completed" or float(p.reported_progress or 0) >= 100.0
        )
        delayed_cnt = sum(1 for p in grp if pulse_conditions.get(p.id) in DELAYED_PULSE_CONDITIONS)
        fin_anom_cnt = sum(1 for p in grp if cost_classes.get(p.id) in ELEVATED_COST_CLASSES)
        districts = sorted({f"{p.district.strip()}, {p.state.strip()}" for p in grp})

        ctr_counts: Dict[str, Tuple[str, int]] = {}
        for p in grp:
            cn = _clean_entity(p.contractor_name)
            if cn:
                cid = _slug_id("CTR", cn)
                prev_name, prev_cnt = ctr_counts.get(cid, (cn, 0))
                ctr_counts[cid] = (prev_name, prev_cnt + 1)

        top_ctrs = [
            {
                "contractor_id": cid,
                "contractor_name": cname,
                "shared_projects": ccnt,
                "share_of_authority_projects_pct": round((ccnt / count) * 100.0, 2),
            }
            for cid, (cname, ccnt) in sorted(ctr_counts.items(), key=lambda kv: (-kv[1][1], kv[1][0]))[:5]
        ]

        item = AuthoritySummaryItem(
            authority_id=auth_id,
            authority_name=auth_name,
            project_count=count,
            portfolio_share_pct=share,
            total_sanctioned=round(total_sanctioned, 2),
            total_expenditure=round(total_exp, 2),
            avg_reported_progress=avg_prog,
            completed_project_count=completed_cnt,
            delayed_project_count=delayed_cnt,
            financial_anomaly_count=fin_anom_cnt,
            contractor_count=len(ctr_counts),
            top_contractors=top_ctrs,
            districts=districts,
            project_ids=[p.id for p in grp],
        )
        authorities_list.append(item)
        authority_map[auth_id] = item

    authorities_list.sort(key=lambda a: (-a.project_count, -a.total_sanctioned, a.authority_name))

    # Build Relationship Graph Nodes & Edges
    relationships: List[NetworkRelationship] = []
    node_degree: Dict[str, int] = defaultdict(int)
    node_projects: Dict[str, set[int]] = defaultdict(set)

    def add_rel(
        rel_type: str,
        src_id: str,
        tgt_id: str,
        src_label: str,
        tgt_label: str,
        project_ids: List[int],
        metadata: Optional[Dict[str, Any]] = None,
        weight: int = 1,
    ) -> None:
        rel_id = _slug_id("REL", f"{rel_type}|{src_id}|{tgt_id}")
        relationships.append(
            NetworkRelationship(
                relationship_id=rel_id,
                relationship_type=rel_type,  # type: ignore[arg-type]
                source_node_id=src_id,
                target_node_id=tgt_id,
                source_label=src_label,
                target_label=tgt_label,
                weight=weight,
                supporting_project_ids=sorted(set(project_ids)),
                metadata=metadata or {},
            )
        )
        node_degree[src_id] += 1
        node_degree[tgt_id] += 1
        for pid in project_ids:
            node_projects[src_id].add(pid)
            node_projects[tgt_id].add(pid)

    # Direct project-to-entity edges: EXECUTES, IMPLEMENTS, LOCATED_IN
    for p in projects:
        p_node = f"PROJ-{p.id}"
        p_label = f"{p.project_code}: {p.project_name}"
        node_projects[p_node].add(p.id)

        dist_id = _slug_id("DIST", f"{p.state}|{p.district}")
        dist_label = f"{p.district.strip()}, {p.state.strip()}"
        add_rel("LOCATED_IN", p_node, dist_id, p_label, dist_label, [p.id])

        ctr_name = _clean_entity(p.contractor_name)
        if ctr_name:
            ctr_id = _slug_id("CTR", ctr_name)
            add_rel("EXECUTES", ctr_id, p_node, ctr_name, p_label, [p.id])

        auth_name = _clean_entity(p.implementing_authority)
        if auth_name:
            auth_id = _slug_id("AUTH", auth_name)
            add_rel("IMPLEMENTS", auth_id, p_node, auth_name, p_label, [p.id])

    # Project-to-project edges: SHARES_CONTRACTOR
    for ctr_id, (ctr_name, grp) in ctr_groups.items():
        sorted_grp = sorted(grp, key=lambda x: x.id)
        for i in range(len(sorted_grp)):
            for j in range(i + 1, len(sorted_grp)):
                pa, pb = sorted_grp[i], sorted_grp[j]
                add_rel(
                    "SHARES_CONTRACTOR",
                    f"PROJ-{pa.id}",
                    f"PROJ-{pb.id}",
                    pa.project_code,
                    pb.project_code,
                    [pa.id, pb.id],
                    metadata={"contractor_id": ctr_id, "contractor_name": ctr_name},
                )

    # Project-to-project edges: SHARES_AUTHORITY
    for auth_id, (auth_name, grp) in auth_groups.items():
        sorted_grp = sorted(grp, key=lambda x: x.id)
        for i in range(len(sorted_grp)):
            for j in range(i + 1, len(sorted_grp)):
                pa, pb = sorted_grp[i], sorted_grp[j]
                add_rel(
                    "SHARES_AUTHORITY",
                    f"PROJ-{pa.id}",
                    f"PROJ-{pb.id}",
                    pa.project_code,
                    pb.project_code,
                    [pa.id, pb.id],
                    metadata={"authority_id": auth_id, "authority_name": auth_name},
                )

    # Project-to-project PostGIS edges: GEOGRAPHICALLY_NEAR
    seen_near_pairs: set[Tuple[int, int]] = set()
    for pid, neighbors in near_adj.items():
        for nid, dist_m in neighbors:
            pair = (min(pid, nid), max(pid, nid))
            if pair in seen_near_pairs:
                continue
            seen_near_pairs.add(pair)
            pa, pb = project_by_id[pair[0]], project_by_id[pair[1]]
            add_rel(
                "GEOGRAPHICALLY_NEAR",
                f"PROJ-{pa.id}",
                f"PROJ-{pb.id}",
                pa.project_code,
                pb.project_code,
                [pa.id, pb.id],
                metadata={"distance_meters": round(dist_m, 2), "radius_meters": near_radius_meters},
            )

    # Construct Nodes list
    nodes: List[NetworkNode] = []
    for p in projects:
        pid_node = f"PROJ-{p.id}"
        nodes.append(
            NetworkNode(
                node_id=pid_node,
                node_type="PROJECT",
                label=f"{p.project_code} — {p.project_name}",
                degree=node_degree[pid_node],
                connected_project_ids=[p.id],
                metrics={
                    "project_id": p.id,
                    "project_code": p.project_code,
                    "category": p.project_category,
                    "sanctioned_amount": float(p.sanctioned_amount or 0),
                    "reported_progress": float(p.reported_progress or 0),
                    "pulse_condition": pulse_conditions.get(p.id, "UNKNOWN"),
                    "fair_cost_classification": cost_classes.get(p.id, "UNKNOWN"),
                },
            )
        )
    for c in contractors:
        nodes.append(
            NetworkNode(
                node_id=c.contractor_id,
                node_type="CONTRACTOR",
                label=c.contractor_name,
                degree=node_degree[c.contractor_id],
                connected_project_ids=c.project_ids,
                metrics={
                    "project_count": c.project_count,
                    "portfolio_share_pct": c.portfolio_share_pct,
                    "district_count": c.district_count,
                    "total_sanctioned": c.total_sanctioned,
                },
            )
        )
    for a in authorities_list:
        nodes.append(
            NetworkNode(
                node_id=a.authority_id,
                node_type="IMPLEMENTING_AUTHORITY",
                label=a.authority_name,
                degree=node_degree[a.authority_id],
                connected_project_ids=a.project_ids,
                metrics={
                    "project_count": a.project_count,
                    "portfolio_share_pct": a.portfolio_share_pct,
                    "contractor_count": a.contractor_count,
                    "total_sanctioned": a.total_sanctioned,
                },
            )
        )
    for dist_id, (dist_label, grp) in dist_groups.items():
        nodes.append(
            NetworkNode(
                node_id=dist_id,
                node_type="DISTRICT",
                label=dist_label,
                degree=node_degree[dist_id],
                connected_project_ids=[p.id for p in grp],
                metrics={"project_count": len(grp)},
            )
        )

    # Deterministic Anomaly Detection
    findings: List[NetworkGuardFinding] = []
    completeness_dict = completeness.model_dump()

    if analysis_status == "INSUFFICIENT_DATA":
        findings.append(
            NetworkGuardFinding(
                finding_id=_slug_id("NGF", "INSUFFICIENT_NETWORK_DATA"),
                finding_type="INSUFFICIENT_NETWORK_DATA",
                severity="INFO",
                title="Insufficient Contractor & Authority Data for Network Analysis",
                related_entities=[],
                related_project_ids=[p.id for p in projects],
                supporting_observations={
                    "total_projects": completeness.total_projects,
                    "projects_with_contractor": completeness.projects_with_contractor,
                    "projects_with_authority": completeness.projects_with_authority,
                },
                calculation_methodology=(
                    "Checks whether active projects contain non-empty contractor_name or "
                    "implementing_authority metadata before computing relationship concentrations."
                ),
                explanation=(
                    "Active projects currently lack contractor and implementing authority assignments. "
                    "NetworkGuard does not invent missing entity links."
                ),
                data_completeness=completeness_dict,
                recommended_actions=[
                    "Populate contractor_name and implementing_authority fields on active projects before reviewing relationship patterns."
                ],
            )
        )
    else:
        if completeness.projects_missing_contractor > 0 or completeness.projects_missing_authority > 0:
            missing_ids = [
                p.id
                for p in projects
                if _clean_entity(p.contractor_name) is None
                or _clean_entity(p.implementing_authority) is None
            ]
            findings.append(
                NetworkGuardFinding(
                    finding_id=_slug_id("NGF", f"PARTIAL_ENTITY_COMPLETENESS|{len(missing_ids)}"),
                    finding_type="INSUFFICIENT_NETWORK_DATA",
                    severity="INFO",
                    title="Partial Entity Metadata Completeness",
                    related_entities=[],
                    related_project_ids=missing_ids,
                    supporting_observations={
                        "projects_missing_contractor": completeness.projects_missing_contractor,
                        "projects_missing_authority": completeness.projects_missing_authority,
                    },
                    calculation_methodology="Counts active projects missing contractor_name or implementing_authority.",
                    explanation=(
                        f"{completeness.projects_missing_contractor} project(s) lack contractor metadata and "
                        f"{completeness.projects_missing_authority} project(s) lack implementing authority metadata. "
                        "Derived network metrics exclude missing entries rather than inferring them."
                    ),
                    data_completeness=completeness_dict,
                    recommended_actions=[
                        "Update incomplete project records with verified tender award and implementing agency names."
                    ],
                )
            )

        # 1. Statistical Contractor Concentration (share + optional z-score when >= 3 distinct contractors)
        counts = [c.project_count for c in contractors]
        mean_cnt = sum(counts) / len(counts) if counts else 0.0
        std_cnt = (
            math.sqrt(sum((x - mean_cnt) ** 2 for x in counts) / len(counts))
            if len(counts) >= 3
            else 0.0
        )

        for c in contractors:
            z_score = round((c.project_count - mean_cnt) / std_cnt, 2) if std_cnt > 0 else None
            exceeds_share = (
                c.project_count >= MIN_PROJECTS_FOR_CONCENTRATION
                and c.portfolio_share_pct >= HIGH_CONCENTRATION_SHARE_PCT
                and len(contractors) >= 2
            )
            exceeds_z = (
                c.project_count >= MIN_PROJECTS_FOR_CONCENTRATION
                and z_score is not None
                and z_score >= CONCENTRATION_ZSCORE_THRESHOLD
            )
            if exceeds_share or exceeds_z:
                findings.append(
                    NetworkGuardFinding(
                        finding_id=_slug_id("NGF", f"HIGH_CONCENTRATION|{c.contractor_id}"),
                        finding_type="HIGH_CONTRACTOR_PROJECT_CONCENTRATION",
                        severity="HIGH" if c.portfolio_share_pct >= 60.0 else "MEDIUM",
                        title=f"High Project Concentration for Contractor: {c.contractor_name}",
                        related_entities=[
                            NetworkEntityRef(
                                entity_id=c.contractor_id,
                                entity_type="CONTRACTOR",
                                name=c.contractor_name,
                            )
                        ],
                        related_project_ids=c.project_ids,
                        supporting_observations={
                            "project_count": c.project_count,
                            "portfolio_share_pct": c.portfolio_share_pct,
                            "distinct_contractors": len(contractors),
                            "mean_projects_per_contractor": round(mean_cnt, 2),
                            "z_score": z_score,
                            "total_sanctioned": c.total_sanctioned,
                        },
                        calculation_methodology=(
                            f"Triggered when contractor project_count >= {MIN_PROJECTS_FOR_CONCENTRATION} and "
                            f"(portfolio_share_pct >= {HIGH_CONCENTRATION_SHARE_PCT}% with >= 2 contractors, "
                            f"or statistical z-score >= {CONCENTRATION_ZSCORE_THRESHOLD} across >= 3 contractors)."
                        ),
                        explanation=(
                            f"{c.contractor_name} accounts for {c.project_count} of {total_with_ctr} "
                            f"contractor-assigned projects ({c.portfolio_share_pct}%). Large market participation "
                            "can occur legitimately in specialized infrastructure categories and requires procurement review."
                        ),
                        data_completeness=completeness_dict,
                        recommended_actions=[
                            "Review tender competition records and bid evaluation summaries across these projects.",
                            "Confirm whether contractor capacity limits were evaluated prior to concurrent awards.",
                        ],
                    )
                )

            # 2. Multi-District Contractor Concentration
            if c.district_count >= MULTI_DISTRICT_MIN_DISTRICTS:
                findings.append(
                    NetworkGuardFinding(
                        finding_id=_slug_id("NGF", f"MULTI_DISTRICT|{c.contractor_id}"),
                        finding_type="MULTI_DISTRICT_CONTRACTOR_CONCENTRATION",
                        severity="LOW" if c.delayed_project_count == 0 else "MEDIUM",
                        title=f"Multi-District Footprint for Contractor: {c.contractor_name}",
                        related_entities=[
                            NetworkEntityRef(
                                entity_id=c.contractor_id,
                                entity_type="CONTRACTOR",
                                name=c.contractor_name,
                            )
                        ],
                        related_project_ids=c.project_ids,
                        supporting_observations={
                            "district_count": c.district_count,
                            "districts": c.districts,
                            "project_count": c.project_count,
                            "delayed_project_count": c.delayed_project_count,
                        },
                        calculation_methodology=(
                            f"Triggered when a contractor executes active projects across >= {MULTI_DISTRICT_MIN_DISTRICTS} distinct districts."
                        ),
                        explanation=(
                            f"{c.contractor_name} holds {c.project_count} active projects spanning {c.district_count} districts "
                            f"({', '.join(c.districts)}). Cross-district operations warrant verification of simultaneous "
                            "site mobilization and supervision capacity."
                        ),
                        data_completeness=completeness_dict,
                        recommended_actions=[
                            "Verify separate engineering supervision and equipment mobilization across concurrent district sites."
                        ],
                    )
                )

            # 3. Financial Anomaly Cluster (Contractor)
            if c.financial_anomaly_count >= FINANCIAL_ANOMALY_CLUSTER_MIN:
                flagged_ids = [
                    p.id for p in ctr_groups[c.contractor_id][1] if cost_classes.get(p.id) in ELEVATED_COST_CLASSES
                ]
                findings.append(
                    NetworkGuardFinding(
                        finding_id=_slug_id("NGF", f"FIN_CLUSTER_CTR|{c.contractor_id}"),
                        finding_type="FINANCIAL_ANOMALY_CLUSTER",
                        severity="HIGH",
                        title=f"Recurring Cost Risk Signals Linked to {c.contractor_name}",
                        related_entities=[
                            NetworkEntityRef(
                                entity_id=c.contractor_id,
                                entity_type="CONTRACTOR",
                                name=c.contractor_name,
                            )
                        ],
                        related_project_ids=flagged_ids,
                        supporting_observations={
                            "flagged_project_count": c.financial_anomaly_count,
                            "total_contractor_projects": c.project_count,
                            "fair_cost_classes": {pid: cost_classes[pid] for pid in flagged_ids},
                        },
                        calculation_methodology=(
                            f"Triggered when >= {FINANCIAL_ANOMALY_CLUSTER_MIN} projects executed by the same contractor "
                            "are classified by FairCost AI as ELEVATED_RISK or HIGH_COST_ANOMALY."
                        ),
                        explanation=(
                            f"{c.financial_anomaly_count} of {c.project_count} projects linked to {c.contractor_name} "
                            "exhibit elevated FairCost expenditure/budget variance signals."
                        ),
                        data_completeness=completeness_dict,
                        recommended_actions=[
                            "Audit itemized bills of quantities, variation orders, and expenditure vouchers across the flagged projects."
                        ],
                    )
                )

            # 4. Delayed Project Network (Contractor)
            if c.delayed_project_count >= DELAYED_NETWORK_MIN:
                delayed_ids = [
                    p.id for p in ctr_groups[c.contractor_id][1] if pulse_conditions.get(p.id) in DELAYED_PULSE_CONDITIONS
                ]
                findings.append(
                    NetworkGuardFinding(
                        finding_id=_slug_id("NGF", f"DELAY_NET_CTR|{c.contractor_id}"),
                        finding_type="DELAYED_PROJECT_NETWORK",
                        severity="HIGH" if c.delayed_project_count >= 3 else "MEDIUM",
                        title=f"Multiple Delayed Projects Linked to {c.contractor_name}",
                        related_entities=[
                            NetworkEntityRef(
                                entity_id=c.contractor_id,
                                entity_type="CONTRACTOR",
                                name=c.contractor_name,
                            )
                        ],
                        related_project_ids=delayed_ids,
                        supporting_observations={
                            "delayed_project_count": c.delayed_project_count,
                            "total_contractor_projects": c.project_count,
                            "pulse_conditions": {pid: pulse_conditions[pid] for pid in delayed_ids},
                        },
                        calculation_methodology=(
                            f"Triggered when >= {DELAYED_NETWORK_MIN} projects executed by the same contractor "
                            "are classified by ProjectPulse AI as DELAYED, SIGNIFICANTLY_DELAYED, OVERDUE, or STALLED."
                        ),
                        explanation=(
                            f"{c.delayed_project_count} active projects linked to {c.contractor_name} show schedule lag "
                            "or deadline overrun conditions in ProjectPulse AI."
                        ),
                        data_completeness=completeness_dict,
                        recommended_actions=[
                            "Assess contractor resource bottlenecks and review formal extension-of-time justifications."
                        ],
                    )
                )

        # 5. Authority-level Financial & Delay Clusters
        for a in authorities_list:
            if a.financial_anomaly_count >= FINANCIAL_ANOMALY_CLUSTER_MIN:
                flagged_ids = [
                    p.id for p in auth_groups[a.authority_id][1] if cost_classes.get(p.id) in ELEVATED_COST_CLASSES
                ]
                findings.append(
                    NetworkGuardFinding(
                        finding_id=_slug_id("NGF", f"FIN_CLUSTER_AUTH|{a.authority_id}"),
                        finding_type="FINANCIAL_ANOMALY_CLUSTER",
                        severity="MEDIUM",
                        title=f"Cost Risk Concentration Under Authority: {a.authority_name}",
                        related_entities=[
                            NetworkEntityRef(
                                entity_id=a.authority_id,
                                entity_type="IMPLEMENTING_AUTHORITY",
                                name=a.authority_name,
                            )
                        ],
                        related_project_ids=flagged_ids,
                        supporting_observations={
                            "flagged_project_count": a.financial_anomaly_count,
                            "total_authority_projects": a.project_count,
                        },
                        calculation_methodology=(
                            f"Triggered when >= {FINANCIAL_ANOMALY_CLUSTER_MIN} projects under the same implementing authority "
                            "exhibit FairCost ELEVATED_RISK or HIGH_COST_ANOMALY."
                        ),
                        explanation=(
                            f"{a.financial_anomaly_count} of {a.project_count} projects overseen by {a.authority_name} "
                            "triggered FairCost variance signals."
                        ),
                        data_completeness=completeness_dict,
                        recommended_actions=[
                            "Examine cost estimation standards and milestone disbursement controls within the implementing authority."
                        ],
                    )
                )

            if a.delayed_project_count >= DELAYED_NETWORK_MIN:
                delayed_ids = [
                    p.id for p in auth_groups[a.authority_id][1] if pulse_conditions.get(p.id) in DELAYED_PULSE_CONDITIONS
                ]
                findings.append(
                    NetworkGuardFinding(
                        finding_id=_slug_id("NGF", f"DELAY_NET_AUTH|{a.authority_id}"),
                        finding_type="DELAYED_PROJECT_NETWORK",
                        severity="MEDIUM",
                        title=f"Delayed Project Concentration Under Authority: {a.authority_name}",
                        related_entities=[
                            NetworkEntityRef(
                                entity_id=a.authority_id,
                                entity_type="IMPLEMENTING_AUTHORITY",
                                name=a.authority_name,
                            )
                        ],
                        related_project_ids=delayed_ids,
                        supporting_observations={
                            "delayed_project_count": a.delayed_project_count,
                            "total_authority_projects": a.project_count,
                        },
                        calculation_methodology=(
                            f"Triggered when >= {DELAYED_NETWORK_MIN} projects under the same implementing authority "
                            "show delayed, overdue, or stalled status in ProjectPulse AI."
                        ),
                        explanation=(
                            f"{a.delayed_project_count} of {a.project_count} projects managed by {a.authority_name} "
                            "are behind schedule or overdue."
                        ),
                        data_completeness=completeness_dict,
                        recommended_actions=[
                            "Review clearance bottlenecks, land acquisition status, and supervision workflows at the authority level."
                        ],
                    )
                )

        # 6. Repeated Contractor-Authority Association
        for (ctr_id, auth_id), grp in pair_groups.items():
            shared_cnt = len(grp)
            ctr_item = contractor_map[ctr_id]
            auth_item = authority_map[auth_id]
            share_of_auth = round((shared_cnt / auth_item.project_count) * 100.0, 2)
            share_of_ctr = round((shared_cnt / ctr_item.project_count) * 100.0, 2)
            if shared_cnt >= REPEATED_PAIR_MIN_PROJECTS and (
                share_of_auth >= REPEATED_PAIR_SHARE_THRESHOLD_PCT
                or share_of_ctr >= REPEATED_PAIR_SHARE_THRESHOLD_PCT
            ):
                findings.append(
                    NetworkGuardFinding(
                        finding_id=_slug_id("NGF", f"REPEATED_PAIR|{ctr_id}|{auth_id}"),
                        finding_type="REPEATED_CONTRACTOR_AUTHORITY_ASSOCIATION",
                        severity="MEDIUM",
                        title=f"Repeated Association: {ctr_item.contractor_name} ↔ {auth_item.authority_name}",
                        related_entities=[
                            NetworkEntityRef(
                                entity_id=ctr_id,
                                entity_type="CONTRACTOR",
                                name=ctr_item.contractor_name,
                            ),
                            NetworkEntityRef(
                                entity_id=auth_id,
                                entity_type="IMPLEMENTING_AUTHORITY",
                                name=auth_item.authority_name,
                            ),
                        ],
                        related_project_ids=[p.id for p in grp],
                        supporting_observations={
                            "shared_project_count": shared_cnt,
                            "share_of_authority_projects_pct": share_of_auth,
                            "share_of_contractor_projects_pct": share_of_ctr,
                            "total_shared_sanctioned": round(
                                float(sum((Decimal(p.sanctioned_amount or 0) for p in grp), Decimal("0.00"))), 2
                            ),
                        },
                        calculation_methodology=(
                            f"Triggered when a contractor-authority pair shares >= {REPEATED_PAIR_MIN_PROJECTS} projects "
                            f"representing >= {REPEATED_PAIR_SHARE_THRESHOLD_PCT}% of either entity's active projects."
                        ),
                        explanation=(
                            f"{ctr_item.contractor_name} and {auth_item.authority_name} co-occur on {shared_cnt} projects "
                            f"({share_of_auth}% of authority projects, {share_of_ctr}% of contractor projects). "
                            "Repeated business relationships are common with empanelled contractors and are not proof of wrongdoing."
                        ),
                        data_completeness=completeness_dict,
                        recommended_actions=[
                            "Verify competitive bidding logs and empanelment criteria across the shared project awards."
                        ],
                    )
                )

        # 7. Unusual Project Relationship Pattern (Geographically near + same contractor + same authority)
        for pair in sorted(seen_near_pairs):
            pa, pb = project_by_id[pair[0]], project_by_id[pair[1]]
            ca, cb = _clean_entity(pa.contractor_name), _clean_entity(pb.contractor_name)
            aa, ab = _clean_entity(pa.implementing_authority), _clean_entity(pb.implementing_authority)
            if ca and cb and ca.lower() == cb.lower() and aa and ab and aa.lower() == ab.lower():
                dist_m = next((d for nid, d in near_adj[pa.id] if nid == pb.id), None)
                cid = _slug_id("CTR", ca)
                aid = _slug_id("AUTH", aa)
                findings.append(
                    NetworkGuardFinding(
                        finding_id=_slug_id("NGF", f"NEAR_SAME_PAIR|{pa.id}|{pb.id}"),
                        finding_type="UNUSUAL_PROJECT_RELATIONSHIP_PATTERN",
                        severity="HIGH" if (dist_m is not None and dist_m <= 250.0) else "MEDIUM",
                        title=f"Nearby Projects Share Contractor & Authority ({pa.project_code} & {pb.project_code})",
                        related_entities=[
                            NetworkEntityRef(entity_id=cid, entity_type="CONTRACTOR", name=ca),
                            NetworkEntityRef(entity_id=aid, entity_type="IMPLEMENTING_AUTHORITY", name=aa),
                        ],
                        related_project_ids=[pa.id, pb.id],
                        supporting_observations={
                            "distance_meters": round(dist_m, 2) if dist_m is not None else None,
                            "radius_threshold_meters": near_radius_meters,
                            "shared_contractor": ca,
                            "shared_authority": aa,
                            "categories": [pa.project_category, pb.project_category],
                        },
                        calculation_methodology=(
                            f"Triggered when two active projects within {near_radius_meters}m (PostGIS ST_DWithin) "
                            "share both the same contractor_name and the same implementing_authority."
                        ),
                        explanation=(
                            f"Projects {pa.project_code} and {pb.project_code} are located "
                            f"{round(dist_m, 1) if dist_m is not None else 'within threshold'}m apart and share both "
                            f"contractor '{ca}' and authority '{aa}'. Confirm distinct physical scopes to rule out split tenders."
                        ),
                        data_completeness=completeness_dict,
                        recommended_actions=[
                            "Inspect technical sanctions and physical boundaries to confirm non-overlapping work scopes."
                        ],
                    )
                )

    severity_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "INFO": 3}
    findings.sort(key=lambda f: (severity_rank.get(f.severity, 9), f.finding_type, f.finding_id))

    return {
        "analysis_status": analysis_status,
        "completeness": completeness,
        "contractors": contractors,
        "contractor_map": contractor_map,
        "authorities": authorities_list,
        "authority_map": authority_map,
        "nodes": nodes,
        "relationships": relationships,
        "findings": findings,
        "pulse_conditions": pulse_conditions,
        "cost_classes": cost_classes,
        "ctr_groups": ctr_groups,
        "auth_groups": auth_groups,
        "dist_groups": dist_groups,
        "near_adj": near_adj,
        "project_by_id": project_by_id,
    }


def get_summary(
    db: Session,
    *,
    current_user: User,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    near_radius_meters: float = DEFAULT_NEAR_RADIUS_METERS,
) -> NetworkGuardSummaryResponse:
    projects = network_guard_repository.fetch_authorized_active_projects(
        db, current_user=current_user, state=state, district=district, category=category
    )
    model = _build_network_model(db, projects, near_radius_meters=near_radius_meters)
    findings: List[NetworkGuardFinding] = model["findings"]
    return NetworkGuardSummaryResponse(
        analysis_status=model["analysis_status"],
        total_projects=len(projects),
        distinct_contractors=len(model["contractors"]),
        distinct_authorities=len(model["authorities"]),
        distinct_districts=len(model["dist_groups"]),
        total_relationships=len(model["relationships"]),
        findings_count=len(findings),
        high_severity_findings_count=sum(1 for f in findings if f.severity == "HIGH"),
        data_completeness=model["completeness"],
        top_contractors=model["contractors"][:5],
        top_authorities=model["authorities"][:5],
        recent_findings=findings[:10],
        methodology_thresholds=_thresholds_dict(near_radius_meters),
        disclaimer=NETWORK_GUARD_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def get_network_graph(
    db: Session,
    *,
    current_user: User,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    near_radius_meters: float = DEFAULT_NEAR_RADIUS_METERS,
    limit: int = 200,
) -> NetworkGraphResponse:
    projects = network_guard_repository.fetch_authorized_active_projects(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        limit=limit,
    )
    model = _build_network_model(db, projects, near_radius_meters=near_radius_meters)
    return NetworkGraphResponse(
        analysis_status=model["analysis_status"],
        node_count=len(model["nodes"]),
        relationship_count=len(model["relationships"]),
        nodes=model["nodes"],
        relationships=model["relationships"],
        data_completeness=model["completeness"],
        methodology_thresholds=_thresholds_dict(near_radius_meters),
        disclaimer=NETWORK_GUARD_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def list_contractors(
    db: Session,
    *,
    current_user: User,
    search: Optional[str] = None,
    min_projects: int = 1,
    page: int = 1,
    page_size: int = 20,
) -> ContractorListResponse:
    projects = network_guard_repository.fetch_authorized_active_projects(db, current_user=current_user)
    model = _build_network_model(db, projects)
    items: List[ContractorSummaryItem] = model["contractors"]
    if search and search.strip():
        q = search.strip().lower()
        items = [c for c in items if q in c.contractor_name.lower()]
    if min_projects > 1:
        items = [c for c in items if c.project_count >= min_projects]

    total = len(items)
    start = (page - 1) * page_size
    return ContractorListResponse(
        analysis_status=model["analysis_status"],
        items=items[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        data_completeness=model["completeness"],
        disclaimer=NETWORK_GUARD_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def get_contractor_detail(
    db: Session,
    *,
    current_user: User,
    contractor_id: str,
) -> ContractorDetailResponse:
    projects = network_guard_repository.fetch_authorized_active_projects(db, current_user=current_user)
    model = _build_network_model(db, projects)
    contractor: Optional[ContractorSummaryItem] = model["contractor_map"].get(contractor_id)
    if contractor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contractor entity not found in authorized project scope.",
        )

    grp: List[Project] = model["ctr_groups"][contractor_id][1]
    pulse_conditions = model["pulse_conditions"]
    cost_classes = model["cost_classes"]

    proj_refs = [
        ContractorProjectRef(
            project_id=p.id,
            project_code=p.project_code,
            project_name=p.project_name,
            project_category=p.project_category,
            district=p.district,
            state=p.state,
            implementing_authority=_clean_entity(p.implementing_authority),
            sanctioned_amount=float(p.sanctioned_amount or 0),
            expenditure_amount=float(p.expenditure_amount or 0),
            reported_progress=float(p.reported_progress or 0),
            pulse_condition=pulse_conditions.get(p.id, "UNKNOWN"),
            fair_cost_classification=cost_classes.get(p.id, "UNKNOWN"),
        )
        for p in grp
    ]

    auth_assoc_counts: Dict[str, Tuple[str, List[int]]] = {}
    for p in grp:
        aname = _clean_entity(p.implementing_authority)
        if aname:
            aid = _slug_id("AUTH", aname)
            if aid not in auth_assoc_counts:
                auth_assoc_counts[aid] = (aname, [])
            auth_assoc_counts[aid][1].append(p.id)

    auth_associations = [
        {
            "authority_id": aid,
            "authority_name": aname,
            "shared_project_count": len(pids),
            "project_ids": pids,
        }
        for aid, (aname, pids) in sorted(
            auth_assoc_counts.items(), key=lambda kv: (-len(kv[1][1]), kv[1][0])
        )
    ]

    related_findings = [
        f
        for f in model["findings"]
        if any(e.entity_id == contractor_id for e in f.related_entities)
    ]

    return ContractorDetailResponse(
        contractor=contractor,
        projects=proj_refs,
        authority_associations=auth_associations,
        findings=related_findings,
        disclaimer=NETWORK_GUARD_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def list_authorities(
    db: Session,
    *,
    current_user: User,
    search: Optional[str] = None,
    min_projects: int = 1,
    page: int = 1,
    page_size: int = 20,
) -> AuthorityListResponse:
    projects = network_guard_repository.fetch_authorized_active_projects(db, current_user=current_user)
    model = _build_network_model(db, projects)
    items: List[AuthoritySummaryItem] = model["authorities"]
    if search and search.strip():
        q = search.strip().lower()
        items = [a for a in items if q in a.authority_name.lower()]
    if min_projects > 1:
        items = [a for a in items if a.project_count >= min_projects]

    total = len(items)
    start = (page - 1) * page_size
    return AuthorityListResponse(
        analysis_status=model["analysis_status"],
        items=items[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        data_completeness=model["completeness"],
        disclaimer=NETWORK_GUARD_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def list_relationships(
    db: Session,
    *,
    current_user: User,
    relationship_type: Optional[str] = None,
    near_radius_meters: float = DEFAULT_NEAR_RADIUS_METERS,
    page: int = 1,
    page_size: int = 50,
) -> RelationshipListResponse:
    projects = network_guard_repository.fetch_authorized_active_projects(db, current_user=current_user)
    model = _build_network_model(db, projects, near_radius_meters=near_radius_meters)
    items: List[NetworkRelationship] = model["relationships"]
    if relationship_type:
        items = [r for r in items if r.relationship_type == relationship_type]

    total = len(items)
    start = (page - 1) * page_size
    return RelationshipListResponse(
        analysis_status=model["analysis_status"],
        items=items[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        disclaimer=NETWORK_GUARD_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def list_findings(
    db: Session,
    *,
    current_user: User,
    severity: Optional[str] = None,
    finding_type: Optional[str] = None,
    near_radius_meters: float = DEFAULT_NEAR_RADIUS_METERS,
    page: int = 1,
    page_size: int = 25,
) -> NetworkFindingsResponse:
    projects = network_guard_repository.fetch_authorized_active_projects(db, current_user=current_user)
    model = _build_network_model(db, projects, near_radius_meters=near_radius_meters)
    items: List[NetworkGuardFinding] = model["findings"]
    if severity:
        items = [f for f in items if f.severity == severity.upper()]
    if finding_type:
        items = [f for f in items if f.finding_type == finding_type.upper()]

    total = len(items)
    start = (page - 1) * page_size
    return NetworkFindingsResponse(
        analysis_status=model["analysis_status"],
        items=items[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        data_completeness=model["completeness"],
        methodology_thresholds=_thresholds_dict(near_radius_meters),
        disclaimer=NETWORK_GUARD_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def get_project_network(
    db: Session,
    *,
    current_user: User,
    project_id: int,
    near_radius_meters: float = DEFAULT_NEAR_RADIUS_METERS,
) -> ProjectNetworkResponse:
    project = evidence_service.ensure_project_access(
        db, project_id=project_id, current_user=current_user
    )
    if project.is_archived:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    projects = network_guard_repository.fetch_authorized_active_projects(db, current_user=current_user)
    model = _build_network_model(db, projects, near_radius_meters=near_radius_meters)
    project_by_id: Dict[int, Project] = model["project_by_id"]

    ctr_name = _clean_entity(project.contractor_name)
    auth_name = _clean_entity(project.implementing_authority)
    ctr_id = _slug_id("CTR", ctr_name) if ctr_name else None
    auth_id = _slug_id("AUTH", auth_name) if auth_name else None

    shared_ctr = []
    if ctr_id and ctr_id in model["ctr_groups"]:
        for peer in model["ctr_groups"][ctr_id][1]:
            if peer.id != project.id:
                shared_ctr.append(
                    {
                        "project_id": peer.id,
                        "project_code": peer.project_code,
                        "project_name": peer.project_name,
                        "district": peer.district,
                        "state": peer.state,
                    }
                )

    shared_auth = []
    if auth_id and auth_id in model["auth_groups"]:
        for peer in model["auth_groups"][auth_id][1]:
            if peer.id != project.id:
                shared_auth.append(
                    {
                        "project_id": peer.id,
                        "project_code": peer.project_code,
                        "project_name": peer.project_name,
                        "district": peer.district,
                        "state": peer.state,
                    }
                )

    nearby = []
    for nid, dist_m in model["near_adj"].get(project.id, []):
        peer = project_by_id.get(nid)
        if peer:
            nearby.append(
                {
                    "project_id": peer.id,
                    "project_code": peer.project_code,
                    "project_name": peer.project_name,
                    "distance_meters": round(dist_m, 2),
                    "same_contractor": bool(
                        ctr_name
                        and _clean_entity(peer.contractor_name)
                        and ctr_name.lower() == _clean_entity(peer.contractor_name).lower()  # type: ignore[union-attr]
                    ),
                    "same_authority": bool(
                        auth_name
                        and _clean_entity(peer.implementing_authority)
                        and auth_name.lower() == _clean_entity(peer.implementing_authority).lower()  # type: ignore[union-attr]
                    ),
                }
            )

    p_node = f"PROJ-{project.id}"
    rels = [
        r
        for r in model["relationships"]
        if r.source_node_id == p_node
        or r.target_node_id == p_node
        or project.id in r.supporting_project_ids
    ]
    proj_findings = [f for f in model["findings"] if project.id in f.related_project_ids]
    p_status: NetworkAnalysisStatus = (
        "INSUFFICIENT_DATA" if (ctr_name is None and auth_name is None) else "AVAILABLE"
    )

    return ProjectNetworkResponse(
        project_id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        contractor_id=ctr_id,
        contractor_name=ctr_name,
        authority_id=auth_id,
        implementing_authority=auth_name,
        district=project.district,
        state=project.state,
        analysis_status=p_status,
        shared_contractor_projects=shared_ctr,
        shared_authority_projects=shared_auth,
        nearby_projects=nearby,
        relationships=rels,
        findings=proj_findings,
        disclaimer=NETWORK_GUARD_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )
