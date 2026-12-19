"""Deterministic TerraVerify AI geographical & terrain verification engine."""

from datetime import datetime, timezone
import hashlib
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.user import User
from app.repositories import terra_verify_repository
from app.schemas.terra_verify import (
    DatasetProvenanceResponse,
    LocationConsistencyItem,
    LocationConsistencyListResponse,
    PersistedDataSourceResponse,
    ProjectTerraVerifyResponse,
    PublicLocationSummaryResponse,
    TERRA_VERIFY_DISCLAIMER,
    TerraDataSourcesResponse,
    TerraFindingsListResponse,
    TerrainAnalysisListResponse,
    TerrainAssessmentItem,
    TerrainSuitabilityStatus,
    TerraVerifyFinding,
    TerraVerifySummaryResponse,
)
from app.services import evidence_service, terrain_provider

# Documented spatial verification thresholds
DEFAULT_DUPLICATE_RADIUS_METERS = 50.0
DEFAULT_CONCENTRATION_RADIUS_METERS = 250.0
CONCENTRATION_MIN_PROJECTS = 3

# Broad coarse WGS84 envelope for India (NOT an authoritative administrative boundary polygon)
INDIA_COARSE_LAT_MIN = 6.0
INDIA_COARSE_LAT_MAX = 37.5
INDIA_COARSE_LNG_MIN = 68.0
INDIA_COARSE_LNG_MAX = 97.5

KNOWN_INDIAN_STATES_LOWER = {
    "andhra pradesh", "arunachal pradesh", "assam", "bihar", "chhattisgarh",
    "goa", "gujarat", "haryana", "himachal pradesh", "jharkhand", "karnataka",
    "kerala", "madhya pradesh", "maharashtra", "manipur", "meghalaya", "mizoram",
    "nagaland", "odisha", "punjab", "rajasthan", "sikkim", "tamil nadu",
    "telangana", "tripura", "uttar pradesh", "uttarakhand", "west bengal",
    "delhi", "nct of delhi", "jammu and kashmir", "ladakh", "chandigarh",
    "puducherry", "lakshadweep", "andaman and nicobar islands",
    "dadra and nagar haveli and daman and diu",
}


def _finding_id(seed: str) -> str:
    return f"TVF-{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:10].upper()}"


def _thresholds_dict(
    dup_radius: float = DEFAULT_DUPLICATE_RADIUS_METERS,
    conc_radius: float = DEFAULT_CONCENTRATION_RADIUS_METERS,
) -> Dict[str, Any]:
    return {
        "duplicate_location_radius_meters": dup_radius,
        "location_concentration_radius_meters": conc_radius,
        "location_concentration_min_projects": CONCENTRATION_MIN_PROJECTS,
        "road_slope_review_threshold_degrees": 15.0,
        "water_slope_review_threshold_degrees": 12.0,
        "building_slope_review_threshold_degrees": 10.0,
        "general_slope_review_threshold_degrees": 20.0,
    }


def _to_provenance_response(
    info: Optional[terrain_provider.DatasetProvenanceInfo],
) -> Optional[DatasetProvenanceResponse]:
    if info is None:
        return None
    return DatasetProvenanceResponse(
        provider_name=info.provider_name,
        dataset_identifier=info.dataset_identifier,
        data_category=info.data_category,
        spatial_resolution=info.spatial_resolution,
        coordinate_reference_system=info.coordinate_reference_system,
        retrieved_at=info.retrieved_at,
        coverage=info.coverage,
        source_reliability=info.source_reliability,
        available=info.available,
        notes=info.notes,
    )


def _check_coordinate_plausibility(
    lat: float, lng: float, state: str
) -> Tuple[bool, Optional[str]]:
    """Verify basic WGS84 validity and coarse geographic plausibility without fabricating boundaries."""
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        return False, f"Coordinates ({lat}, {lng}) fall outside valid WGS84 bounds."
    if abs(lat) < 0.0001 and abs(lng) < 0.0001:
        return False, "Coordinates (0, 0) correspond to Null Island (default/placeholder GPS coordinate)."
    state_norm = (state or "").strip().lower()
    if state_norm in KNOWN_INDIAN_STATES_LOWER:
        if not (
            INDIA_COARSE_LAT_MIN <= lat <= INDIA_COARSE_LAT_MAX
            and INDIA_COARSE_LNG_MIN <= lng <= INDIA_COARSE_LNG_MAX
        ):
            return (
                False,
                f"Coordinates ({lat}, {lng}) fall outside India's broad WGS84 bounding envelope "
                f"despite reported state '{state}'. (Coarse envelope check; not an authoritative boundary polygon.)",
            )
    return True, None


def _assess_terrain_for_project(
    project: Project,
    provider: terrain_provider.TerrainDataProvider,
) -> Tuple[TerrainAssessmentItem, List[TerraVerifyFinding]]:
    findings: List[TerraVerifyFinding] = []
    if project.latitude is None or project.longitude is None:
        return (
            TerrainAssessmentItem(
                project_id=project.id,
                project_code=project.project_code,
                project_name=project.project_name,
                project_category=project.project_category,
                latitude=None,
                longitude=None,
                terrain_data_status="NO_COORDINATES",
                suitability_status="NOT_ASSESSED",
                suitability_explanation=(
                    "Terrain suitability cannot be evaluated because project WGS84 coordinates are missing."
                ),
                provenance=None,
                disclaimer=TERRA_VERIFY_DISCLAIMER,
            ),
            findings,
        )

    lat = float(project.latitude)
    lng = float(project.longitude)
    sample = terrain_provider.safe_get_terrain_sample(provider, lat, lng)
    prov_resp = _to_provenance_response(sample.provenance)

    if sample.status == "PROVIDER_ERROR":
        findings.append(
            TerraVerifyFinding(
                finding_id=_finding_id(f"TERRAIN_ERR|{project.id}"),
                finding_type="LOCATION_REQUIRES_VERIFICATION",
                severity="INFO",
                title=f"Terrain Provider Unavailable for {project.project_code}",
                project_ids=[project.id],
                supporting_observations={"provider_status": sample.status},
                methodology="Invokes configured TerrainDataProvider with safe fallback error handling.",
                explanation=sample.message,
                data_provenance=prov_resp,
                recommended_actions=[
                    "Verify external DEM dataset availability or perform manual topographic review."
                ],
            )
        )
        return (
            TerrainAssessmentItem(
                project_id=project.id,
                project_code=project.project_code,
                project_name=project.project_name,
                project_category=project.project_category,
                latitude=lat,
                longitude=lng,
                terrain_data_status="PROVIDER_ERROR",
                suitability_status="INSUFFICIENT_TERRAIN_DATA",
                suitability_explanation=sample.message,
                provenance=prov_resp,
                disclaimer=TERRA_VERIFY_DISCLAIMER,
            ),
            findings,
        )

    if not sample.available or (sample.elevation_meters is None and sample.slope_degrees is None):
        return (
            TerrainAssessmentItem(
                project_id=project.id,
                project_code=project.project_code,
                project_name=project.project_name,
                project_category=project.project_category,
                latitude=lat,
                longitude=lng,
                terrain_data_status="INSUFFICIENT_TERRAIN_DATA",
                suitability_status="INSUFFICIENT_TERRAIN_DATA",
                suitability_explanation=sample.message,
                provenance=prov_resp,
                disclaimer=TERRA_VERIFY_DISCLAIMER,
            ),
            findings,
        )

    # Sanity-check terrain values returned by external provider
    if (
        (sample.elevation_meters is not None and not (-500.0 <= sample.elevation_meters <= 9000.0))
        or (sample.slope_degrees is not None and not (0.0 <= sample.slope_degrees <= 90.0))
    ):
        findings.append(
            TerraVerifyFinding(
                finding_id=_finding_id(f"TERRAIN_INCONSISTENCY|{project.id}"),
                finding_type="TERRAIN_DATA_INCONSISTENCY",
                severity="MEDIUM",
                title=f"Out-of-Range Terrain Measurement for {project.project_code}",
                project_ids=[project.id],
                supporting_observations={
                    "elevation_meters": sample.elevation_meters,
                    "slope_degrees": sample.slope_degrees,
                },
                methodology="Validates external DEM outputs against physical Earth elevation (-500m..9000m) and slope (0..90 deg).",
                explanation=(
                    "External terrain provider returned physically implausible elevation or slope values. "
                    "Suitability is not assessed on anomalous terrain inputs."
                ),
                data_provenance=prov_resp,
                recommended_actions=["Inspect DEM tile integrity and re-verify site elevation via field survey."],
            )
        )
        return (
            TerrainAssessmentItem(
                project_id=project.id,
                project_code=project.project_code,
                project_name=project.project_name,
                project_category=project.project_category,
                latitude=lat,
                longitude=lng,
                terrain_data_status="AVAILABLE",
                elevation_meters=sample.elevation_meters,
                slope_degrees=sample.slope_degrees,
                elevation_variation_meters=sample.elevation_variation_meters,
                accessibility_indicator=sample.accessibility_indicator,
                suitability_status="NOT_ASSESSED",
                suitability_explanation="Terrain metrics failed physical range validation; manual topographic verification required.",
                provenance=prov_resp,
                disclaimer=TERRA_VERIFY_DISCLAIMER,
            ),
            findings,
        )

    # Category-specific preliminary terrain suitability rules (never engineering certification)
    cat = (project.project_category or "").strip().lower()
    slope = sample.slope_degrees
    elev_var = sample.elevation_variation_meters

    suitability: TerrainSuitabilityStatus = "PRELIMINARY_FAVORABLE"
    explanation = (
        f"Preliminary DEM metrics (elevation {sample.elevation_meters}m, slope {slope}°) fall within "
        "baseline screening ranges for this category. Professional engineering & environmental review remains mandatory."
    )

    if any(k in cat for k in ("road", "highway", "transport", "bridge")):
        if slope is not None and slope > 15.0:
            suitability = "SUITABILITY_REQUIRES_EXPERT_REVIEW"
            explanation = (
                f"Road/transport site exhibits slope of {slope}° (> 15° screening threshold). "
                "Requires civil/geotechnical slope-stability, retaining-wall, and drainage engineering assessment."
            )
    elif any(k in cat for k in ("water", "drain", "sanitation", "irrigation", "canal")):
        if (slope is not None and slope > 12.0) or (elev_var is not None and elev_var > 40.0):
            suitability = "SUITABILITY_REQUIRES_EXPERT_REVIEW"
            explanation = (
                f"Water/drainage site exhibits elevated slope ({slope}°) or elevation variation ({elev_var}m). "
                "Requires hydrological and hydraulic engineering verification."
            )
    elif any(k in cat for k in ("school", "health", "hospital", "building", "community", "housing", "education")):
        if slope is not None and slope > 10.0:
            suitability = "SUITABILITY_REQUIRES_EXPERT_REVIEW"
            explanation = (
                f"Building/facility site exhibits slope of {slope}° (> 10° screening threshold). "
                "Requires structural foundation, grading, and geotechnical review."
            )
    elif slope is not None and slope > 20.0:
        suitability = "SUITABILITY_REQUIRES_EXPERT_REVIEW"
        explanation = (
            f"Site exhibits steep terrain slope ({slope}° > 20° general screening threshold). "
            "Requires expert site engineering review."
        )

    if suitability == "SUITABILITY_REQUIRES_EXPERT_REVIEW":
        findings.append(
            TerraVerifyFinding(
                finding_id=_finding_id(f"TERRAIN_REVIEW|{project.id}"),
                finding_type="LOCATION_REQUIRES_VERIFICATION",
                severity="MEDIUM",
                title=f"Terrain Characteristics Warrant Expert Review ({project.project_code})",
                project_ids=[project.id],
                supporting_observations={
                    "category": project.project_category,
                    "elevation_meters": sample.elevation_meters,
                    "slope_degrees": sample.slope_degrees,
                    "elevation_variation_meters": sample.elevation_variation_meters,
                },
                methodology="Applies transparent category-specific preliminary slope/relief screening thresholds to external DEM data.",
                explanation=explanation,
                data_provenance=prov_resp,
                recommended_actions=[
                    "Obtain formal geotechnical and engineering feasibility sign-off from qualified field engineers."
                ],
            )
        )

    return (
        TerrainAssessmentItem(
            project_id=project.id,
            project_code=project.project_code,
            project_name=project.project_name,
            project_category=project.project_category,
            latitude=lat,
            longitude=lng,
            terrain_data_status="AVAILABLE",
            elevation_meters=sample.elevation_meters,
            slope_degrees=sample.slope_degrees,
            elevation_variation_meters=sample.elevation_variation_meters,
            accessibility_indicator=sample.accessibility_indicator,
            suitability_status=suitability,
            suitability_explanation=explanation,
            provenance=prov_resp,
            disclaimer=TERRA_VERIFY_DISCLAIMER,
        ),
        findings,
    )


def _evaluate_portfolio(
    db: Session,
    projects: List[Project],
    *,
    duplicate_radius_meters: float = DEFAULT_DUPLICATE_RADIUS_METERS,
    concentration_radius_meters: float = DEFAULT_CONCENTRATION_RADIUS_METERS,
) -> Dict[str, Any]:
    provider = terrain_provider.get_terrain_provider()
    provider_sources = [
        _to_provenance_response(src)
        for src in provider.list_provenance()
    ]
    data_sources = [s for s in provider_sources if s is not None]
    terrain_available = any(s.data_category == "DEM" and s.available for s in data_sources)
    boundary_available = any(s.data_category == "ADMIN_BOUNDARY" and s.available for s in data_sources)

    project_by_id = {p.id: p for p in projects}
    geocoded_ids = [p.id for p in projects if p.latitude is not None and p.longitude is not None]

    # Single PostGIS ST_DWithin query at max radius, partitioned cleanly by distance
    max_radius = max(duplicate_radius_meters, concentration_radius_meters)
    near_adj = terra_verify_repository.fetch_spatial_neighbors_within(
        db, project_ids=geocoded_ids, radius_meters=max_radius
    )

    consistency_items: List[LocationConsistencyItem] = []
    terrain_items: List[TerrainAssessmentItem] = []
    findings: List[TerraVerifyFinding] = []
    per_project_findings: Dict[int, List[TerraVerifyFinding]] = {p.id: [] for p in projects}
    per_project_neighbors: Dict[int, List[Dict[str, Any]]] = {p.id: [] for p in projects}

    if len(projects) == 0:
        findings.append(
            TerraVerifyFinding(
                finding_id=_finding_id("NO_PROJECTS_GEO"),
                finding_type="INSUFFICIENT_GEOGRAPHICAL_DATA",
                severity="INFO",
                title="No Active Projects Available for TerraVerify Analysis",
                project_ids=[],
                supporting_observations={"total_projects": 0},
                methodology="Checks active project records in PostgreSQL before executing PostGIS spatial checks.",
                explanation="No active projects exist in authorized scope.",
                recommended_actions=["Register project records with verified WGS84 coordinates."],
            )
        )

    seen_dup_pairs: set[Tuple[int, int]] = set()
    dup_project_ids: set[int] = set()
    conc_project_ids: set[int] = set()
    implausible_count = 0

    for p in projects:
        has_coords = p.latitude is not None and p.longitude is not None
        lat = float(p.latitude) if p.latitude is not None else None
        lng = float(p.longitude) if p.longitude is not None else None
        notes: List[str] = []

        if not has_coords:
            notes.append("Project lacks WGS84 latitude/longitude coordinates.")
            f_missing = TerraVerifyFinding(
                finding_id=_finding_id(f"MISSING_COORDS|{p.id}"),
                finding_type="INSUFFICIENT_GEOGRAPHICAL_DATA",
                severity="LOW",
                title=f"Missing WGS84 Coordinates ({p.project_code})",
                project_ids=[p.id],
                supporting_observations={"state": p.state, "district": p.district},
                methodology="Checks for non-NULL WGS84 latitude and longitude on active project records.",
                explanation=(
                    f"Project {p.project_code} has no geographic coordinates; PostGIS spatial proximity, "
                    "boundary, and terrain checks cannot be performed."
                ),
                recommended_actions=["Capture field-verified GPS coordinates for the project site."],
            )
            findings.append(f_missing)
            per_project_findings[p.id].append(f_missing)

            t_item, t_findings = _assess_terrain_for_project(p, provider)
            terrain_items.append(t_item)
            for tf in t_findings:
                findings.append(tf)
                per_project_findings[p.id].append(tf)

            consistency_items.append(
                LocationConsistencyItem(
                    project_id=p.id,
                    project_code=p.project_code,
                    project_name=p.project_name,
                    state=p.state,
                    district=p.district,
                    city=p.city,
                    latitude=None,
                    longitude=None,
                    has_coordinates=False,
                    coordinates_valid_wgs84=False,
                    coordinates_plausible=None,
                    boundary_verification_status="INSUFFICIENT_GEOGRAPHICAL_DATA",
                    near_duplicate_count=0,
                    concentration_nearby_count=0,
                    consistency_status="INSUFFICIENT_GEOGRAPHICAL_DATA",
                    notes=notes,
                )
            )
            continue

        assert lat is not None and lng is not None
        valid_wgs84 = -90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0
        plausible, plausibility_msg = _check_coordinate_plausibility(lat, lng, p.state)

        if not plausible:
            implausible_count += 1
            notes.append(plausibility_msg or "Coordinates appear geographically implausible.")
            f_imp = TerraVerifyFinding(
                finding_id=_finding_id(f"IMPLAUSIBLE|{p.id}"),
                finding_type="GEOGRAPHICALLY_IMPLAUSIBLE_COORDINATES",
                severity="HIGH",
                title=f"Implausible Coordinates Detected ({p.project_code})",
                project_ids=[p.id],
                supporting_observations={
                    "latitude": lat,
                    "longitude": lng,
                    "reported_state": p.state,
                    "reported_district": p.district,
                },
                methodology=(
                    "Checks WGS84 coordinate validity, Null Island (0,0) detection, and broad regional "
                    "bounding envelope plausibility without claiming authoritative boundary containment."
                ),
                explanation=plausibility_msg or "Coordinates fail basic plausibility verification.",
                recommended_actions=[
                    "Verify latitude/longitude entry for transposition, sign errors, or placeholder GPS values."
                ],
            )
            findings.append(f_imp)
            per_project_findings[p.id].append(f_imp)

        # Boundary provider check (optional authoritative polygons; never fabricated)
        bnd_res = terrain_provider.safe_check_admin_boundary(
            provider, lat, lng, p.state, p.district
        )
        bnd_prov = _to_provenance_response(bnd_res.provenance)
        if bnd_res.status == "MISMATCH":
            notes.append(bnd_res.message)
            f_bnd = TerraVerifyFinding(
                finding_id=_finding_id(f"BOUNDARY_MISMATCH|{p.id}"),
                finding_type="PROJECT_LOCATION_METADATA_INCONSISTENCY",
                severity="HIGH",
                title=f"Administrative Boundary Mismatch ({p.project_code})",
                project_ids=[p.id],
                supporting_observations={
                    "reported_state": p.state,
                    "reported_district": p.district,
                    "matched_state": bnd_res.matched_state,
                    "matched_district": bnd_res.matched_district,
                },
                methodology="Evaluates project point against authoritative administrative boundary polygons via configured provider.",
                explanation=bnd_res.message,
                data_provenance=bnd_prov,
                recommended_actions=[
                    "Confirm whether project GPS coordinates or reported district/state metadata require correction."
                ],
            )
            findings.append(f_bnd)
            per_project_findings[p.id].append(f_bnd)
        elif not bnd_res.available:
            notes.append(bnd_res.message)

        # PostGIS nearby checks
        all_near = near_adj.get(p.id, [])
        dup_neighbors = [(nid, dist) for nid, dist in all_near if dist <= duplicate_radius_meters]
        conc_neighbors = [(nid, dist) for nid, dist in all_near if dist <= concentration_radius_meters]

        for nid, dist in all_near:
            peer = project_by_id.get(nid)
            if peer:
                per_project_neighbors[p.id].append(
                    {
                        "project_id": peer.id,
                        "project_code": peer.project_code,
                        "project_name": peer.project_name,
                        "district": peer.district,
                        "state": peer.state,
                        "distance_meters": round(dist, 2),
                        "is_near_duplicate": dist <= duplicate_radius_meters,
                    }
                )

        # Pairwise duplicate & metadata mismatch findings
        for nid, dist in dup_neighbors:
            dup_project_ids.add(p.id)
            dup_project_ids.add(nid)
            pair = (min(p.id, nid), max(p.id, nid))
            if pair in seen_dup_pairs:
                continue
            seen_dup_pairs.add(pair)
            pa, pb = project_by_id[pair[0]], project_by_id[pair[1]]

            f_dup = TerraVerifyFinding(
                finding_id=_finding_id(f"DUP_LOC|{pa.id}|{pb.id}"),
                finding_type="DUPLICATE_OR_NEAR_DUPLICATE_PROJECT_LOCATION",
                severity="HIGH" if dist <= 15.0 else "MEDIUM",
                title=f"Near-Duplicate Coordinates: {pa.project_code} & {pb.project_code}",
                project_ids=[pa.id, pb.id],
                supporting_observations={
                    "distance_meters": round(dist, 2),
                    "threshold_meters": duplicate_radius_meters,
                    "project_codes": [pa.project_code, pb.project_code],
                },
                methodology=(
                    f"PostGIS WGS84 geography(Point, 4326) ST_DWithin / ST_Distance <= {duplicate_radius_meters}m."
                ),
                explanation=(
                    f"Projects {pa.project_code} and {pb.project_code} are recorded {round(dist, 2)}m apart. "
                    "Co-located coordinates may reflect multi-phase works at one facility or require coordinate precision review."
                ),
                recommended_actions=[
                    "Verify whether both projects occupy the same facility intentionally or reflect duplicated geotags."
                ],
            )
            findings.append(f_dup)
            per_project_findings[pa.id].append(f_dup)
            per_project_findings[pb.id].append(f_dup)

            if (
                pa.district.strip().lower() != pb.district.strip().lower()
                or pa.state.strip().lower() != pb.state.strip().lower()
            ):
                f_meta = TerraVerifyFinding(
                    finding_id=_finding_id(f"META_CONFLICT|{pa.id}|{pb.id}"),
                    finding_type="PROJECT_LOCATION_METADATA_INCONSISTENCY",
                    severity="HIGH",
                    title=f"Conflicting District/State at Co-Located Coordinates ({pa.project_code} & {pb.project_code})",
                    project_ids=[pa.id, pb.id],
                    supporting_observations={
                        "distance_meters": round(dist, 2),
                        "project_a_region": f"{pa.district}, {pa.state}",
                        "project_b_region": f"{pb.district}, {pb.state}",
                    },
                    methodology=(
                        f"Detects projects within {duplicate_radius_meters}m (PostGIS ST_DWithin) whose "
                        "reported state or district strings disagree."
                    ),
                    explanation=(
                        f"{pa.project_code} ({pa.district}, {pa.state}) and {pb.project_code} ({pb.district}, {pb.state}) "
                        f"are {round(dist, 2)}m apart yet list different administrative regions."
                    ),
                    recommended_actions=[
                        "Audit reported state/district metadata and GPS capture records for both projects."
                    ],
                )
                findings.append(f_meta)
                per_project_findings[pa.id].append(f_meta)
                per_project_findings[pb.id].append(f_meta)

        # High local concentration (>= CONCENTRATION_MIN_PROJECTS including self within radius)
        if len(conc_neighbors) + 1 >= CONCENTRATION_MIN_PROJECTS:
            conc_project_ids.add(p.id)
            cluster_ids = sorted([p.id] + [nid for nid, _ in conc_neighbors])
            notes.append(
                f"{len(cluster_ids)} projects concentrated within {concentration_radius_meters}m radius."
            )
            f_conc_id = _finding_id(f"CONC|{'-'.join(map(str, cluster_ids))}")
            if not any(existing.finding_id == f_conc_id for existing in findings):
                f_conc = TerraVerifyFinding(
                    finding_id=f_conc_id,
                    finding_type="UNUSUAL_PROJECT_LOCATION_CONCENTRATION",
                    severity="MEDIUM",
                    title=f"High Local Project Concentration ({len(cluster_ids)} Projects Within {int(concentration_radius_meters)}m)",
                    project_ids=cluster_ids,
                    supporting_observations={
                        "project_count": len(cluster_ids),
                        "radius_meters": concentration_radius_meters,
                        "min_threshold": CONCENTRATION_MIN_PROJECTS,
                    },
                    methodology=(
                        f"PostGIS ST_DWithin detects >= {CONCENTRATION_MIN_PROJECTS} active projects within "
                        f"{concentration_radius_meters}m WGS84 geodesic radius."
                    ),
                    explanation=(
                        f"{len(cluster_ids)} active projects are located within {concentration_radius_meters}m of one another. "
                        "Urban hubs or campus developments can legitimately cluster projects; verify non-overlapping scopes."
                    ),
                    recommended_actions=[
                        "Cross-check site plans and ward maps to confirm distinct physical deliverables."
                    ],
                )
                findings.append(f_conc)
                for cid in cluster_ids:
                    if cid in per_project_findings:
                        per_project_findings[cid].append(f_conc)

        # Terrain assessment
        t_item, t_findings = _assess_terrain_for_project(p, provider)
        terrain_items.append(t_item)
        for tf in t_findings:
            findings.append(tf)
            per_project_findings[p.id].append(tf)

        # Derive project-level location consistency status
        if not plausible or bnd_res.status == "MISMATCH":
            c_status = "POTENTIAL_INCONSISTENCY"
        elif len(dup_neighbors) > 0 or len(conc_neighbors) + 1 >= CONCENTRATION_MIN_PROJECTS:
            c_status = "REQUIRES_VERIFICATION"
        else:
            c_status = "CONSISTENT_BASIC_CHECKS"

        consistency_items.append(
            LocationConsistencyItem(
                project_id=p.id,
                project_code=p.project_code,
                project_name=p.project_name,
                state=p.state,
                district=p.district,
                city=p.city,
                latitude=lat,
                longitude=lng,
                has_coordinates=True,
                coordinates_valid_wgs84=valid_wgs84,
                coordinates_plausible=plausible,
                boundary_verification_status=bnd_res.status,
                near_duplicate_count=len(dup_neighbors),
                concentration_nearby_count=len(conc_neighbors),
                consistency_status=c_status,  # type: ignore[arg-type]
                notes=notes,
            )
        )

    severity_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "INFO": 3}
    findings.sort(key=lambda f: (severity_rank.get(f.severity, 9), f.finding_type, f.finding_id))

    return {
        "total_projects": len(projects),
        "geocoded_projects": len(geocoded_ids),
        "missing_coordinates_count": len(projects) - len(geocoded_ids),
        "duplicate_project_ids": dup_project_ids,
        "concentration_project_ids": conc_project_ids,
        "implausible_count": implausible_count,
        "terrain_available": terrain_available,
        "boundary_available": boundary_available,
        "consistency_items": consistency_items,
        "terrain_items": terrain_items,
        "findings": findings,
        "per_project_findings": per_project_findings,
        "per_project_neighbors": per_project_neighbors,
        "data_sources": data_sources,
    }


def get_public_location_summary(db: Session) -> PublicLocationSummaryResponse:
    """Public-safe aggregate geographical completeness summary (zero internal investigation details)."""
    projects = terra_verify_repository.fetch_public_active_projects(db)
    total = len(projects)
    geocoded = sum(1 for p in projects if p.latitude is not None and p.longitude is not None)
    cov = round((geocoded / total) * 100.0, 2) if total > 0 else None
    states = {p.state.strip().lower() for p in projects if p.state}
    districts = {(p.state.strip().lower(), p.district.strip().lower()) for p in projects if p.district}

    provider = terrain_provider.get_terrain_provider()
    provs = provider.list_provenance()
    dem_avail = any(s.data_category == "DEM" and s.available for s in provs)
    bnd_avail = any(s.data_category == "ADMIN_BOUNDARY" and s.available for s in provs)

    return PublicLocationSummaryResponse(
        total_active_projects=total,
        geocoded_projects=geocoded,
        coordinate_coverage_pct=cov,
        states_covered=len(states),
        districts_covered=len(districts),
        terrain_dataset_status="AVAILABLE" if dem_avail else "INSUFFICIENT_TERRAIN_DATA",
        boundary_dataset_status="AVAILABLE" if bnd_avail else "INSUFFICIENT_BOUNDARY_DATA",
        evaluated_at=datetime.now(timezone.utc),
    )


def get_summary(
    db: Session,
    *,
    current_user: User,
    state: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
    duplicate_radius_meters: float = DEFAULT_DUPLICATE_RADIUS_METERS,
    concentration_radius_meters: float = DEFAULT_CONCENTRATION_RADIUS_METERS,
) -> TerraVerifySummaryResponse:
    projects = terra_verify_repository.fetch_authorized_active_projects(
        db, current_user=current_user, state=state, district=district, category=category
    )
    res = _evaluate_portfolio(
        db,
        projects,
        duplicate_radius_meters=duplicate_radius_meters,
        concentration_radius_meters=concentration_radius_meters,
    )
    total = res["total_projects"]
    geocoded = res["geocoded_projects"]
    cov = round((geocoded / total) * 100.0, 2) if total > 0 else None
    findings: List[TerraVerifyFinding] = res["findings"]

    return TerraVerifySummaryResponse(
        total_projects=total,
        geocoded_projects=geocoded,
        missing_coordinates_count=res["missing_coordinates_count"],
        coordinate_coverage_pct=cov,
        duplicate_location_projects_count=len(res["duplicate_project_ids"]),
        high_concentration_projects_count=len(res["concentration_project_ids"]),
        implausible_coordinates_count=res["implausible_count"],
        terrain_data_available=res["terrain_available"],
        boundary_data_available=res["boundary_available"],
        findings_count=len(findings),
        high_severity_findings_count=sum(1 for f in findings if f.severity == "HIGH"),
        recent_findings=findings[:10],
        data_sources=res["data_sources"],
        thresholds=_thresholds_dict(duplicate_radius_meters, concentration_radius_meters),
        disclaimer=TERRA_VERIFY_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def get_project_verification(
    db: Session,
    *,
    current_user: User,
    project_id: int,
    duplicate_radius_meters: float = DEFAULT_DUPLICATE_RADIUS_METERS,
    concentration_radius_meters: float = DEFAULT_CONCENTRATION_RADIUS_METERS,
) -> ProjectTerraVerifyResponse:
    project = evidence_service.ensure_project_access(
        db, project_id=project_id, current_user=current_user
    )
    if project.is_archived:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    projects = terra_verify_repository.fetch_authorized_active_projects(db, current_user=current_user)
    if not any(p.id == project.id for p in projects):
        projects.append(project)

    res = _evaluate_portfolio(
        db,
        projects,
        duplicate_radius_meters=duplicate_radius_meters,
        concentration_radius_meters=concentration_radius_meters,
    )
    c_item = next(c for c in res["consistency_items"] if c.project_id == project.id)
    t_item = next(t for t in res["terrain_items"] if t.project_id == project.id)

    return ProjectTerraVerifyResponse(
        project_id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        project_category=project.project_category,
        state=project.state,
        district=project.district,
        city=project.city,
        latitude=float(project.latitude) if project.latitude is not None else None,
        longitude=float(project.longitude) if project.longitude is not None else None,
        location_consistency=c_item,
        nearby_location_matches=res["per_project_neighbors"].get(project.id, []),
        terrain_analysis=t_item,
        findings=res["per_project_findings"].get(project.id, []),
        data_sources=res["data_sources"],
        disclaimer=TERRA_VERIFY_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def list_location_consistency(
    db: Session,
    *,
    current_user: User,
    status_filter: Optional[str] = None,
    page: int = 1,
    page_size: int = 25,
) -> LocationConsistencyListResponse:
    projects = terra_verify_repository.fetch_authorized_active_projects(db, current_user=current_user)
    res = _evaluate_portfolio(db, projects)
    items: List[LocationConsistencyItem] = res["consistency_items"]
    if status_filter:
        items = [i for i in items if i.consistency_status == status_filter.upper()]

    total = len(items)
    start = (page - 1) * page_size
    return LocationConsistencyListResponse(
        items=items[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        boundary_data_available=res["boundary_available"],
        disclaimer=TERRA_VERIFY_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def list_terrain_analysis(
    db: Session,
    *,
    current_user: User,
    suitability_filter: Optional[str] = None,
    page: int = 1,
    page_size: int = 25,
) -> TerrainAnalysisListResponse:
    projects = terra_verify_repository.fetch_authorized_active_projects(db, current_user=current_user)
    res = _evaluate_portfolio(db, projects)
    items: List[TerrainAssessmentItem] = res["terrain_items"]
    if suitability_filter:
        items = [i for i in items if i.suitability_status == suitability_filter.upper()]

    total = len(items)
    start = (page - 1) * page_size
    return TerrainAnalysisListResponse(
        items=items[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        terrain_data_available=res["terrain_available"],
        data_sources=res["data_sources"],
        disclaimer=TERRA_VERIFY_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def list_findings(
    db: Session,
    *,
    current_user: User,
    anomalies_only: bool = False,
    severity: Optional[str] = None,
    finding_type: Optional[str] = None,
    duplicate_radius_meters: float = DEFAULT_DUPLICATE_RADIUS_METERS,
    concentration_radius_meters: float = DEFAULT_CONCENTRATION_RADIUS_METERS,
    page: int = 1,
    page_size: int = 25,
) -> TerraFindingsListResponse:
    projects = terra_verify_repository.fetch_authorized_active_projects(db, current_user=current_user)
    res = _evaluate_portfolio(
        db,
        projects,
        duplicate_radius_meters=duplicate_radius_meters,
        concentration_radius_meters=concentration_radius_meters,
    )
    items: List[TerraVerifyFinding] = res["findings"]
    if anomalies_only:
        items = [f for f in items if f.finding_type != "INSUFFICIENT_GEOGRAPHICAL_DATA"]
    if severity:
        items = [f for f in items if f.severity == severity.upper()]
    if finding_type:
        items = [f for f in items if f.finding_type == finding_type.upper()]

    total = len(items)
    start = (page - 1) * page_size
    return TerraFindingsListResponse(
        items=items[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        thresholds=_thresholds_dict(duplicate_radius_meters, concentration_radius_meters),
        disclaimer=TERRA_VERIFY_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )


def get_data_sources(db: Session) -> TerraDataSourcesResponse:
    provider = terrain_provider.get_terrain_provider()
    active_sources = [
        resp
        for src in provider.list_provenance()
        if (resp := _to_provenance_response(src)) is not None
    ]
    db_sources = [
        PersistedDataSourceResponse.model_validate(row)
        for row in terra_verify_repository.list_registered_data_sources(db)
    ]
    return TerraDataSourcesResponse(
        active_provider_sources=active_sources,
        registered_database_sources=db_sources,
        postgis_engine=terra_verify_repository.get_postgis_version_label(db),
        evaluated_at=datetime.now(timezone.utc),
    )
