from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Set, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.project_auth import (
    can_official_access_project,
    ensure_official_project_access,
)
from app.models.project import Project
from app.models.user import User
from app.repositories import geotemporal_repository, project_repository
from app.schemas.fair_cost import FairCostAnalysisResponse
from app.schemas.geotemporal import (
    AnalysisStatus,
    ClusterProjectItem,
    GeoDistributionResponse,
    GeoTemporalFinding,
    GeoTemporalSummaryResponse,
    InvestigationPriority,
    NearbyProjectItem,
    ProjectGeoTemporalResponse,
    PublicGeoDistributionResponse,
    RegionalComparisonItem,
    RegionalComparisonResponse,
    RegionalRiskBucket,
    RegionCountItem,
    SpatialClusterItem,
    SpatialClustersResponse,
    SpatialRisksResponse,
    TemporalGranularity,
    TemporalPeriodBucket,
    TemporalTrendsResponse,
)
from app.schemas.project_pulse import ProjectPulseAnalysisResponse
from app.services import fair_cost_service, project_pulse_service

GEOTEMPORAL_DISCLAIMER = (
    "GeoTemporal findings are deterministic spatial and temporal patterns intended to "
    "prioritize human review. Regional concentration or correlation does not imply "
    "causation, misconduct, or fraud."
)


def _q2(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _q6(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def _has_coords(project: Project) -> bool:
    return project.latitude is not None and project.longitude is not None


def _evaluate_pulse_and_cost(
    db: Session,
    projects: List[Project],
    reference_date: Optional[date] = None,
) -> Tuple[Dict[int, ProjectPulseAnalysisResponse], Dict[int, FairCostAnalysisResponse]]:
    peers_map = geotemporal_repository.fetch_category_peers_map(db, projects)
    pulse_map = {
        p.id: project_pulse_service.analyze_project(p, reference_date=reference_date)
        for p in projects
    }
    cost_map = {
        p.id: fair_cost_service.analyze_project(
            p, category_peers=peers_map[p.project_category.strip().lower()]
        )
        for p in projects
    }
    return pulse_map, cost_map


def _build_region_counts(
    projects: List[Project],
    key_fn,
    parent_fn=None,
) -> List[RegionCountItem]:
    total = len(projects)
    grouped: Dict[Tuple[str, Optional[str]], List[Project]] = defaultdict(list)
    for p in projects:
        name = (key_fn(p) or "Unspecified").strip()
        parent = parent_fn(p).strip() if parent_fn and parent_fn(p) else None
        grouped[(name, parent)].append(p)

    items: List[RegionCountItem] = []
    for (name, parent), group in grouped.items():
        count = len(group)
        geocoded = sum(1 for p in group if _has_coords(p))
        share = _q2((Decimal(count) / Decimal(total)) * Decimal("100")) if total > 0 else Decimal("0.00")
        sanctioned = _q2(sum((Decimal(p.sanctioned_amount or 0) for p in group), Decimal("0.00")))
        expenditure = _q2(sum((Decimal(p.expenditure_amount or 0) for p in group), Decimal("0.00")))
        items.append(
            RegionCountItem(
                name=name,
                parent_region=parent,
                project_count=count,
                geocoded_count=geocoded,
                share_pct=share,
                total_sanctioned=sanctioned,
                total_expenditure=expenditure,
            )
        )
    items.sort(key=lambda r: (-r.project_count, r.name))
    return items


def get_distribution(
    db: Session,
    *,
    current_user: Optional[User] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 500,
) -> GeoDistributionResponse:
    """Section 4A: Geographic distribution across states, districts, and cities."""
    now = datetime.now(timezone.utc)
    projects = geotemporal_repository.fetch_active_projects(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        limit=limit,
    )
    total = len(projects)
    geocoded = sum(1 for p in projects if _has_coords(p))
    missing = total - geocoded
    completeness = (
        _q2((Decimal(geocoded) / Decimal(total)) * Decimal("100")) if total > 0 else None
    )

    by_state = _build_region_counts(projects, lambda p: p.state)
    by_district = _build_region_counts(projects, lambda p: p.district, lambda p: p.state)
    by_city = _build_region_counts(projects, lambda p: p.city or p.district, lambda p: p.district)

    findings: List[GeoTemporalFinding] = []
    if total == 0:
        concentration_status: AnalysisStatus = "INSUFFICIENT_DATA"
        findings.append(
            GeoTemporalFinding(
                finding_id="GEO-DIST-EMPTY",
                classification="INSUFFICIENT_DATA",
                severity="INSUFFICIENT_DATA",
                supporting_project_codes=[],
                methodology="Regional aggregation over active PostgreSQL projects.",
                explanation="No active projects match the requested geographic filters.",
                data_limitations=["Zero active project records available for distribution analysis."],
            )
        )
    else:
        concentration_status = "AVAILABLE" if total >= 2 else "INSUFFICIENT_DATA"
        if missing > 0:
            missing_codes = [p.project_code for p in projects if not _has_coords(p)][:20]
            findings.append(
                GeoTemporalFinding(
                    finding_id="GEO-DIST-COORDS-MISSING",
                    classification="COORDINATE_COMPLETENESS",
                    severity="MEDIUM" if missing / total >= 0.25 else "LOW",
                    supporting_project_codes=missing_codes,
                    methodology="Count of active projects missing WGS84 latitude/longitude.",
                    explanation=(
                        f"{missing} of {total} active project(s) lack WGS84 coordinates "
                        f"({completeness}% completeness) and are excluded from spatial clustering."
                    ),
                    data_limitations=["Missing coordinates prevent PostGIS distance/cluster analysis for those projects."],
                )
            )
        if total >= 3 and by_district and by_district[0].share_pct >= Decimal("60.00"):
            top = by_district[0]
            top_codes = [p.project_code for p in projects if p.district == top.name][:20]
            findings.append(
                GeoTemporalFinding(
                    finding_id="GEO-DIST-REGIONAL-CONCENTRATION",
                    classification="REGIONAL_CONCENTRATION",
                    severity="MEDIUM",
                    supporting_project_codes=top_codes,
                    methodology="District project share relative to active portfolio.",
                    explanation=(
                        f"District '{top.name}' ({top.parent_region}) accounts for "
                        f"{top.project_count}/{total} projects ({top.share_pct}% of analyzed portfolio)."
                    ),
                    data_limitations=[
                        "Population-normalized density is intentionally omitted because authoritative census data is not loaded."
                    ],
                )
            )

    return GeoDistributionResponse(
        total_projects=total,
        geocoded_projects=geocoded,
        missing_coordinate_projects=missing,
        coordinate_completeness_pct=completeness,
        by_state=by_state,
        by_district=by_district,
        by_city=by_city,
        concentration_status=concentration_status,
        findings=findings,
        analysis_disclaimer=GEOTEMPORAL_DISCLAIMER,
        evaluated_at=now,
    )


def get_public_distribution(
    db: Session,
    *,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
) -> PublicGeoDistributionResponse:
    """Public transparency geographic distribution (active projects only, no internal findings)."""
    full = get_distribution(db, state=state, district=district, category=category)
    return PublicGeoDistributionResponse(
        total_projects=full.total_projects,
        geocoded_projects=full.geocoded_projects,
        coordinate_completeness_pct=full.coordinate_completeness_pct,
        by_state=full.by_state,
        by_district=full.by_district,
        by_city=full.by_city,
        evaluated_at=full.evaluated_at,
    )


def _run_geodesic_dbscan(
    project_ids: List[int],
    adjacency: Dict[int, List[Tuple[int, float]]],
    min_points: int,
) -> Tuple[List[List[int]], List[int]]:
    """Deterministic DBSCAN over exact PostGIS geodesic neighbor graph."""
    visited: Set[int] = set()
    assigned: Set[int] = set()
    clusters: List[List[int]] = []

    def region_neighbors(pid: int) -> List[int]:
        return [pid] + [nbr for nbr, _d in adjacency.get(pid, [])]

    for pid in project_ids:
        if pid in visited:
            continue
        visited.add(pid)
        neighbors = region_neighbors(pid)
        if len(neighbors) < min_points:
            continue

        cluster: List[int] = []
        queue = list(neighbors)
        queued = set(queue)
        while queue:
            curr = queue.pop(0)
            if curr not in visited:
                visited.add(curr)
                curr_neighbors = region_neighbors(curr)
                if len(curr_neighbors) >= min_points:
                    for cn in curr_neighbors:
                        if cn not in queued:
                            queued.add(cn)
                            queue.append(cn)
            if curr not in assigned:
                assigned.add(curr)
                cluster.append(curr)
        if cluster:
            clusters.append(cluster)

    isolated = [pid for pid in project_ids if pid not in assigned]
    return clusters, isolated


def get_spatial_clusters(
    db: Session,
    *,
    current_user: Optional[User] = None,
    eps_meters: float = 2000.0,
    min_points: int = 2,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 500,
    reference_date: Optional[date] = None,
) -> SpatialClustersResponse:
    """Section 4B: PostGIS WGS84 geodesic DBSCAN clustering & intra-cluster disparity detection."""
    now = datetime.now(timezone.utc)
    projects = geotemporal_repository.fetch_active_projects(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        limit=limit,
    )
    geocoded = [p for p in projects if _has_coords(p)]
    missing_count = len(projects) - len(geocoded)
    proj_by_id = {p.id: p for p in geocoded}

    if len(geocoded) < min_points:
        pulse_map, cost_map = _evaluate_pulse_and_cost(db, geocoded, reference_date)
        isolated_items = [
            ClusterProjectItem(
                project_id=p.id,
                project_code=p.project_code,
                project_name=p.project_name,
                project_category=p.project_category,
                district=p.district,
                state=p.state,
                latitude=Decimal(p.latitude),
                longitude=Decimal(p.longitude),
                sanctioned_amount=_q2(Decimal(p.sanctioned_amount)),
                reported_progress=_q2(Decimal(p.reported_progress)),
                pulse_risk_severity=pulse_map[p.id].risk_severity,
                cost_risk_classification=cost_map[p.id].risk_classification,
            )
            for p in geocoded
        ]
        return SpatialClustersResponse(
            eps_meters=eps_meters,
            min_points=min_points,
            total_geocoded_projects=len(geocoded),
            clustered_project_count=0,
            isolated_project_count=len(isolated_items),
            missing_coordinate_count=missing_count,
            cluster_status="INSUFFICIENT_DATA",
            clusters=[],
            isolated_projects=isolated_items,
            findings=[
                GeoTemporalFinding(
                    finding_id="GEO-CLUSTER-INSUFFICIENT",
                    classification="INSUFFICIENT_DATA",
                    severity="INSUFFICIENT_DATA",
                    supporting_project_codes=[p.project_code for p in geocoded],
                    methodology=f"PostGIS ST_DWithin geodesic DBSCAN (eps={eps_meters}m, min_points={min_points}).",
                    explanation=(
                        f"Only {len(geocoded)} geocoded project(s) available; at least {min_points} "
                        "geocoded projects are required for spatial clustering."
                    ),
                    data_limitations=["Add valid WGS84 coordinates to more projects to identify spatial clusters."],
                )
            ],
            analysis_disclaimer=GEOTEMPORAL_DISCLAIMER,
            evaluated_at=now,
        )

    pulse_map, cost_map = _evaluate_pulse_and_cost(db, geocoded, reference_date)
    ordered_ids = [p.id for p in geocoded]
    adjacency = geotemporal_repository.fetch_geodesic_neighbor_pairs(
        db, project_ids=ordered_ids, eps_meters=eps_meters
    )
    raw_clusters, isolated_ids = _run_geodesic_dbscan(ordered_ids, adjacency, min_points)

    cluster_items: List[SpatialClusterItem] = []
    findings: List[GeoTemporalFinding] = []

    for idx, member_ids in enumerate(raw_clusters, start=1):
        members = [proj_by_id[mid] for mid in member_ids]
        member_set = set(member_ids)

        avg_lat = _q6(sum((Decimal(m.latitude) for m in members), Decimal("0")) / Decimal(len(members)))
        avg_lng = _q6(sum((Decimal(m.longitude) for m in members), Decimal("0")) / Decimal(len(members)))

        max_span = 0.0
        for mid in member_ids:
            for nbr, dist in adjacency.get(mid, []):
                if nbr in member_set and dist > max_span:
                    max_span = dist

        progresses = [Decimal(m.reported_progress or 0) for m in members]
        mean_prog = _q2(sum(progresses) / Decimal(len(progresses)))
        prog_spread = _q2(max(progresses) - min(progresses))

        budgets = [Decimal(m.sanctioned_amount or 0) for m in members]
        mean_budget = _q2(sum(budgets) / Decimal(len(budgets)))
        positive_budgets = [b for b in budgets if b > 0]
        budget_disparity = (
            len(positive_budgets) >= 2 and (max(positive_budgets) / min(positive_budgets)) >= Decimal("2.0")
        )

        high_risk_cnt = sum(
            1
            for m in members
            if pulse_map[m.id].risk_severity in ("HIGH", "CRITICAL")
            or cost_map[m.id].risk_classification in ("ELEVATED_RISK", "HIGH_COST_ANOMALY")
        )
        has_disparity = prog_spread >= Decimal("35.00") or budget_disparity

        c_projects = [
            ClusterProjectItem(
                project_id=m.id,
                project_code=m.project_code,
                project_name=m.project_name,
                project_category=m.project_category,
                district=m.district,
                state=m.state,
                latitude=Decimal(m.latitude),
                longitude=Decimal(m.longitude),
                sanctioned_amount=_q2(Decimal(m.sanctioned_amount)),
                reported_progress=_q2(Decimal(m.reported_progress)),
                pulse_risk_severity=pulse_map[m.id].risk_severity,
                cost_risk_classification=cost_map[m.id].risk_classification,
            )
            for m in members
        ]
        cluster_items.append(
            SpatialClusterItem(
                cluster_id=idx,
                project_count=len(members),
                centroid_latitude=avg_lat,
                centroid_longitude=avg_lng,
                max_span_meters=_q2(Decimal(str(max_span))),
                districts=sorted({m.district for m in members}),
                categories=sorted({m.project_category for m in members}),
                mean_progress_pct=mean_prog,
                progress_spread_pct=prog_spread,
                mean_sanctioned_amount=mean_budget,
                high_risk_count=high_risk_cnt,
                has_performance_disparity=has_disparity,
                projects=c_projects,
            )
        )

        if has_disparity or high_risk_cnt >= 2:
            sev = "HIGH" if high_risk_cnt >= 2 else "MEDIUM"
            findings.append(
                GeoTemporalFinding(
                    finding_id=f"GEO-CLUSTER-{idx}",
                    classification="CLUSTER_PERFORMANCE_DISPARITY" if has_disparity else "HIGH_RISK_SPATIAL_CLUSTER",
                    severity=sev,
                    supporting_project_codes=[m.project_code for m in members],
                    methodology=f"PostGIS ST_DWithin geodesic DBSCAN (eps={eps_meters}m, min_points={min_points}).",
                    explanation=(
                        f"Spatial Cluster #{idx} groups {len(members)} nearby projects within "
                        f"{_q2(Decimal(str(max_span)))}m (progress spread {prog_spread}%, "
                        f"{high_risk_cnt} elevated/high-risk project(s))."
                    ),
                    data_limitations=[
                        "Proximity is computed from project point coordinates without cadastral polygon boundaries."
                    ],
                )
            )

    isolated_items = [
        ClusterProjectItem(
            project_id=proj_by_id[iid].id,
            project_code=proj_by_id[iid].project_code,
            project_name=proj_by_id[iid].project_name,
            project_category=proj_by_id[iid].project_category,
            district=proj_by_id[iid].district,
            state=proj_by_id[iid].state,
            latitude=Decimal(proj_by_id[iid].latitude),
            longitude=Decimal(proj_by_id[iid].longitude),
            sanctioned_amount=_q2(Decimal(proj_by_id[iid].sanctioned_amount)),
            reported_progress=_q2(Decimal(proj_by_id[iid].reported_progress)),
            pulse_risk_severity=pulse_map[iid].risk_severity,
            cost_risk_classification=cost_map[iid].risk_classification,
        )
        for iid in isolated_ids
    ]

    return SpatialClustersResponse(
        eps_meters=eps_meters,
        min_points=min_points,
        total_geocoded_projects=len(geocoded),
        clustered_project_count=sum(c.project_count for c in cluster_items),
        isolated_project_count=len(isolated_items),
        missing_coordinate_count=missing_count,
        cluster_status="AVAILABLE",
        clusters=cluster_items,
        isolated_projects=isolated_items,
        findings=findings,
        analysis_disclaimer=GEOTEMPORAL_DISCLAIMER,
        evaluated_at=now,
    )


def get_spatial_risks(
    db: Session,
    *,
    current_user: Optional[User] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 500,
    reference_date: Optional[date] = None,
) -> SpatialRisksResponse:
    """Section 4C: Aggregate ProjectPulse AI and FairCost AI risks by state/district."""
    now = datetime.now(timezone.utc)
    projects = geotemporal_repository.fetch_active_projects(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        limit=limit,
    )
    pulse_map, cost_map = _evaluate_pulse_and_cost(db, projects, reference_date)

    grouped: Dict[Tuple[str, str], List[Project]] = defaultdict(list)
    for p in projects:
        grouped[(p.state, p.district)].append(p)

    regions: List[RegionalRiskBucket] = []
    findings: List[GeoTemporalFinding] = []
    total_high_risk = 0

    for (st, dist), group in grouped.items():
        delayed = sum(
            1 for p in group if pulse_map[p.id].timeline_condition in ("DELAYED", "SEVERELY_DELAYED", "DEADLINE_APPROACHING")
        )
        overdue = sum(1 for p in group if pulse_map[p.id].timeline_condition == "OVERDUE")
        stalled = sum(1 for p in group if pulse_map[p.id].timeline_condition == "STALLED")
        overrun = sum(1 for p in group if cost_map[p.id].expenditure_amount > cost_map[p.id].sanctioned_amount)
        high_util = sum(
            1
            for p in group
            if cost_map[p.id].expenditure_utilization_pct is not None
            and cost_map[p.id].expenditure_utilization_pct >= Decimal("80.00")
        )
        incomplete = sum(
            1
            for p in group
            if pulse_map[p.id].risk_severity == "INSUFFICIENT_DATA"
            or cost_map[p.id].risk_classification == "INSUFFICIENT_DATA"
            or not _has_coords(p)
        )
        high_or_crit = sum(
            1
            for p in group
            if pulse_map[p.id].risk_severity in ("HIGH", "CRITICAL")
            or cost_map[p.id].risk_classification in ("ELEVATED_RISK", "HIGH_COST_ANOMALY")
        )
        total_high_risk += high_or_crit
        risk_pct = _q2((Decimal(high_or_crit) / Decimal(len(group))) * Decimal("100"))

        if high_or_crit >= 2 and risk_pct >= Decimal("50.00"):
            priority: InvestigationPriority = "HIGH"
        elif high_or_crit >= 1 and risk_pct >= Decimal("35.00"):
            priority = "ELEVATED"
        elif delayed + overdue + overrun > 0:
            priority = "MODERATE"
        else:
            priority = "LOW"

        regions.append(
            RegionalRiskBucket(
                state=st,
                district=dist,
                total_projects=len(group),
                delayed_count=delayed,
                overdue_count=overdue,
                stalled_count=stalled,
                overrun_count=overrun,
                high_utilization_count=high_util,
                incomplete_data_count=incomplete,
                high_or_critical_risk_count=high_or_crit,
                risk_concentration_pct=risk_pct,
                investigation_priority=priority,
            )
        )

        if priority in ("HIGH", "ELEVATED"):
            flagged_codes = [
                p.project_code
                for p in group
                if pulse_map[p.id].risk_severity in ("HIGH", "CRITICAL")
                or cost_map[p.id].risk_classification in ("ELEVATED_RISK", "HIGH_COST_ANOMALY")
            ]
            findings.append(
                GeoTemporalFinding(
                    finding_id=f"GEO-RISK-{dist.upper().replace(' ', '_')}",
                    classification="REGIONAL_RISK_CONCENTRATION",
                    severity="HIGH" if priority == "HIGH" else "MEDIUM",
                    supporting_project_codes=flagged_codes,
                    methodology="District-level aggregation of ProjectPulse AI and FairCost AI risk classifications.",
                    explanation=(
                        f"District '{dist}' ({st}) has {high_or_crit}/{len(group)} project(s) "
                        f"({risk_pct}%) flagged as elevated/high risk ({overdue} overdue, "
                        f"{delayed} delayed, {overrun} cost overrun) — recommended as an investigation priority."
                    ),
                    data_limitations=[
                        "Regional risk concentration prioritizes audit review and is not evidence of misconduct."
                    ],
                )
            )

    regions.sort(key=lambda r: (-r.high_or_critical_risk_count, -r.risk_concentration_pct, r.district))
    return SpatialRisksResponse(
        total_projects_evaluated=len(projects),
        high_risk_projects_count=total_high_risk,
        regions=regions,
        findings=findings,
        analysis_disclaimer=GEOTEMPORAL_DISCLAIMER,
        evaluated_at=now,
    )


def _period_key(dt: date, granularity: TemporalGranularity) -> str:
    if granularity == "quarterly":
        q = ((dt.month - 1) // 3) + 1
        return f"{dt.year}-Q{q}"
    return f"{dt.year}-{dt.month:02d}"


def get_temporal_trends(
    db: Session,
    *,
    current_user: Optional[User] = None,
    granularity: TemporalGranularity = "monthly",
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 500,
    reference_date: Optional[date] = None,
) -> TemporalTrendsResponse:
    """Section 4D: Monthly/quarterly lifecycle, deadline, and delay trend analysis."""
    now = datetime.now(timezone.utc)
    projects = geotemporal_repository.fetch_active_projects(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        limit=limit,
    )
    pulse_map, _cost_map = _evaluate_pulse_and_cost(db, projects, reference_date)

    created_by_p: Dict[str, int] = defaultdict(int)
    started_by_p: Dict[str, int] = defaultdict(int)
    expected_by_p: Dict[str, int] = defaultdict(int)
    delayed_by_p: Dict[str, int] = defaultdict(int)
    sanctioned_by_p: Dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    periods: Set[str] = set()

    completed = 0
    ongoing = 0
    not_started = 0
    delayed_or_overdue = 0
    missing_start = 0
    missing_end = 0

    for p in projects:
        pulse = pulse_map[p.id]
        if pulse.timeline_condition == "COMPLETED":
            completed += 1
        elif pulse.timeline_condition == "NOT_STARTED":
            not_started += 1
        else:
            ongoing += 1

        is_delayed = pulse.timeline_condition in ("DELAYED", "SEVERELY_DELAYED", "OVERDUE", "DEADLINE_APPROACHING")
        if is_delayed:
            delayed_or_overdue += 1

        created_dt = p.created_at.date() if p.created_at else now.date()
        ckey = _period_key(created_dt, granularity)
        periods.add(ckey)
        created_by_p[ckey] += 1
        sanctioned_by_p[ckey] += Decimal(p.sanctioned_amount or 0)

        if p.start_date is not None:
            skey = _period_key(p.start_date, granularity)
            periods.add(skey)
            started_by_p[skey] += 1
        else:
            missing_start += 1

        if p.expected_completion_date is not None:
            ekey = _period_key(p.expected_completion_date, granularity)
            periods.add(ekey)
            expected_by_p[ekey] += 1
            if is_delayed:
                delayed_by_p[ekey] += 1
        else:
            missing_end += 1

    buckets = [
        TemporalPeriodBucket(
            period=per,
            created_count=created_by_p[per],
            started_count=started_by_p[per],
            expected_completion_count=expected_by_p[per],
            delayed_or_overdue_count=delayed_by_p[per],
            total_sanctioned=_q2(sanctioned_by_p[per]),
        )
        for per in sorted(periods)
    ]

    trend_status: AnalysisStatus = "AVAILABLE" if len(projects) >= 2 and len(buckets) >= 1 else "INSUFFICIENT_DATA"
    findings: List[GeoTemporalFinding] = []

    if trend_status == "INSUFFICIENT_DATA":
        findings.append(
            GeoTemporalFinding(
                finding_id="GEO-TEMP-INSUFFICIENT",
                classification="INSUFFICIENT_DATA",
                severity="INSUFFICIENT_DATA",
                supporting_project_codes=[p.project_code for p in projects],
                methodology=f"{granularity.title()} lifecycle aggregation over project timestamps and schedule dates.",
                explanation=(
                    f"Only {len(projects)} project(s) available; insufficient historical records to identify temporal trends."
                ),
                data_limitations=["Historical progress snapshots are not fabricated when records are sparse."],
            )
        )
    else:
        if missing_start > 0 or missing_end > 0:
            findings.append(
                GeoTemporalFinding(
                    finding_id="GEO-TEMP-MISSING-DATES",
                    classification="SCHEDULE_DATA_GAP",
                    severity="LOW",
                    supporting_project_codes=[
                        p.project_code for p in projects if p.start_date is None or p.expected_completion_date is None
                    ][:20],
                    methodology="Audit of NULL start_date and expected_completion_date fields.",
                    explanation=(
                        f"{missing_start} project(s) lack start_date and {missing_end} lack "
                        "expected_completion_date."
                    ),
                    data_limitations=["Projects without schedule dates are excluded from start/completion period buckets."],
                )
            )
        if delayed_or_overdue > 0:
            peak_delay = max(buckets, key=lambda b: b.delayed_or_overdue_count)
            findings.append(
                GeoTemporalFinding(
                    finding_id="GEO-TEMP-DELAY-CLUSTER",
                    classification="TEMPORAL_DELAY_CONCENTRATION",
                    severity="HIGH" if delayed_or_overdue / len(projects) >= 0.5 else "MEDIUM",
                    supporting_project_codes=[
                        p.project_code
                        for p in projects
                        if pulse_map[p.id].timeline_condition in ("DELAYED", "SEVERELY_DELAYED", "OVERDUE", "DEADLINE_APPROACHING")
                    ][:20],
                    methodology=f"{granularity.title()} count of delayed/overdue projects grouped by expected_completion_date.",
                    explanation=(
                        f"{delayed_or_overdue} of {len(projects)} active projects are delayed or overdue; "
                        f"highest expected-completion delay concentration occurs in {peak_delay.period} "
                        f"({peak_delay.delayed_or_overdue_count} project(s))."
                    ),
                    data_limitations=["Temporal patterns reflect current project records, not synthetic historical time series."],
                )
            )

    return TemporalTrendsResponse(
        granularity=granularity,
        total_projects=len(projects),
        completed_count=completed,
        ongoing_count=ongoing,
        not_started_count=not_started,
        delayed_or_overdue_count=delayed_or_overdue,
        missing_start_date_count=missing_start,
        missing_completion_date_count=missing_end,
        trend_status=trend_status,
        buckets=buckets,
        findings=findings,
        analysis_disclaimer=GEOTEMPORAL_DISCLAIMER,
        evaluated_at=now,
    )


def get_regional_comparison(
    db: Session,
    *,
    current_user: Optional[User] = None,
    state: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 500,
    reference_date: Optional[date] = None,
) -> RegionalComparisonResponse:
    """Section 4E: Regional performance comparison & correlation analysis."""
    now = datetime.now(timezone.utc)
    projects = geotemporal_repository.fetch_active_projects(
        db, current_user=current_user, state=state, category=category, limit=limit
    )
    pulse_map, cost_map = _evaluate_pulse_and_cost(db, projects, reference_date)

    grouped: Dict[Tuple[str, str], List[Project]] = defaultdict(list)
    for p in projects:
        grouped[(p.state, p.district)].append(p)

    regions: List[RegionalComparisonItem] = []
    for (st, dist), group in grouped.items():
        cnt = len(group)
        avg_prog = _q2(sum((Decimal(p.reported_progress or 0) for p in group), Decimal("0")) / Decimal(cnt))
        utils = [
            cost_map[p.id].expenditure_utilization_pct
            for p in group
            if cost_map[p.id].expenditure_utilization_pct is not None
        ]
        avg_util = _q2(sum(utils) / Decimal(len(utils))) if utils else None
        delayed_cnt = sum(
            1
            for p in group
            if pulse_map[p.id].timeline_condition in ("DELAYED", "SEVERELY_DELAYED", "OVERDUE", "DEADLINE_APPROACHING")
        )
        overrun_cnt = sum(1 for p in group if cost_map[p.id].expenditure_amount > cost_map[p.id].sanctioned_amount)
        tot_sanc = _q2(sum((Decimal(p.sanctioned_amount or 0) for p in group), Decimal("0")))
        tot_exp = _q2(sum((Decimal(p.expenditure_amount or 0) for p in group), Decimal("0")))

        regions.append(
            RegionalComparisonItem(
                state=st,
                district=dist,
                project_count=cnt,
                avg_reported_progress=avg_prog,
                avg_budget_utilization_pct=avg_util,
                delayed_share_pct=_q2((Decimal(delayed_cnt) / Decimal(cnt)) * Decimal("100")),
                overrun_share_pct=_q2((Decimal(overrun_cnt) / Decimal(cnt)) * Decimal("100")),
                total_sanctioned=tot_sanc,
                total_expenditure=tot_exp,
            )
        )

    regions.sort(key=lambda r: (-r.project_count, r.district))
    comparison_status: AnalysisStatus = "AVAILABLE" if len(regions) >= 2 else "INSUFFICIENT_DATA"
    findings: List[GeoTemporalFinding] = []

    if comparison_status == "INSUFFICIENT_DATA":
        findings.append(
            GeoTemporalFinding(
                finding_id="GEO-COMP-INSUFFICIENT",
                classification="INSUFFICIENT_DATA",
                severity="INSUFFICIENT_DATA",
                supporting_project_codes=[p.project_code for p in projects][:20],
                methodology="Cross-district progress, utilization, and delay share comparison.",
                explanation=(
                    f"Only {len(regions)} district(s) present; at least 2 districts are required "
                    "for cross-regional comparison."
                ),
                data_limitations=["Regional correlation cannot be evaluated with fewer than two districts."],
            )
        )
    else:
        max_prog_reg = max(regions, key=lambda r: r.avg_reported_progress)
        min_prog_reg = min(regions, key=lambda r: r.avg_reported_progress)
        gap = _q2(max_prog_reg.avg_reported_progress - min_prog_reg.avg_reported_progress)
        if gap >= Decimal("20.00"):
            findings.append(
                GeoTemporalFinding(
                    finding_id="GEO-COMP-PROGRESS-GAP",
                    classification="REGIONAL_PROGRESS_DISPARITY",
                    severity="MEDIUM",
                    supporting_project_codes=[
                        p.project_code for p in projects if p.district in (max_prog_reg.district, min_prog_reg.district)
                    ][:20],
                    methodology="Comparison of district mean reported progress across active portfolios.",
                    explanation=(
                        f"Mean reported progress varies by {gap} percentage points between "
                        f"'{max_prog_reg.district}' ({max_prog_reg.avg_reported_progress}%) and "
                        f"'{min_prog_reg.district}' ({min_prog_reg.avg_reported_progress}%)."
                    ),
                    data_limitations=[
                        "Observed regional differences indicate statistical correlation, not causation; "
                        "project mix, sanction timing, and terrain differences may account for variance."
                    ],
                )
            )

    return RegionalComparisonResponse(
        total_regions=len(regions),
        comparison_status=comparison_status,
        regions=regions,
        correlation_note=(
            "Regional metrics summarize statistical associations between location, progress, "
            "and expenditure utilization. Correlation does not establish causation."
        ),
        findings=findings,
        analysis_disclaimer=GEOTEMPORAL_DISCLAIMER,
        evaluated_at=now,
    )


def get_project_geotemporal(
    db: Session,
    *,
    project_id: int,
    current_user: Optional[User] = None,
    radius_meters: float = 2000.0,
    limit: int = 25,
    reference_date: Optional[date] = None,
) -> ProjectGeoTemporalResponse:
    """Project-level GeoTemporal proximity, temporal overlap, and district context analysis."""
    now = datetime.now(timezone.utc)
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

    pulse = project_pulse_service.analyze_project(project, reference_date=reference_date)
    peers_map = geotemporal_repository.fetch_category_peers_map(db, [project])
    cost = fair_cost_service.analyze_project(
        project, category_peers=peers_map[project.project_category.strip().lower()]
    )

    district_projects = geotemporal_repository.fetch_active_projects(
        db, state=project.state, district=project.district, limit=200
    )
    district_cnt = len(district_projects)
    district_avg_prog = (
        _q2(
            sum((Decimal(p.reported_progress or 0) for p in district_projects), Decimal("0"))
            / Decimal(district_cnt)
        )
        if district_cnt > 0
        else None
    )
    dist_utils = [
        (Decimal(p.expenditure_amount or 0) / Decimal(p.sanctioned_amount)) * Decimal("100")
        for p in district_projects
        if Decimal(p.sanctioned_amount or 0) > 0
    ]
    district_avg_util = _q2(sum(dist_utils) / Decimal(len(dist_utils))) if dist_utils else None

    has_coords = _has_coords(project)
    nearby_items: List[NearbyProjectItem] = []
    findings: List[GeoTemporalFinding] = []
    limitations: List[str] = []
    recommendations: List[str] = []

    if not has_coords:
        limitations.append("Project lacks WGS84 latitude/longitude; PostGIS proximity search skipped.")
        findings.append(
            GeoTemporalFinding(
                finding_id=f"GEO-PROJ-{project.project_code}-NO-COORDS",
                classification="INSUFFICIENT_DATA",
                severity="INSUFFICIENT_DATA",
                supporting_project_codes=[project.project_code],
                methodology="PostGIS ST_DWithin proximity search on geography(Point, 4326).",
                explanation=f"Project {project.project_code} has NULL coordinates; spatial proximity cannot be computed.",
                data_limitations=limitations,
            )
        )
        recommendations.append("Record verified WGS84 latitude and longitude for this project to enable PostGIS proximity analysis.")
    else:
        neighbor_pairs = geotemporal_repository.fetch_nearby_project_distances(
            db, project_id=project.id, radius_meters=radius_meters, limit=limit
        )
        for nbr_id, dist_m in neighbor_pairs:
            nbr = project_repository.get_by_id(db, nbr_id)
            if nbr is None:
                continue
            if current_user is not None and not can_official_access_project(
                nbr, current_user, enforce_unscoped_ownership=False
            ):
                continue
            time_gap: Optional[int] = None
            if project.start_date is not None and nbr.start_date is not None:
                time_gap = abs((project.start_date - nbr.start_date).days)
            same_cat = project.project_category.strip().lower() == nbr.project_category.strip().lower()
            nearby_items.append(
                NearbyProjectItem(
                    project_id=nbr.id,
                    project_code=nbr.project_code,
                    project_name=nbr.project_name,
                    project_category=nbr.project_category,
                    district=nbr.district,
                    state=nbr.state,
                    distance_meters=_q2(Decimal(str(dist_m))),
                    start_date=nbr.start_date,
                    expected_completion_date=nbr.expected_completion_date,
                    time_gap_days=time_gap,
                    sanctioned_amount=_q2(Decimal(nbr.sanctioned_amount)),
                    reported_progress=_q2(Decimal(nbr.reported_progress)),
                    progress_difference_pct=_q2(Decimal(project.reported_progress) - Decimal(nbr.reported_progress)),
                    budget_difference=_q2(Decimal(project.sanctioned_amount) - Decimal(nbr.sanctioned_amount)),
                    same_category=same_cat,
                )
            )

        same_cat_close = [
            n for n in nearby_items if n.same_category and n.distance_meters <= Decimal("500.00")
        ]
        if same_cat_close:
            closest = same_cat_close[0]
            temporal_close = closest.time_gap_days is not None and closest.time_gap_days <= 365
            findings.append(
                GeoTemporalFinding(
                    finding_id=f"GEO-PROJ-{project.project_code}-PROXIMITY",
                    classification="SAME_CATEGORY_CLOSE_PROXIMITY",
                    severity="HIGH" if temporal_close else "MEDIUM",
                    supporting_project_codes=[project.project_code] + [n.project_code for n in same_cat_close],
                    methodology="PostGIS ST_DWithin / ST_Distance on WGS84 geography(Point, 4326) + start_date delta.",
                    explanation=(
                        f"{len(same_cat_close)} active same-category project(s) found within 500m of "
                        f"{project.project_code} (closest: {closest.project_code} at {closest.distance_meters}m"
                        + (f", start_date gap {closest.time_gap_days}d" if closest.time_gap_days is not None else "")
                        + ")."
                    ),
                    data_limitations=[
                        "Point proximity indicates potential spatial overlap requiring scope/BOQ verification, not confirmed duplication."
                    ],
                )
            )
            recommendations.append(
                f"Compare sanctioned work boundaries and BOQ scopes between {project.project_code} and nearby same-category project(s)."
            )

        perf_outliers = [n for n in nearby_items if abs(n.progress_difference_pct) >= Decimal("35.00")]
        if perf_outliers:
            findings.append(
                GeoTemporalFinding(
                    finding_id=f"GEO-PROJ-{project.project_code}-PERF-GAP",
                    classification="NEARBY_PROGRESS_DISPARITY",
                    severity="MEDIUM",
                    supporting_project_codes=[project.project_code] + [n.project_code for n in perf_outliers[:5]],
                    methodology="Comparison of reported_progress across PostGIS-matched nearby projects.",
                    explanation=(
                        f"{len(perf_outliers)} nearby project(s) within {radius_meters}m show >=35% "
                        f"reported progress difference relative to {project.project_code}."
                    ),
                    data_limitations=["Differences in start dates or work complexity may explain progress spread."],
                )
            )
            recommendations.append("Review local execution conditions across nearby projects to identify shared contractor or site bottlenecks.")

    if not recommendations:
        recommendations.append("Continue routine geospatial and schedule monitoring.")
    if not limitations:
        limitations.append("Spatial analysis uses project point coordinates (WGS84 SRID 4326) without cadastral parcel polygons.")

    same_cat_count = sum(1 for n in nearby_items if n.same_category)
    explanation = (
        f"Project {project.project_code} ({project.district}, {project.state}) has "
        + (
            f"{len(nearby_items)} active project(s) within {radius_meters}m ({same_cat_count} in the same category). "
            if has_coords
            else "no recorded WGS84 coordinates. "
        )
        + f"District portfolio contains {district_cnt} active project(s) "
        + (f"(mean progress {district_avg_prog}%)." if district_avg_prog is not None else ".")
    )

    return ProjectGeoTemporalResponse(
        project_id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        project_category=project.project_category,
        district=project.district,
        state=project.state,
        latitude=Decimal(project.latitude) if project.latitude is not None else None,
        longitude=Decimal(project.longitude) if project.longitude is not None else None,
        has_coordinates=has_coords,
        search_radius_meters=radius_meters,
        nearby_project_count=len(nearby_items),
        same_category_nearby_count=same_cat_count,
        nearby_projects=nearby_items,
        district_project_count=district_cnt,
        district_avg_progress=district_avg_prog,
        district_avg_utilization_pct=district_avg_util,
        pulse_timeline_condition=pulse.timeline_condition,
        cost_risk_classification=cost.risk_classification,
        findings=findings,
        explanation=explanation,
        recommended_actions=recommendations,
        data_limitations=limitations,
        analysis_disclaimer=GEOTEMPORAL_DISCLAIMER,
        evaluated_at=now,
    )


def get_summary(
    db: Session,
    *,
    current_user: Optional[User] = None,
    eps_meters: float = 2000.0,
    min_points: int = 2,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    reference_date: Optional[date] = None,
) -> GeoTemporalSummaryResponse:
    """Combined GeoTemporal AI summary across distribution, clusters, risks, and temporal trends."""
    dist = get_distribution(
        db, current_user=current_user, state=state, district=district, category=category
    )
    clusters = get_spatial_clusters(
        db,
        current_user=current_user,
        eps_meters=eps_meters,
        min_points=min_points,
        state=state,
        district=district,
        category=category,
        reference_date=reference_date,
    )
    risks = get_spatial_risks(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        reference_date=reference_date,
    )
    trends = get_temporal_trends(
        db,
        current_user=current_user,
        state=state,
        district=district,
        category=category,
        reference_date=reference_date,
    )

    combined_findings = (risks.findings + clusters.findings + trends.findings + dist.findings)[:10]
    return GeoTemporalSummaryResponse(
        total_projects=dist.total_projects,
        geocoded_projects=dist.geocoded_projects,
        coordinate_completeness_pct=dist.coordinate_completeness_pct,
        total_states=len(dist.by_state),
        total_districts=len(dist.by_district),
        cluster_count=len(clusters.clusters),
        clustered_projects=clusters.clustered_project_count,
        isolated_projects=clusters.isolated_project_count,
        elevated_risk_regions_count=sum(
            1 for r in risks.regions if r.investigation_priority in ("ELEVATED", "HIGH")
        ),
        delayed_or_overdue_projects=trends.delayed_or_overdue_count,
        top_findings=combined_findings,
        analysis_disclaimer=GEOTEMPORAL_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )
