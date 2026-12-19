"""Phase 8 NetworkGuard AI tests against live PostgreSQL 17 + PostGIS 3.7.0."""

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.user import UserRole
from app.repositories import user_repository

TEST_EMAILS = (
    "pytest-p8ng-admin@example.com",
    "pytest-p8ng-official1@example.com",
    "pytest-p8ng-official2@example.com",
    "pytest-p8ng-citizen@example.com",
)
CODE_PREFIX = "P8NG-"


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
def pg_ng_env():
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL is not configured for live NetworkGuard tests.")

    _cleanup()
    db = SessionLocal()
    try:
        admin = user_repository.create_user(
            db,
            full_name="P8 NG Admin",
            email=TEST_EMAILS[0],
            hashed_password=hash_password("AdminPass123"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        off1 = user_repository.create_user(
            db,
            full_name="P8 NG Official 1",
            email=TEST_EMAILS[1],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        off2 = user_repository.create_user(
            db,
            full_name="P8 NG Official 2",
            email=TEST_EMAILS[2],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        cit = user_repository.create_user(
            db,
            full_name="P8 NG Citizen",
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


def test_phase8_migration_0006_registered_and_project_entity_indexes_exist():
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    revisions = [rev.revision for rev in script.walk_revisions()]
    assert "0006_phase8_indexes_sources" in revisions

    if engine is not None:
        insp = inspect(engine)
        proj_indexes = {i["name"] for i in insp.get_indexes("projects")}
        assert "ix_projects_contractor_name" in proj_indexes
        assert "ix_projects_implementing_authority" in proj_indexes
        assert "terrain_data_sources" in set(insp.get_table_names())


def test_network_guard_missing_entities_returns_insufficient_data(pg_ng_env):
    client, tokens = pg_ng_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}

    _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}MISS1",
            "project_name": "Unassigned Rural Culvert",
            "project_category": "Road",
            "project_location": "Village A",
            "district": "Mysuru",
            "state": "Karnataka",
            "sanctioned_amount": "15.00",
            "expenditure_amount": "5.00",
            "reported_progress": 25.0,
            "project_status": "in_progress",
        },
    )

    summary = client.get("/api/v1/network-guard/summary", headers=admin_hdr)
    assert summary.status_code == 200, summary.text
    data = summary.json()
    assert data["analysis_status"] == "INSUFFICIENT_DATA"
    assert data["distinct_contractors"] == 0
    assert data["distinct_authorities"] == 0
    assert data["data_completeness"]["projects_missing_contractor"] == 1
    assert data["data_completeness"]["projects_missing_authority"] == 1
    assert any(f["finding_type"] == "INSUFFICIENT_NETWORK_DATA" for f in data["recent_findings"])


def test_network_guard_graph_concentration_anomalies_and_detail(pg_ng_env):
    client, tokens = pg_ng_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}

    # 3 projects with Apex Infra Works across 3 districts, same PWD authority,
    # 2 overdue/over-budget, and 2 located 120m apart (PostGIS GEOGRAPHICALLY_NEAR)
    p1 = _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}A01",
            "project_name": "Corridor Upgrade North",
            "project_category": "Road",
            "contractor_name": "Apex Infra Works",
            "implementing_authority": "State Public Works Dept",
            "project_location": "Ring Road Sector 1",
            "district": "Bengaluru Urban",
            "state": "Karnataka",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "sanctioned_amount": "50.00",
            "expenditure_amount": "64.00",
            "start_date": "2024-01-01",
            "expected_completion_date": "2025-01-01",
            "reported_progress": 30.0,
            "project_status": "in_progress",
        },
    )
    p2 = _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}A02",
            "project_name": "Corridor Drain Extension",
            "project_category": "Road",
            "contractor_name": "Apex Infra Works",
            "implementing_authority": "State Public Works Dept",
            "project_location": "Ring Road Sector 2",
            "district": "Mysuru",
            "state": "Karnataka",
            "latitude": 12.9725,
            "longitude": 77.5946,
            "sanctioned_amount": "45.00",
            "expenditure_amount": "58.00",
            "start_date": "2024-02-01",
            "expected_completion_date": "2025-02-01",
            "reported_progress": 35.0,
            "project_status": "in_progress",
        },
    )
    _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}A03",
            "project_name": "District Link Road",
            "project_category": "Road",
            "contractor_name": "Apex Infra Works",
            "implementing_authority": "State Public Works Dept",
            "project_location": "Bypass Junction",
            "district": "Mandya",
            "state": "Karnataka",
            "latitude": 12.5218,
            "longitude": 76.8951,
            "sanctioned_amount": "40.00",
            "expenditure_amount": "15.00",
            "start_date": "2026-01-01",
            "expected_completion_date": "2027-06-01",
            "reported_progress": 45.0,
            "project_status": "in_progress",
        },
    )
    # 1 competing contractor for statistical baseline
    _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}B01",
            "project_name": "Community Water Tank",
            "project_category": "Water",
            "contractor_name": "Kaveri Hydro Builders",
            "implementing_authority": "Rural Water Supply Board",
            "project_location": "Block C",
            "district": "Hassan",
            "state": "Karnataka",
            "latitude": 13.0072,
            "longitude": 76.0962,
            "sanctioned_amount": "20.00",
            "expenditure_amount": "10.00",
            "start_date": "2026-01-01",
            "expected_completion_date": "2027-06-01",
            "reported_progress": 50.0,
            "project_status": "in_progress",
        },
    )

    # 1. Summary & Graph
    summary = client.get("/api/v1/network-guard/summary", headers=admin_hdr).json()
    assert summary["analysis_status"] == "AVAILABLE"
    assert summary["distinct_contractors"] == 2
    assert summary["distinct_authorities"] == 2
    assert summary["total_projects"] == 4
    assert "not proof of collusion" in summary["disclaimer"].lower()

    graph = client.get("/api/v1/network-guard/network", headers=admin_hdr).json()
    node_types = {n["node_type"] for n in graph["nodes"]}
    rel_types = {r["relationship_type"] for r in graph["relationships"]}
    assert {"PROJECT", "CONTRACTOR", "IMPLEMENTING_AUTHORITY", "DISTRICT"}.issubset(node_types)
    assert {
        "EXECUTES",
        "IMPLEMENTS",
        "LOCATED_IN",
        "SHARES_CONTRACTOR",
        "SHARES_AUTHORITY",
        "GEOGRAPHICALLY_NEAR",
    }.issubset(rel_types)

    # 2. Findings cover all expected NetworkGuard anomaly categories
    findings_resp = client.get("/api/v1/network-guard/findings", headers=admin_hdr).json()
    found_types = {f["finding_type"] for f in findings_resp["items"]}
    assert "HIGH_CONTRACTOR_PROJECT_CONCENTRATION" in found_types
    assert "REPEATED_CONTRACTOR_AUTHORITY_ASSOCIATION" in found_types
    assert "MULTI_DISTRICT_CONTRACTOR_CONCENTRATION" in found_types
    assert "FINANCIAL_ANOMALY_CLUSTER" in found_types
    assert "DELAYED_PROJECT_NETWORK" in found_types
    assert "UNUSUAL_PROJECT_RELATIONSHIP_PATTERN" in found_types
    for finding in findings_resp["items"]:
        assert finding["calculation_methodology"]
        assert finding["explanation"]
        assert finding["related_project_ids"]

    # 3. Contractors list & contractor detail endpoint
    ctrs = client.get("/api/v1/network-guard/contractors", headers=admin_hdr).json()
    assert ctrs["total"] == 2
    apex = next(c for c in ctrs["items"] if c["contractor_name"] == "Apex Infra Works")
    assert apex["project_count"] == 3
    assert apex["district_count"] == 3

    detail = client.get(
        f"/api/v1/network-guard/contractors/{apex['contractor_id']}", headers=admin_hdr
    )
    assert detail.status_code == 200
    assert len(detail.json()["projects"]) == 3
    assert len(detail.json()["authority_associations"]) == 1

    # 4. Authorities, Relationships filter, and Project neighborhood
    auths = client.get("/api/v1/network-guard/authorities", headers=admin_hdr).json()
    assert auths["total"] == 2

    rels = client.get(
        "/api/v1/network-guard/relationships?relationship_type=GEOGRAPHICALLY_NEAR",
        headers=admin_hdr,
    ).json()
    assert rels["total"] >= 1

    proj_net = client.get(f"/api/v1/network-guard/projects/{p1}", headers=admin_hdr).json()
    assert len(proj_net["shared_contractor_projects"]) == 2
    assert len(proj_net["shared_authority_projects"]) == 2
    assert any(n["project_id"] == p2 for n in proj_net["nearby_projects"])


def test_network_guard_rbac_and_official_scoping(pg_ng_env):
    client, tokens = pg_ng_env
    off1_hdr = {"Authorization": f"Bearer {tokens['official1']}"}
    off2_hdr = {"Authorization": f"Bearer {tokens['official2']}"}
    cit_hdr = {"Authorization": f"Bearer {tokens['citizen']}"}

    p_off1 = _create_project(
        client,
        off1_hdr,
        {
            "project_code": f"{CODE_PREFIX}RB1",
            "project_name": "Official One Project",
            "project_category": "Road",
            "contractor_name": "Exclusive Contractor X",
            "implementing_authority": "District Engineering Office",
            "project_location": "Zone 1",
            "district": "Udupi",
            "state": "Karnataka",
            "sanctioned_amount": "30.00",
            "expenditure_amount": "10.00",
            "reported_progress": 30.0,
            "project_status": "in_progress",
        },
    )

    # Anonymous -> 401
    for path in (
        "/api/v1/network-guard/summary",
        "/api/v1/network-guard/network",
        "/api/v1/network-guard/contractors",
        "/api/v1/network-guard/authorities",
        "/api/v1/network-guard/relationships",
        "/api/v1/network-guard/findings",
        f"/api/v1/network-guard/projects/{p_off1}",
    ):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=cit_hdr).status_code == 403

    # Official 1 sees own project; Official 2 cannot access Official 1's project or see its contractor
    assert client.get(f"/api/v1/network-guard/projects/{p_off1}", headers=off1_hdr).status_code == 200
    assert client.get(f"/api/v1/network-guard/projects/{p_off1}", headers=off2_hdr).status_code == 403
    off2_ctrs = client.get("/api/v1/network-guard/contractors", headers=off2_hdr).json()
    assert not any(c["contractor_name"] == "Exclusive Contractor X" for c in off2_ctrs["items"])
