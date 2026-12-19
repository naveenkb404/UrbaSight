"""Phase 8 TerraVerify AI tests against live PostgreSQL 17 + PostGIS 3.7.0."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.terrain_source import TerrainDataSource
from app.models.user import UserRole
from app.repositories import user_repository
from app.services import terrain_provider

TEST_EMAILS = (
    "pytest-p8tv-admin@example.com",
    "pytest-p8tv-official1@example.com",
    "pytest-p8tv-official2@example.com",
    "pytest-p8tv-citizen@example.com",
)
CODE_PREFIX = "P8TV-"
SOURCE_PREFIX = "pytest-p8tv-"


def _cleanup() -> None:
    terrain_provider.reset_terrain_provider()
    if SessionLocal is None:
        return
    db = SessionLocal()
    try:
        db.execute(
            text("DELETE FROM projects WHERE project_code LIKE :prefix"),
            {"prefix": f"{CODE_PREFIX}%"},
        )
        db.execute(
            text("DELETE FROM terrain_data_sources WHERE dataset_identifier LIKE :prefix"),
            {"prefix": f"{SOURCE_PREFIX}%"},
        )
        db.execute(
            text("DELETE FROM users WHERE email IN (:e1, :e2, :e3, :e4)"),
            {
                "e1": TEST_EMAILS[0],
                "e2": TEST_EMAILS[1],
                "e3": TEST_EMAILS[2],
                "e4": TEST_EMAILS[3],
            },
        )
        db.commit()
    finally:
        db.close()


@pytest.fixture()
def pg_tv_env():
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL is not configured for live TerraVerify tests.")

    _cleanup()
    db = SessionLocal()
    try:
        admin = user_repository.create_user(
            db,
            full_name="P8 TV Admin",
            email=TEST_EMAILS[0],
            hashed_password=hash_password("AdminPass123"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        off1 = user_repository.create_user(
            db,
            full_name="P8 TV Official 1",
            email=TEST_EMAILS[1],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        off2 = user_repository.create_user(
            db,
            full_name="P8 TV Official 2",
            email=TEST_EMAILS[2],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        cit = user_repository.create_user(
            db,
            full_name="P8 TV Citizen",
            email=TEST_EMAILS[3],
            hashed_password=hash_password("CitizenPass123"),
            role=UserRole.CITIZEN,
            is_active=True,
            is_verified=False,
        )
        tokens = {
            "admin": create_access_token(subject=admin.id, role=admin.role),
            "official1": create_access_token(subject=off1.id, role=off1.role),
            "official2": create_access_token(subject=off2.id, role=off2.role),
            "citizen": create_access_token(subject=cit.id, role=cit.role),
        }
    finally:
        db.close()

    try:
        yield TestClient(app), tokens
    finally:
        _cleanup()


def _create_project(client: TestClient, headers: dict, payload: dict) -> int:
    resp = client.post("/api/v1/projects", headers=headers, json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


class _MockValidTerrainProvider:
    """Deterministic stub provider for testing terrain suitability and boundary verification."""

    def __init__(self, *, slope: float = 22.0, elevation: float = 920.0, boundary_mismatch: bool = False):
        self.slope = slope
        self.elevation = elevation
        self.boundary_mismatch = boundary_mismatch

    def list_provenance(self):
        now = datetime.now(timezone.utc)
        return [
            terrain_provider.DatasetProvenanceInfo(
                provider_name="Test SRTM DEM",
                dataset_identifier="test-srtm-30m",
                data_category="DEM",
                spatial_resolution="30m",
                coordinate_reference_system="EPSG:4326",
                retrieved_at=now,
                coverage="Test Region",
                source_reliability="ESTABLISHED_PUBLIC",
                available=True,
                notes="Injected test DEM provider.",
            ),
            terrain_provider.DatasetProvenanceInfo(
                provider_name="Test Survey Admin Boundaries",
                dataset_identifier="test-admin-boundaries-v1",
                data_category="ADMIN_BOUNDARY",
                spatial_resolution="1:50000",
                coordinate_reference_system="EPSG:4326",
                retrieved_at=now,
                coverage="Test States",
                source_reliability="AUTHORITATIVE",
                available=True,
                notes="Injected test boundary provider.",
            ),
        ]

    def get_terrain_sample(self, latitude: float, longitude: float):
        return terrain_provider.TerrainSample(
            available=True,
            elevation_meters=self.elevation,
            slope_degrees=self.slope,
            elevation_variation_meters=18.5,
            accessibility_indicator="HILLY_MODERATE",
            provenance=self.list_provenance()[0],
            status="AVAILABLE",
            message="Sampled from test DEM.",
        )

    def check_admin_boundary(
        self, latitude: float, longitude: float, reported_state: str, reported_district: str
    ):
        prov = self.list_provenance()[1]
        if self.boundary_mismatch:
            return terrain_provider.BoundaryCheckResult(
                available=True,
                matches_reported_state=True,
                matches_reported_district=False,
                matched_state=reported_state,
                matched_district="Different Authoritative District",
                provenance=prov,
                status="MISMATCH",
                message="Coordinates fall inside 'Different Authoritative District' rather than reported district.",
            )
        return terrain_provider.BoundaryCheckResult(
            available=True,
            matches_reported_state=True,
            matches_reported_district=True,
            matched_state=reported_state,
            matched_district=reported_district,
            provenance=prov,
            status="VERIFIED",
            message="Coordinates match authoritative boundary polygon.",
        )


class _FailingTerrainProvider:
    def list_provenance(self):
        return terrain_provider.NullFallbackTerrainProvider().list_provenance()

    def get_terrain_sample(self, latitude: float, longitude: float):
        raise RuntimeError("Simulated external DEM HTTP timeout")

    def check_admin_boundary(self, latitude: float, longitude: float, reported_state: str, reported_district: str):
        raise RuntimeError("Simulated boundary service failure")


def test_terra_verify_coordinates_duplicates_concentration_and_missing_fallbacks(pg_tv_env):
    client, tokens = pg_tv_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}

    # 1. Missing coordinates
    p_missing = _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}NOCRD",
            "project_name": "Ungeocoded School Block",
            "project_category": "Education",
            "project_location": "Ward 2",
            "district": "Bengaluru Urban",
            "state": "Karnataka",
            "sanctioned_amount": "25.00",
            "expenditure_amount": "10.00",
            "reported_progress": 40.0,
            "project_status": "in_progress",
        },
    )

    # 2. Null Island / implausible coordinate
    p_implausible = _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}NULL0",
            "project_name": "Placeholder GPS Drain",
            "project_category": "Water",
            "project_location": "Sector 4",
            "district": "Bengaluru Urban",
            "state": "Karnataka",
            "latitude": 0.0,
            "longitude": 0.0,
            "sanctioned_amount": "20.00",
            "expenditure_amount": "5.00",
            "reported_progress": 20.0,
            "project_status": "in_progress",
        },
    )

    # 3. Three clustered projects within 100m, including 2 near-duplicates (~11m apart)
    #    with conflicting district metadata!
    p_dup1 = _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}DUP01",
            "project_name": "Campus Road Phase 1",
            "project_category": "Road",
            "project_location": "Tech Park Rd",
            "district": "Bengaluru Urban",
            "state": "Karnataka",
            "latitude": 12.97160,
            "longitude": 77.59460,
            "sanctioned_amount": "40.00",
            "expenditure_amount": "20.00",
            "reported_progress": 50.0,
            "project_status": "in_progress",
        },
    )
    _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}DUP02",
            "project_name": "Campus Road Phase 2",
            "project_category": "Road",
            "project_location": "Tech Park Rd",
            "district": "Ramanagara",  # Deliberate metadata conflict at ~11m distance
            "state": "Karnataka",
            "latitude": 12.97170,
            "longitude": 77.59460,
            "sanctioned_amount": "38.00",
            "expenditure_amount": "18.00",
            "reported_progress": 45.0,
            "project_status": "in_progress",
        },
    )
    _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}CON03",
            "project_name": "Campus Lighting Grid",
            "project_category": "Community",
            "project_location": "Tech Park Rd",
            "district": "Bengaluru Urban",
            "state": "Karnataka",
            "latitude": 12.97240,
            "longitude": 77.59460,
            "sanctioned_amount": "15.00",
            "expenditure_amount": "10.00",
            "reported_progress": 60.0,
            "project_status": "in_progress",
        },
    )

    summary = client.get("/api/v1/terra-verify/summary", headers=admin_hdr).json()
    assert summary["total_projects"] == 5
    assert summary["geocoded_projects"] == 4
    assert summary["missing_coordinates_count"] == 1
    assert summary["duplicate_location_projects_count"] >= 2
    assert summary["high_concentration_projects_count"] >= 3
    assert summary["implausible_coordinates_count"] == 1
    assert summary["terrain_data_available"] is False
    assert summary["boundary_data_available"] is False

    # Check all expected findings exist
    findings = client.get("/api/v1/terra-verify/findings", headers=admin_hdr).json()
    ftypes = {f["finding_type"] for f in findings["items"]}
    assert "INSUFFICIENT_GEOGRAPHICAL_DATA" in ftypes
    assert "GEOGRAPHICALLY_IMPLAUSIBLE_COORDINATES" in ftypes
    assert "DUPLICATE_OR_NEAR_DUPLICATE_PROJECT_LOCATION" in ftypes
    assert "PROJECT_LOCATION_METADATA_INCONSISTENCY" in ftypes
    assert "UNUSUAL_PROJECT_LOCATION_CONCENTRATION" in ftypes

    # Geographic anomalies endpoint excludes INSUFFICIENT_GEOGRAPHICAL_DATA
    anomalies = client.get("/api/v1/terra-verify/geographic-anomalies", headers=admin_hdr).json()
    assert all(f["finding_type"] != "INSUFFICIENT_GEOGRAPHICAL_DATA" for f in anomalies["items"])

    # Project-level checks verify fallback terrain/boundary statuses
    miss_res = client.get(f"/api/v1/terra-verify/projects/{p_missing}", headers=admin_hdr).json()
    assert miss_res["location_consistency"]["consistency_status"] == "INSUFFICIENT_GEOGRAPHICAL_DATA"
    assert miss_res["terrain_analysis"]["suitability_status"] == "NOT_ASSESSED"

    imp_res = client.get(f"/api/v1/terra-verify/projects/{p_implausible}", headers=admin_hdr).json()
    assert imp_res["location_consistency"]["consistency_status"] == "POTENTIAL_INCONSISTENCY"

    dup_res = client.get(f"/api/v1/terra-verify/projects/{p_dup1}", headers=admin_hdr).json()
    assert dup_res["location_consistency"]["boundary_verification_status"] == "INSUFFICIENT_BOUNDARY_DATA"
    assert dup_res["terrain_analysis"]["suitability_status"] == "INSUFFICIENT_TERRAIN_DATA"
    assert dup_res["location_consistency"]["near_duplicate_count"] >= 1


def test_terra_verify_external_provider_suitability_error_and_provenance(pg_tv_env):
    client, tokens = pg_tv_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}

    # Register a persisted data source record in PostgreSQL to verify persistence
    db = SessionLocal()
    try:
        db.add(
            TerrainDataSource(
                provider_name="Survey of India Reference",
                dataset_identifier=f"{SOURCE_PREFIX}dem-v1",
                data_category="DEM",
                spatial_resolution="30m",
                coordinate_reference_system="EPSG:4326",
                coverage_description="Karnataka Pilot Region",
                reliability_level="AUTHORITATIVE",
                is_active=True,
            )
        )
        db.commit()
    finally:
        db.close()

    pid = _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}TER01",
            "project_name": "Ghat Section Highway",
            "project_category": "Road",
            "project_location": "Coorg Hills",
            "district": "Kodagu",
            "state": "Karnataka",
            "latitude": 12.4244,
            "longitude": 75.7382,
            "sanctioned_amount": "80.00",
            "expenditure_amount": "20.00",
            "reported_progress": 25.0,
            "project_status": "in_progress",
        },
    )

    # 1. Valid provider with steep slope (>15 deg for Road) + boundary mismatch
    terrain_provider.set_terrain_provider(
        _MockValidTerrainProvider(slope=22.5, elevation=1040.0, boundary_mismatch=True)
    )
    res_steep = client.get(f"/api/v1/terra-verify/projects/{pid}", headers=admin_hdr).json()
    assert res_steep["terrain_analysis"]["terrain_data_status"] == "AVAILABLE"
    assert res_steep["terrain_analysis"]["elevation_meters"] == 1040.0
    assert res_steep["terrain_analysis"]["slope_degrees"] == 22.5
    assert res_steep["terrain_analysis"]["suitability_status"] == "SUITABILITY_REQUIRES_EXPERT_REVIEW"
    assert res_steep["location_consistency"]["boundary_verification_status"] == "MISMATCH"
    assert res_steep["terrain_analysis"]["provenance"]["provider_name"] == "Test SRTM DEM"

    # 2. Out-of-range elevation from provider -> TERRAIN_DATA_INCONSISTENCY
    terrain_provider.set_terrain_provider(_MockValidTerrainProvider(slope=5.0, elevation=15000.0))
    res_bad_dem = client.get(f"/api/v1/terra-verify/projects/{pid}", headers=admin_hdr).json()
    assert res_bad_dem["terrain_analysis"]["suitability_status"] == "NOT_ASSESSED"
    assert any(f["finding_type"] == "TERRAIN_DATA_INCONSISTENCY" for f in res_bad_dem["findings"])

    # 3. Provider runtime error -> safe deterministic fallback without crashing
    terrain_provider.set_terrain_provider(_FailingTerrainProvider())
    res_err = client.get(f"/api/v1/terra-verify/projects/{pid}", headers=admin_hdr)
    assert res_err.status_code == 200
    assert res_err.json()["terrain_analysis"]["terrain_data_status"] == "PROVIDER_ERROR"
    assert res_err.json()["terrain_analysis"]["suitability_status"] == "INSUFFICIENT_TERRAIN_DATA"

    # 4. Data sources provenance endpoint includes both active provider & PostgreSQL registry
    terrain_provider.reset_terrain_provider()
    sources = client.get("/api/v1/terra-verify/data-sources", headers=admin_hdr)
    assert sources.status_code == 200
    src_data = sources.json()
    assert "PostGIS" in src_data["postgis_engine"]
    assert any(s["dataset_identifier"] == f"{SOURCE_PREFIX}dem-v1" for s in src_data["registered_database_sources"])


def test_terra_verify_rbac_and_public_separation(pg_tv_env):
    client, tokens = pg_tv_env
    off1_hdr = {"Authorization": f"Bearer {tokens['official1']}"}
    off2_hdr = {"Authorization": f"Bearer {tokens['official2']}"}
    cit_hdr = {"Authorization": f"Bearer {tokens['citizen']}"}

    pid = _create_project(
        client,
        off1_hdr,
        {
            "project_code": f"{CODE_PREFIX}RB1",
            "project_name": "Official One Bridge",
            "project_category": "Road",
            "contractor_name": "Private Contractor Hidden From Public",
            "project_location": "River Crossing",
            "district": "Mangaluru",
            "state": "Karnataka",
            "latitude": 12.9141,
            "longitude": 74.8560,
            "sanctioned_amount": "60.00",
            "expenditure_amount": "15.00",
            "reported_progress": 25.0,
            "project_status": "in_progress",
        },
    )

    # Public summary works anonymously & exposes zero contractor or internal investigation fields
    pub = client.get("/api/v1/terra-verify/public/location-summary")
    assert pub.status_code == 200
    pub_json = pub.json()
    assert pub_json["total_active_projects"] >= 1
    assert "contractor" not in str(pub_json).lower()
    assert "findings" not in pub_json

    # Privileged endpoints reject anonymous (401) and Public Citizen (403)
    for path in (
        "/api/v1/terra-verify/summary",
        "/api/v1/terra-verify/location-consistency",
        "/api/v1/terra-verify/geographic-anomalies",
        "/api/v1/terra-verify/terrain-analysis",
        "/api/v1/terra-verify/findings",
        "/api/v1/terra-verify/data-sources",
        f"/api/v1/terra-verify/projects/{pid}",
    ):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=cit_hdr).status_code == 403

    # Official 1 can access own project; Official 2 denied (403)
    assert client.get(f"/api/v1/terra-verify/projects/{pid}", headers=off1_hdr).status_code == 200
    assert client.get(f"/api/v1/terra-verify/projects/{pid}", headers=off2_hdr).status_code == 403
