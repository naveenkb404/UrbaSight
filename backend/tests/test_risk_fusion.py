"""Phase 9 Risk Fusion Engine tests against live PostgreSQL 17 + PostGIS 3.7.0."""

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
    "pytest-p9rf-admin@example.com",
    "pytest-p9rf-official1@example.com",
    "pytest-p9rf-official2@example.com",
    "pytest-p9rf-citizen@example.com",
)
CODE_PREFIX = "P9RF-"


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
def pg_rf_env():
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL is not configured for live Risk Fusion tests.")

    _cleanup()
    db = SessionLocal()
    try:
        admin = user_repository.create_user(
            db,
            full_name="P9 RF Admin",
            email=TEST_EMAILS[0],
            hashed_password=hash_password("AdminPass123"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        off1 = user_repository.create_user(
            db,
            full_name="P9 RF Official 1",
            email=TEST_EMAILS[1],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        off2 = user_repository.create_user(
            db,
            full_name="P9 RF Official 2",
            email=TEST_EMAILS[2],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        cit = user_repository.create_user(
            db,
            full_name="P9 RF Citizen",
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


def test_phase9_migration_0007_registered_and_tables_exist():
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    revisions = [rev.revision for rev in script.walk_revisions()]
    assert "0007_risk_fusion_explain_audit" in revisions

    if engine is not None:
        tables = set(inspect(engine).get_table_names())
        assert {
            "risk_assessments",
            "risk_assessment_signals",
            "risk_signal_correlations",
            "audit_reviews",
        }.issubset(tables)


def test_risk_fusion_insufficient_data_does_not_assign_fake_low_risk(pg_rf_env):
    client, tokens = pg_rf_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}

    # Project missing timeline, budget=0, coordinates, contractor, authority, and evidence
    pid = _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}SPARSE",
            "project_name": "Sparse Incomplete Record",
            "project_category": "Road",
            "project_location": "Unknown Block",
            "district": "Mysuru",
            "state": "Karnataka",
            "sanctioned_amount": "0.00",
            "expenditure_amount": "0.00",
            "reported_progress": 0.0,
            "project_status": "Sanctioned",
        },
    )

    resp = client.get(f"/api/v1/risk-fusion/projects/{pid}", headers=admin_hdr)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["risk_classification"] == "INSUFFICIENT_DATA"
    assert data["overall_risk_score"] is None
    assert data["data_coverage_pct"] < 35.0
    assert data["confidence_level"] == "LOW"
    assert len(data["unavailable_dimensions"]) == 5
    assert len(data["missing_information"]) >= 4


def test_risk_fusion_six_engines_dedup_correlations_scoring_and_history(pg_rf_env):
    client, tokens = pg_rf_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}

    # Create 3 related projects so NetworkGuard, GeoTemporal, TerraVerify, FairCost, ProjectPulse, VisionVerify all trigger
    p1 = _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}HI01",
            "project_name": "Major Ring Road Widening",
            "project_category": "Road",
            "contractor_name": "MegaSpan Infra Ltd",
            "implementing_authority": "Urban Infrastructure Corp",
            "project_location": "Ring Road East",
            "district": "Bengaluru Urban",
            "state": "Karnataka",
            "latitude": 12.97160,
            "longitude": 77.59460,
            "sanctioned_amount": "100.00",
            "expenditure_amount": "120.00",
            "start_date": "2024-01-01",
            "expected_completion_date": "2025-01-01",
            "reported_progress": 55.0,
            "project_status": "in_progress",
        },
    )
    _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}HI02",
            "project_name": "Ring Road Culvert Twin",
            "project_category": "Road",
            "contractor_name": "MegaSpan Infra Ltd",
            "implementing_authority": "Urban Infrastructure Corp",
            "project_location": "Ring Road East",
            "district": "Bengaluru Urban",
            "state": "Karnataka",
            "latitude": 12.97170,
            "longitude": 77.59460,
            "sanctioned_amount": "90.00",
            "expenditure_amount": "110.00",
            "start_date": "2024-02-01",
            "expected_completion_date": "2025-02-01",
            "reported_progress": 40.0,
            "project_status": "in_progress",
        },
    )
    _create_project(
        client,
        admin_hdr,
        {
            "project_code": f"{CODE_PREFIX}HI03",
            "project_name": "Regional Highway Spur",
            "project_category": "Road",
            "contractor_name": "MegaSpan Infra Ltd",
            "implementing_authority": "Urban Infrastructure Corp",
            "project_location": "Outer Link",
            "district": "Mysuru",
            "state": "Karnataka",
            "latitude": 12.2958,
            "longitude": 76.6394,
            "sanctioned_amount": "80.00",
            "expenditure_amount": "30.00",
            "start_date": "2026-01-01",
            "expected_completion_date": "2027-06-01",
            "reported_progress": 35.0,
            "project_status": "in_progress",
        },
    )

    # 1. Evaluate v1
    v1_resp = client.get(f"/api/v1/risk-fusion/projects/{p1}", headers=admin_hdr)
    assert v1_resp.status_code == 200, v1_resp.text
    v1 = v1_resp.json()
    assert v1["version_number"] == 1
    assert v1["overall_risk_score"] is not None
    assert v1["risk_classification"] in {"HIGH", "CRITICAL"}
    assert v1["data_coverage_pct"] == 100.0
    assert v1["partial_coverage_disclosed"] is False
    assert set(v1["contributing_engines"]) == {
        "PROJECT_PULSE",
        "FAIR_COST",
        "GEO_TEMPORAL",
        "VISION_VERIFY",
        "NETWORK_GUARD",
        "TERRA_VERIFY",
    }
    # Deterministic engine signals keep confidence=None rather than fabricating values
    assert any(s["confidence"] is None for s in v1["signals"])
    # Duplicate exclusion prevented double-counting overlapping observations
    assert len(v1["duplicate_signals_excluded"]) >= 1
    # Cross-engine correlations detected (Financial+Progress, Evidence+Progress, Network+Financial, Geo+Network)
    corr_codes = {c["correlation_code"] for c in v1["correlated_groups"]}
    assert "FINANCIAL_PROGRESS_CORRELATION" in corr_codes
    assert "EVIDENCE_PROGRESS_CORRELATION" in corr_codes
    assert "NETWORK_FINANCIAL_CORRELATION" in corr_codes
    assert "GEOGRAPHICAL_NETWORK_CORRELATION" in corr_codes
    # Risk score and confidence remain strictly distinct
    assert v1["confidence_score"] != v1["overall_risk_score"]
    assert "not represent confirmed fraud" in v1["disclaimer"].lower()

    # 2. Refresh creates immutable v2 while preserving v1 in history
    v2_resp = client.post(f"/api/v1/risk-fusion/projects/{p1}/refresh", headers=admin_hdr)
    assert v2_resp.status_code == 200
    v2 = v2_resp.json()
    assert v2["version_number"] == 2
    assert v2["overall_risk_score"] == v1["overall_risk_score"]  # Deterministic consistency

    hist = client.get(f"/api/v1/risk-fusion/projects/{p1}/history", headers=admin_hdr).json()
    assert hist["total_versions"] == 2
    assert hist["items"][0]["version_number"] == 2
    assert hist["items"][0]["is_latest"] is True
    assert hist["items"][1]["version_number"] == 1
    assert hist["items"][1]["is_latest"] is False

    # 3. Portfolio summary, portfolio filter, dimensions config, correlations list
    summary = client.get("/api/v1/risk-fusion/summary", headers=admin_hdr).json()
    assert summary["total_projects"] == 3
    assert summary["high_priority_count"] >= 2

    portfolio = client.get("/api/v1/risk-fusion/portfolio?page=1&page_size=10", headers=admin_hdr).json()
    assert portfolio["total"] == 3

    dims = client.get("/api/v1/risk-fusion/dimensions", headers=admin_hdr).json()
    assert len(dims["dimensions"]) == 6
    assert sum(d["weight_pct"] for d in dims["dimensions"]) == 100.0

    corrs = client.get("/api/v1/risk-fusion/correlations", headers=admin_hdr).json()
    assert corrs["total"] >= 4


def test_risk_fusion_rbac_and_official_scoping(pg_rf_env):
    client, tokens = pg_rf_env
    off1_hdr = {"Authorization": f"Bearer {tokens['official1']}"}
    off2_hdr = {"Authorization": f"Bearer {tokens['official2']}"}
    cit_hdr = {"Authorization": f"Bearer {tokens['citizen']}"}

    pid = _create_project(
        client,
        off1_hdr,
        {
            "project_code": f"{CODE_PREFIX}RB1",
            "project_name": "Official One Water Line",
            "project_category": "Water",
            "project_location": "Zone 7",
            "district": "Udupi",
            "state": "Karnataka",
            "sanctioned_amount": "40.00",
            "expenditure_amount": "10.00",
            "reported_progress": 25.0,
            "project_status": "in_progress",
        },
    )

    for path in (
        "/api/v1/risk-fusion/summary",
        "/api/v1/risk-fusion/portfolio",
        "/api/v1/risk-fusion/dimensions",
        "/api/v1/risk-fusion/correlations",
        f"/api/v1/risk-fusion/projects/{pid}",
        f"/api/v1/risk-fusion/projects/{pid}/history",
    ):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=cit_hdr).status_code == 403

    assert client.post(f"/api/v1/risk-fusion/projects/{pid}/refresh").status_code == 401
    assert client.post(f"/api/v1/risk-fusion/projects/{pid}/refresh", headers=cit_hdr).status_code == 403

    assert client.get(f"/api/v1/risk-fusion/projects/{pid}", headers=off1_hdr).status_code == 200
    assert client.get(f"/api/v1/risk-fusion/projects/{pid}", headers=off2_hdr).status_code == 403
    assert client.post(f"/api/v1/risk-fusion/projects/{pid}/refresh", headers=off2_hdr).status_code == 403
    assert client.get(f"/api/v1/risk-fusion/projects/{pid}/history", headers=off2_hdr).status_code == 403
