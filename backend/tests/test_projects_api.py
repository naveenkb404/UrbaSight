"""Phase 4 Project Management API tests against live PostgreSQL 17."""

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
    "pytest-proj-admin@example.com",
    "pytest-proj-official@example.com",
    "pytest-proj-citizen@example.com",
)
TEST_CODE_PREFIX = "PTEST-"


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
def pg_project_env():
    """Provision isolated test accounts in live PostgreSQL and clean up afterward."""
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL is not configured for live PostgreSQL project tests.")

    _cleanup_test_records()
    db = SessionLocal()
    try:
        admin = user_repository.create_user(
            db,
            full_name="Pytest Admin",
            email=TEST_USER_EMAILS[0],
            hashed_password=hash_password("AdminTest123"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        official = user_repository.create_user(
            db,
            full_name="Pytest Official",
            email=TEST_USER_EMAILS[1],
            hashed_password=hash_password("OfficialTest123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        citizen = user_repository.create_user(
            db,
            full_name="Pytest Citizen",
            email=TEST_USER_EMAILS[2],
            hashed_password=hash_password("CitizenTest123"),
            role=UserRole.CITIZEN,
            is_active=True,
            is_verified=False,
        )
        tokens = {
            "admin": create_access_token(subject=admin.id, role=admin.role),
            "official": create_access_token(subject=official.id, role=official.role),
            "citizen": create_access_token(subject=citizen.id, role=citizen.role),
        }
        users = {"admin": admin, "official": official, "citizen": citizen}
    finally:
        db.close()

    try:
        yield TestClient(app), tokens, users
    finally:
        _cleanup_test_records()


def _sample_project_payload(code: str, **overrides) -> dict:
    payload = {
        "project_code": code,
        "project_name": f"Concrete Road Upgrade {code}",
        "description": "Four-lane arterial corridor with stormwater drainage.",
        "project_category": "Roadways & Urban Mobility",
        "contractor_name": "Apex InfraTech Ltd",
        "implementing_authority": "Coimbatore City Municipal Corporation",
        "project_location": "Sector 4, Gandhipuram",
        "latitude": "11.016800",
        "longitude": "76.955800",
        "district": "Coimbatore",
        "state": "Tamil Nadu",
        "city": "Coimbatore",
        "local_area": "Sector 4",
        "pincode": "641012",
        "sanctioned_amount": "48.50",
        "expenditure_amount": "12.25",
        "start_date": "2026-01-15",
        "expected_completion_date": "2026-12-31",
        "reported_progress": "25.00",
        "project_status": "In Progress",
    }
    payload.update(overrides)
    return payload


def test_phase4_project_schema_and_migration_registered():
    projects_table = Base.metadata.tables["projects"]
    assert {
        "contractor_name",
        "implementing_authority",
        "is_archived",
        "archived_at",
        "created_by_user_id",
    }.issubset(set(projects_table.columns.keys()))

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    revisions = [rev.revision for rev in script.walk_revisions()]
    assert "0003_extend_projects_phase4" in revisions


def test_project_creation_validation_duplicate_and_permissions(pg_project_env):
    client, tokens, users = pg_project_env

    # Unauthenticated rejected
    assert client.post("/api/v1/projects", json=_sample_project_payload("PTEST-001")).status_code == 401

    # Citizen rejected
    assert (
        client.post(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {tokens['citizen']}"},
            json=_sample_project_payload("PTEST-001"),
        ).status_code
        == 403
    )

    # Admin creates project (lowercase code normalized to uppercase)
    res = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
        json=_sample_project_payload("ptest-001"),
    )
    assert res.status_code == 201
    created = res.json()
    assert created["project_code"] == "PTEST-001"
    assert created["created_by_user_id"] == users["admin"].id
    assert created["is_archived"] is False

    # Duplicate project_code rejected
    dup = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
        json=_sample_project_payload("PTEST-001"),
    )
    assert dup.status_code == 409

    # Official can also create project
    off_res = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {tokens['official']}"},
        json=_sample_project_payload("PTEST-002", project_name="Water Supply Grid"),
    )
    assert off_res.status_code == 201
    assert off_res.json()["created_by_user_id"] == users["official"].id

    # Input validation rejections
    assert (
        client.post(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {tokens['admin']}"},
            json=_sample_project_payload("PTEST-BAD1", sanctioned_amount="-10.00"),
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {tokens['admin']}"},
            json=_sample_project_payload("PTEST-BAD2", reported_progress="105.00"),
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {tokens['admin']}"},
            json=_sample_project_payload("PTEST-BAD3", latitude="95.000000"),
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {tokens['admin']}"},
            json=_sample_project_payload("PTEST-BAD4", longitude=None),
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {tokens['admin']}"},
            json=_sample_project_payload(
                "PTEST-BAD5",
                start_date="2026-10-01",
                expected_completion_date="2026-05-01",
            ),
        ).status_code
        == 422
    )


def test_project_search_filter_sort_pagination_and_postgis_compatibility(pg_project_env):
    client, tokens, _users = pg_project_env

    fixtures = [
        _sample_project_payload(
            "PTEST-101",
            project_name="Solar Microgrid Alpha",
            project_category="Energy",
            state="Tamil Nadu",
            district="Coimbatore",
            sanctioned_amount="25.00",
        ),
        _sample_project_payload(
            "PTEST-102",
            project_name="Drainage Corridor Beta",
            project_category="Water & Drainage",
            state="Tamil Nadu",
            district="Chennai",
            city="Chennai",
            sanctioned_amount="90.00",
        ),
        _sample_project_payload(
            "PTEST-103",
            project_name="Ring Road Gamma",
            project_category="Roadways & Urban Mobility",
            state="Karnataka",
            district="Bengaluru Urban",
            city="Bengaluru",
            sanctioned_amount="60.00",
        ),
    ]
    created_ids = []
    for item in fixtures:
        r = client.post(
            "/api/v1/projects",
            headers={"Authorization": f"Bearer {tokens['admin']}"},
            json=item,
        )
        assert r.status_code == 201
        created_ids.append(r.json()["id"])

    # Search
    search_res = client.get(
        "/api/v1/projects?search=Solar",
        headers={"Authorization": f"Bearer {tokens['citizen']}"},
    )
    assert search_res.status_code == 200
    assert any(p["project_code"] == "PTEST-101" for p in search_res.json()["items"])

    # Filter by state & budget
    filt_res = client.get(
        "/api/v1/projects?state=Tamil%20Nadu&min_budget=50&search=PTEST-",
        headers={"Authorization": f"Bearer {tokens['official']}"},
    )
    assert filt_res.status_code == 200
    codes = [p["project_code"] for p in filt_res.json()["items"]]
    assert codes == ["PTEST-102"]

    # Sort ascending by sanctioned_amount & paginate
    page1 = client.get(
        "/api/v1/projects/public?search=PTEST-&sort_by=sanctioned_amount&sort_order=asc&page=1&page_size=2"
    )
    assert page1.status_code == 200
    p1_data = page1.json()
    assert p1_data["total"] == 3
    assert p1_data["total_pages"] == 2
    assert [p["project_code"] for p in p1_data["items"]] == ["PTEST-101", "PTEST-103"]
    # Public response hides internal administrative fields
    assert "created_by_user_id" not in p1_data["items"][0]
    assert "is_archived" not in p1_data["items"][0]

    page2 = client.get(
        "/api/v1/projects/public?search=PTEST-&sort_by=sanctioned_amount&sort_order=asc&page=2&page_size=2"
    )
    assert page2.status_code == 200
    assert [p["project_code"] for p in page2.json()["items"]] == ["PTEST-102"]

    # Individual retrieval & missing record 404
    single = client.get(f"/api/v1/projects/public/{created_ids[0]}")
    assert single.status_code == 200
    assert single.json()["project_code"] == "PTEST-101"
    assert client.get("/api/v1/projects/public/9999999").status_code == 404

    # Verify PostGIS SRID 4326 spatial compatibility directly in PostgreSQL 17
    db = SessionLocal()
    try:
        wkt = db.execute(
            text(
                "SELECT ST_AsText(ST_SetSRID(ST_MakePoint(longitude::double precision, latitude::double precision), 4326)) "
                "FROM projects WHERE project_code = 'PTEST-101'"
            )
        ).scalar()
        assert wkt == "POINT(76.9558 11.0168)"
    finally:
        db.close()


def test_project_update_ownership_and_safe_archival(pg_project_env):
    client, tokens, _users = pg_project_env

    # Admin creates PTEST-201, Official creates PTEST-202
    admin_proj = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
        json=_sample_project_payload("PTEST-201"),
    ).json()
    official_proj = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {tokens['official']}"},
        json=_sample_project_payload("PTEST-202"),
    ).json()

    # Citizen cannot update
    assert (
        client.patch(
            f"/api/v1/projects/{admin_proj['id']}",
            headers={"Authorization": f"Bearer {tokens['citizen']}"},
            json={"reported_progress": "50.00"},
        ).status_code
        == 403
    )

    # Official cannot update Admin-owned project
    assert (
        client.patch(
            f"/api/v1/projects/{admin_proj['id']}",
            headers={"Authorization": f"Bearer {tokens['official']}"},
            json={"reported_progress": "50.00"},
        ).status_code
        == 403
    )

    # Official CAN update their own project
    own_upd = client.patch(
        f"/api/v1/projects/{official_proj['id']}",
        headers={"Authorization": f"Bearer {tokens['official']}"},
        json={"reported_progress": "60.00", "project_status": "Under Verification"},
    )
    assert own_upd.status_code == 200
    assert own_upd.json()["reported_progress"] == "60.00"
    assert own_upd.json()["project_status"] == "Under Verification"

    # Admin CAN update Official's project
    admin_upd = client.patch(
        f"/api/v1/projects/{official_proj['id']}",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
        json={"reported_progress": "75.00"},
    )
    assert admin_upd.status_code == 200
    assert admin_upd.json()["reported_progress"] == "75.00"

    # Citizen and Official cannot archive
    assert (
        client.delete(
            f"/api/v1/projects/{official_proj['id']}",
            headers={"Authorization": f"Bearer {tokens['citizen']}"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/projects/{official_proj['id']}",
            headers={"Authorization": f"Bearer {tokens['official']}"},
        ).status_code
        == 403
    )

    # Admin archives project safely (soft-delete)
    arch = client.delete(
        f"/api/v1/projects/{official_proj['id']}",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
    )
    assert arch.status_code == 200
    assert arch.json()["is_archived"] is True
    assert arch.json()["archived_at"] is not None

    # Double archive rejected
    assert (
        client.delete(
            f"/api/v1/projects/{official_proj['id']}",
            headers={"Authorization": f"Bearer {tokens['admin']}"},
        ).status_code
        == 400
    )

    # Archived project cannot be modified
    assert (
        client.patch(
            f"/api/v1/projects/{official_proj['id']}",
            headers={"Authorization": f"Bearer {tokens['admin']}"},
            json={"reported_progress": "80.00"},
        ).status_code
        == 400
    )

    # Hidden from public & citizen, visible to admin with include_archived=true
    assert client.get(f"/api/v1/projects/public/{official_proj['id']}").status_code == 404
    assert (
        client.get(
            f"/api/v1/projects/{official_proj['id']}",
            headers={"Authorization": f"Bearer {tokens['citizen']}"},
        ).status_code
        == 404
    )
    cit_list = client.get(
        "/api/v1/projects?search=PTEST-202&include_archived=true",
        headers={"Authorization": f"Bearer {tokens['citizen']}"},
    )
    assert cit_list.status_code == 200
    assert cit_list.json()["total"] == 0

    admin_list = client.get(
        "/api/v1/projects?search=PTEST-202&include_archived=true",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
    )
    assert admin_list.status_code == 200
    assert admin_list.json()["total"] == 1
    assert admin_list.json()["items"][0]["is_archived"] is True


def test_citizen_and_public_endpoints_do_not_expose_internal_admin_fields(pg_project_env):
    """Preflight security check: Citizens and anonymous users cannot see internal administrative fields."""
    client, tokens, _users = pg_project_env

    created = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
        json=_sample_project_payload("PTEST-SEC1"),
    )
    assert created.status_code == 201
    pid = created.json()["id"]

    internal_fields = {"created_by_user_id", "is_archived", "archived_at", "contractor_name"}

    # Authenticated Citizen list & detail must omit internal administrative fields
    cit_list = client.get(
        "/api/v1/projects?search=PTEST-SEC1",
        headers={"Authorization": f"Bearer {tokens['citizen']}"},
    )
    assert cit_list.status_code == 200
    assert cit_list.json()["total"] == 1
    assert internal_fields.isdisjoint(set(cit_list.json()["items"][0].keys()))

    cit_detail = client.get(
        f"/api/v1/projects/{pid}",
        headers={"Authorization": f"Bearer {tokens['citizen']}"},
    )
    assert cit_detail.status_code == 200
    assert internal_fields.isdisjoint(set(cit_detail.json().keys()))

    # Anonymous public endpoints must omit internal administrative fields
    pub_list = client.get("/api/v1/projects/public?search=PTEST-SEC1")
    assert pub_list.status_code == 200
    assert internal_fields.isdisjoint(set(pub_list.json()["items"][0].keys()))

    pub_detail = client.get(f"/api/v1/projects/public/{pid}")
    assert pub_detail.status_code == 200
    assert internal_fields.isdisjoint(set(pub_detail.json().keys()))

    # Admin & Official still receive full administrative fields
    for role_key in ("admin", "official"):
        priv_detail = client.get(
            f"/api/v1/projects/{pid}",
            headers={"Authorization": f"Bearer {tokens[role_key]}"},
        )
        assert priv_detail.status_code == 200
        body = priv_detail.json()
        assert "created_by_user_id" in body
        assert "is_archived" in body
        assert "contractor_name" in body
