"""Phase 6 GeoTemporal AI tests against live PostgreSQL 17 + PostGIS 3.7.0."""

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.user import UserRole
from app.repositories import user_repository

TEST_EMAILS = (
    "pytest-p6-admin@example.com",
    "pytest-p6-official@example.com",
    "pytest-p6-citizen@example.com",
)
CODE_PREFIX = "P6GEO-"


def _cleanup() -> None:
    if SessionLocal is None:
        return
    db = SessionLocal()
    try:
        db.execute(
            text("DELETE FROM projects WHERE project_code LIKE :prefix"),
            {"prefix": f"{CODE_PREFIX}%"},
        )
        db.execute(
            text("DELETE FROM users WHERE email IN (:e1, :e2, :e3)"),
            {"e1": TEST_EMAILS[0], "e2": TEST_EMAILS[1], "e3": TEST_EMAILS[2]},
        )
        db.commit()
    finally:
        db.close()


@pytest.fixture()
def pg_geo_env():
    """Provision isolated Phase 6 test accounts in PostgreSQL 17 and clean up afterward."""
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL is not configured for live PostGIS GeoTemporal tests.")

    _cleanup()
    db = SessionLocal()
    try:
        admin = user_repository.create_user(
            db,
            full_name="P6 Admin",
            email=TEST_EMAILS[0],
            hashed_password=hash_password("AdminPass123"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        official = user_repository.create_user(
            db,
            full_name="P6 Official",
            email=TEST_EMAILS[1],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        citizen = user_repository.create_user(
            db,
            full_name="P6 Citizen",
            email=TEST_EMAILS[2],
            hashed_password=hash_password("CitizenPass123"),
            role=UserRole.CITIZEN,
            is_active=True,
            is_verified=False,
        )
        tokens = {
            "admin": create_access_token(subject=admin.id, role=admin.role),
            "official": create_access_token(subject=official.id, role=official.role),
            "citizen": create_access_token(subject=citizen.id, role=citizen.role),
        }
    finally:
        db.close()

    try:
        yield TestClient(app), tokens
    finally:
        _cleanup()


def test_postgis_migration_0004_registered_and_active():
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    revisions = [rev.revision for rev in script.walk_revisions()]
    assert "0004_add_postgis_location_geom" in revisions

    if SessionLocal is not None:
        db = SessionLocal()
        try:
            col = db.execute(
                text(
                    "SELECT udt_name FROM information_schema.columns "
                    "WHERE table_name='projects' AND column_name='location_geom'"
                )
            ).scalar()
            assert col == "geography"
        finally:
            db.close()


def test_geotemporal_distribution_clustering_proximity_risks_temporal_and_rbac(pg_geo_env):
    client, tokens = pg_geo_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}
    off_hdr = {"Authorization": f"Bearer {tokens['official']}"}
    cit_hdr = {"Authorization": f"Bearer {tokens['citizen']}"}

    # 1. Two nearby same-category projects in Coimbatore (~157m apart) — one overdue + overrun
    p1 = client.post(
        "/api/v1/projects",
        headers=admin_hdr,
        json={
            "project_code": "P6GEO-CBE1",
            "project_name": "Coimbatore Road A",
            "project_category": "Roadways-P6",
            "project_location": "Gandhipuram North",
            "latitude": "11.016800",
            "longitude": "76.955800",
            "district": "Coimbatore",
            "state": "Tamil Nadu",
            "city": "Coimbatore",
            "sanctioned_amount": "50.00",
            "expenditure_amount": "65.00",
            "start_date": "2025-01-10",
            "expected_completion_date": "2026-03-01",
            "reported_progress": "25.00",
            "project_status": "In Progress",
        },
    )
    assert p1.status_code == 201
    p1_id = p1.json()["id"]

    p2 = client.post(
        "/api/v1/projects",
        headers=off_hdr,
        json={
            "project_code": "P6GEO-CBE2",
            "project_name": "Coimbatore Road B",
            "project_category": "Roadways-P6",
            "project_location": "Gandhipuram South",
            "latitude": "11.018200",
            "longitude": "76.955800",
            "district": "Coimbatore",
            "state": "Tamil Nadu",
            "city": "Coimbatore",
            "sanctioned_amount": "48.00",
            "expenditure_amount": "36.00",
            "start_date": "2025-05-15",
            "expected_completion_date": "2027-06-01",
            "reported_progress": "75.00",
            "project_status": "In Progress",
        },
    )
    assert p2.status_code == 201

    # 2. Isolated project in Chennai (~425km away)
    p3 = client.post(
        "/api/v1/projects",
        headers=admin_hdr,
        json={
            "project_code": "P6GEO-CHN1",
            "project_name": "Chennai Water Main",
            "project_category": "Roadways-P6",
            "project_location": "Anna Nagar",
            "latitude": "13.085000",
            "longitude": "80.210100",
            "district": "Chennai",
            "state": "Tamil Nadu",
            "city": "Chennai",
            "sanctioned_amount": "80.00",
            "expenditure_amount": "64.00",
            "start_date": "2025-02-01",
            "expected_completion_date": "2027-02-01",
            "reported_progress": "80.00",
            "project_status": "In Progress",
        },
    )
    assert p3.status_code == 201

    # 3. Project with NULL coordinates and missing schedule dates
    p4 = client.post(
        "/api/v1/projects",
        headers=admin_hdr,
        json={
            "project_code": "P6GEO-NULL",
            "project_name": "Ungeocoded Rural Culvert",
            "project_category": "Roadways-P6",
            "project_location": "Rural Block",
            "district": "Madurai",
            "state": "Tamil Nadu",
            "sanctioned_amount": "20.00",
            "expenditure_amount": "5.00",
            "reported_progress": "10.00",
            "project_status": "Sanctioned",
        },
    )
    assert p4.status_code == 201
    p4_id = p4.json()["id"]

    # Verify PostGIS trigger populated location_geom for geocoded rows & kept NULL for p4
    db = SessionLocal()
    try:
        wkt_p1 = db.execute(
            text("SELECT ST_AsText(location_geom::geometry) FROM projects WHERE id = :id"),
            {"id": p1_id},
        ).scalar()
        geom_p4 = db.execute(
            text("SELECT location_geom FROM projects WHERE id = :id"),
            {"id": p4_id},
        ).scalar()
        assert wkt_p1 == "POINT(76.9558 11.0168)"
        assert geom_p4 is None
    finally:
        db.close()

    # Auth & RBAC enforcement
    privileged_paths = (
        "/api/v1/geotemporal/summary?category=Roadways-P6",
        "/api/v1/geotemporal/distribution?category=Roadways-P6",
        "/api/v1/geotemporal/clusters?category=Roadways-P6",
        "/api/v1/geotemporal/spatial-risks?category=Roadways-P6",
        "/api/v1/geotemporal/temporal-trends?category=Roadways-P6",
        "/api/v1/geotemporal/regional-comparison?category=Roadways-P6",
        f"/api/v1/geotemporal/projects/{p1_id}",
    )
    for path in privileged_paths:
        assert client.get(path).status_code == 401
        assert client.get(path, headers=cit_hdr).status_code == 403

    # Public transparency distribution works without auth and omits internal findings
    pub_dist = client.get("/api/v1/geotemporal/public/distribution?category=Roadways-P6")
    assert pub_dist.status_code == 200
    assert pub_dist.json()["total_projects"] == 4
    assert pub_dist.json()["geocoded_projects"] == 3
    assert "findings" not in pub_dist.json()

    # A. Distribution
    dist = client.get("/api/v1/geotemporal/distribution?category=Roadways-P6", headers=admin_hdr)
    assert dist.status_code == 200
    d_body = dist.json()
    assert d_body["total_projects"] == 4
    assert d_body["geocoded_projects"] == 3
    assert d_body["missing_coordinate_projects"] == 1
    assert any(f["classification"] == "COORDINATE_COMPLETENESS" for f in d_body["findings"])

    # B. PostGIS Spatial Clustering (1 cluster of 2 in Coimbatore, 1 isolated in Chennai, 1 missing coords)
    clus = client.get(
        "/api/v1/geotemporal/clusters?category=Roadways-P6&eps_meters=1000&as_of_date=2026-12-18",
        headers=off_hdr,
    )
    assert clus.status_code == 200
    c_body = clus.json()
    assert c_body["cluster_status"] == "AVAILABLE"
    assert c_body["clustered_project_count"] == 2
    assert c_body["isolated_project_count"] == 1
    assert c_body["missing_coordinate_count"] == 1
    assert len(c_body["clusters"]) == 1
    cluster0 = c_body["clusters"][0]
    assert cluster0["has_performance_disparity"] is True  # 75% vs 25% progress spread = 50%
    assert 140.0 <= float(cluster0["max_span_meters"]) <= 175.0

    # C. Spatial Risk Aggregation (Coimbatore flagged with overdue + cost overrun)
    risks = client.get(
        "/api/v1/geotemporal/spatial-risks?category=Roadways-P6&as_of_date=2026-12-18",
        headers=admin_hdr,
    )
    assert risks.status_code == 200
    cbe_risk = next(r for r in risks.json()["regions"] if r["district"] == "Coimbatore")
    assert cbe_risk["overdue_count"] == 1
    assert cbe_risk["overrun_count"] == 1
    assert cbe_risk["investigation_priority"] in ("ELEVATED", "HIGH")

    # D. Temporal Trends (monthly & quarterly + missing dates)
    temp_m = client.get(
        "/api/v1/geotemporal/temporal-trends?category=Roadways-P6&granularity=monthly&as_of_date=2026-12-18",
        headers=off_hdr,
    )
    assert temp_m.status_code == 200
    assert temp_m.json()["trend_status"] == "AVAILABLE"
    assert temp_m.json()["missing_start_date_count"] == 1
    assert temp_m.json()["missing_completion_date_count"] == 1

    temp_q = client.get(
        "/api/v1/geotemporal/temporal-trends?category=Roadways-P6&granularity=quarterly&as_of_date=2026-12-18",
        headers=admin_hdr,
    )
    assert temp_q.status_code == 200
    assert any("-Q" in b["period"] for b in temp_q.json()["buckets"])

    # E. Regional Comparison (3 districts -> AVAILABLE; single district filter -> INSUFFICIENT_DATA)
    comp = client.get(
        "/api/v1/geotemporal/regional-comparison?category=Roadways-P6&as_of_date=2026-12-18",
        headers=admin_hdr,
    )
    assert comp.status_code == 200
    assert comp.json()["comparison_status"] == "AVAILABLE"
    assert comp.json()["total_regions"] == 3
    assert "causation" in comp.json()["correlation_note"].lower()

    # F. Project-level PostGIS proximity (p1 detects p2 ~155m away; p4 NULL coords handled safely)
    proj_geo = client.get(
        f"/api/v1/geotemporal/projects/{p1_id}?radius_meters=1000&as_of_date=2026-12-18",
        headers=admin_hdr,
    )
    assert proj_geo.status_code == 200
    pg_body = proj_geo.json()
    assert pg_body["has_coordinates"] is True
    assert pg_body["nearby_project_count"] == 1
    assert pg_body["same_category_nearby_count"] == 1
    assert pg_body["nearby_projects"][0]["project_code"] == "P6GEO-CBE2"
    assert 140.0 <= float(pg_body["nearby_projects"][0]["distance_meters"]) <= 175.0
    assert any(f["classification"] == "SAME_CATEGORY_CLOSE_PROXIMITY" for f in pg_body["findings"])

    null_geo = client.get(f"/api/v1/geotemporal/projects/{p4_id}", headers=admin_hdr)
    assert null_geo.status_code == 200
    assert null_geo.json()["has_coordinates"] is False
    assert null_geo.json()["findings"][0]["classification"] == "INSUFFICIENT_DATA"

    # G. Summary endpoint
    summary = client.get(
        "/api/v1/geotemporal/summary?category=Roadways-P6&eps_meters=1000&as_of_date=2026-12-18",
        headers=admin_hdr,
    )
    assert summary.status_code == 200
    s_body = summary.json()
    assert s_body["total_projects"] == 4
    assert s_body["cluster_count"] == 1
    assert s_body["total_districts"] == 3


def test_geotemporal_insufficient_sample_sizes(pg_geo_env):
    client, tokens = pg_geo_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}

    # Empty category filter -> clean INSUFFICIENT_DATA across endpoints without crashing
    dist = client.get("/api/v1/geotemporal/distribution?category=NonExistentCategoryXYZ", headers=admin_hdr)
    assert dist.status_code == 200
    assert dist.json()["concentration_status"] == "INSUFFICIENT_DATA"

    clus = client.get("/api/v1/geotemporal/clusters?category=NonExistentCategoryXYZ", headers=admin_hdr)
    assert clus.status_code == 200
    assert clus.json()["cluster_status"] == "INSUFFICIENT_DATA"

    comp = client.get("/api/v1/geotemporal/regional-comparison?category=NonExistentCategoryXYZ", headers=admin_hdr)
    assert comp.status_code == 200
    assert comp.json()["comparison_status"] == "INSUFFICIENT_DATA"

    trends = client.get("/api/v1/geotemporal/temporal-trends?category=NonExistentCategoryXYZ", headers=admin_hdr)
    assert trends.status_code == 200
    assert trends.json()["trend_status"] == "INSUFFICIENT_DATA"
