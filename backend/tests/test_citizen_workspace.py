"""Stage B Citizen Workspace API & Ownership Isolation tests against live PostgreSQL 17."""

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import settings
from app.core.database import Base, SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.user import UserRole
from app.repositories import user_repository

TEST_USER_EMAILS = (
    "pytest-ctz-admin@example.com",
    "pytest-ctz-a@example.com",
    "pytest-ctz-b@example.com",
)
TEST_CODE_PREFIX = "CTZ-"


def _cleanup_test_records() -> None:
    if SessionLocal is None:
        return
    db = SessionLocal()
    try:
        db.execute(
            text("DELETE FROM projects WHERE project_code LIKE :prefix"),
            {"prefix": f"{TEST_CODE_PREFIX}%"},
        )
        db.execute(
            text("DELETE FROM users WHERE email IN (:e1, :e2, :e3)"),
            {
                "e1": TEST_USER_EMAILS[0],
                "e2": TEST_USER_EMAILS[1],
                "e3": TEST_USER_EMAILS[2],
            },
        )
        db.commit()
    finally:
        db.close()


@pytest.fixture()
def pg_citizen_env():
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL is not configured for live PostgreSQL citizen tests.")

    _cleanup_test_records()
    db = SessionLocal()
    try:
        admin = user_repository.create_user(
            db,
            full_name="Pytest Citizen Admin",
            email=TEST_USER_EMAILS[0],
            hashed_password=hash_password("AdminTest123"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        citizen_a = user_repository.create_user(
            db,
            full_name="Pytest Citizen A",
            email=TEST_USER_EMAILS[1],
            hashed_password=hash_password("CitizenATest123"),
            role=UserRole.CITIZEN,
            is_active=True,
            is_verified=False,
        )
        citizen_b = user_repository.create_user(
            db,
            full_name="Pytest Citizen B",
            email=TEST_USER_EMAILS[2],
            hashed_password=hash_password("CitizenBTest123"),
            role=UserRole.CITIZEN,
            is_active=True,
            is_verified=False,
        )
        tokens = {
            "admin": create_access_token(subject=admin.id, role=admin.role),
            "citizen_a": create_access_token(subject=citizen_a.id, role=citizen_a.role),
            "citizen_b": create_access_token(subject=citizen_b.id, role=citizen_b.role),
        }
        users = {"admin": admin, "citizen_a": citizen_a, "citizen_b": citizen_b}
    finally:
        db.close()

    with TestClient(app) as client:
        yield {"client": client, "tokens": tokens, "users": users}

    _cleanup_test_records()


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_citizen_tables_registered_and_migration_present():
    assert "citizen_preferences" in Base.metadata.tables
    assert "citizen_saved_projects" in Base.metadata.tables

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    revisions = [rev.revision for rev in script.walk_revisions()]
    assert "0008_citizen_workspace" in revisions


def test_citizen_endpoints_require_authentication(client: TestClient):
    assert client.get("/api/v1/citizen/dashboard").status_code == 401
    assert client.get("/api/v1/citizen/preferences").status_code == 401
    assert client.put("/api/v1/citizen/preferences", json={"state": "Maharashtra"}).status_code == 401
    assert client.get("/api/v1/citizen/saved-projects").status_code == 401
    assert client.post("/api/v1/citizen/saved-projects/1").status_code == 401
    assert client.delete("/api/v1/citizen/saved-projects/1").status_code == 401
    assert client.get("/api/v1/citizen/alerts").status_code == 401
    assert client.post("/api/v1/citizen/alerts/mark-read").status_code == 401


def test_citizen_workspace_lifecycle_ownership_and_boundaries(pg_citizen_env):
    client: TestClient = pg_citizen_env["client"]
    admin_hdr = _auth(pg_citizen_env["tokens"]["admin"])
    ctz_a_hdr = _auth(pg_citizen_env["tokens"]["citizen_a"])
    ctz_b_hdr = _auth(pg_citizen_env["tokens"]["citizen_b"])

    # Admin creates two active projects in distinct localities
    p1_resp = client.post(
        "/api/v1/projects",
        headers=admin_hdr,
        json={
            "project_code": "CTZ-001",
            "project_name": "Civic Water Pipeline Upgrade",
            "description": "Upgrading potable water supply lines.",
            "project_category": "Water Supply",
            "contractor_name": "Internal Secret Contractor Pvt Ltd",
            "implementing_authority": "Municipal Water Board",
            "project_location": "Ward 12 Shivajinagar",
            "latitude": "18.530800",
            "longitude": "73.847500",
            "district": "Pune",
            "state": "Maharashtra",
            "city": "Pune",
            "local_area": "Shivajinagar",
            "pincode": "411005",
            "sanctioned_amount": "5500000.00",
            "expenditure_amount": "2200000.00",
            "reported_progress": "42.00",
            "project_status": "In Progress",
        },
    )
    assert p1_resp.status_code == 201, p1_resp.text
    p1_id = p1_resp.json()["id"]

    p2_resp = client.post(
        "/api/v1/projects",
        headers=admin_hdr,
        json={
            "project_code": "CTZ-002",
            "project_name": "Rural Primary Health Centre Wing",
            "project_category": "Healthcare",
            "contractor_name": "Internal Health Builders",
            "implementing_authority": "District Health Dept",
            "project_location": "Block C Sector 4",
            "district": "Jaipur",
            "state": "Rajasthan",
            "city": "Jaipur",
            "sanctioned_amount": "4200000.00",
            "expenditure_amount": "1500000.00",
            "reported_progress": "30.00",
            "project_status": "In Progress",
        },
    )
    assert p2_resp.status_code == 201, p2_resp.text
    p2_id = p2_resp.json()["id"]

    # Default empty dashboard and zero fabricated alerts
    empty_dash = client.get("/api/v1/citizen/dashboard", headers=ctz_a_hdr)
    assert empty_dash.status_code == 200
    dash_body = empty_dash.json()
    assert dash_body["saved_count"] == 0
    assert dash_body["locality_projects_total"] == 0
    assert dash_body["recent_alerts"] == []
    assert dash_body["unread_alerts_count"] == 0

    # Citizen A saves locality preferences for Pune, Maharashtra
    pref_resp = client.put(
        "/api/v1/citizen/preferences",
        headers=ctz_a_hdr,
        json={
            "state": "Maharashtra",
            "district": "Pune",
            "preferred_categories": ["Water Supply"],
        },
    )
    assert pref_resp.status_code == 200
    assert pref_resp.json()["district"] == "Pune"
    assert pref_resp.json()["preferred_categories"] == ["Water Supply"]

    # Citizen A bookmarks p2 (idempotent on second save)
    save1 = client.post(f"/api/v1/citizen/saved-projects/{p2_id}", headers=ctz_a_hdr)
    assert save1.status_code == 200
    assert save1.json()["saved"] is True

    save2 = client.post(f"/api/v1/citizen/saved-projects/{p2_id}", headers=ctz_a_hdr)
    assert save2.status_code == 200
    assert save2.json()["saved"] is True

    # Citizen A sees p1 in locality matches, p2 in saved, and real alerts for both
    populated_dash = client.get("/api/v1/citizen/dashboard", headers=ctz_a_hdr)
    assert populated_dash.status_code == 200
    d_json = populated_dash.json()
    assert d_json["saved_count"] == 1
    assert d_json["saved_projects"][0]["project_id"] == p2_id
    # Public boundary: no internal contractor_name or created_by_user_id
    assert "contractor_name" not in d_json["saved_projects"][0]["project"]
    assert "created_by_user_id" not in d_json["saved_projects"][0]["project"]
    assert "is_archived" not in d_json["saved_projects"][0]["project"]
    assert any(p["id"] == p1_id for p in d_json["locality_projects"])
    assert not any(p["id"] == p2_id for p in d_json["locality_projects"])
    assert d_json["unread_alerts_count"] >= 2

    # Mark alerts read transitions unread_count to 0
    mark_resp = client.post("/api/v1/citizen/alerts/mark-read", headers=ctz_a_hdr)
    assert mark_resp.status_code == 200
    assert mark_resp.json()["unread_count"] == 0
    assert mark_resp.json()["last_alerts_read_at"] is not None

    # Ownership isolation: Citizen B sees empty preferences/saved and cannot remove Citizen A's saved project
    b_saved = client.get("/api/v1/citizen/saved-projects", headers=ctz_b_hdr)
    assert b_saved.status_code == 200
    assert b_saved.json()["total"] == 0

    b_pref = client.get("/api/v1/citizen/preferences", headers=ctz_b_hdr)
    assert b_pref.status_code == 200
    assert b_pref.json()["district"] is None

    b_del = client.delete(f"/api/v1/citizen/saved-projects/{p2_id}", headers=ctz_b_hdr)
    assert b_del.status_code == 404

    # Citizen A's bookmark is still intact
    a_saved = client.get("/api/v1/citizen/saved-projects", headers=ctz_a_hdr)
    assert a_saved.json()["total"] == 1

    # Archiving p2 hides it from saved list and rejects saving it
    archive_resp = client.delete(f"/api/v1/projects/{p2_id}", headers=admin_hdr)
    assert archive_resp.status_code == 200
    assert client.get("/api/v1/citizen/saved-projects", headers=ctz_a_hdr).json()["total"] == 0
    assert client.post(f"/api/v1/citizen/saved-projects/{p2_id}", headers=ctz_b_hdr).status_code == 404

    # Citizen A removes saved p2 record cleanly (row still exists in join table until deleted)
    del_a = client.delete(f"/api/v1/citizen/saved-projects/{p2_id}", headers=ctz_a_hdr)
    assert del_a.status_code == 200
    assert del_a.json()["saved"] is False

    # Privileged boundaries remain strictly enforced for Citizens
    assert client.get(f"/api/v1/risk-fusion/projects/{p1_id}", headers=ctz_a_hdr).status_code == 403
    assert client.get(f"/api/v1/explain-audit/projects/{p1_id}", headers=ctz_a_hdr).status_code == 403
    assert client.get("/api/v1/auth/users", headers=ctz_a_hdr).status_code == 403
