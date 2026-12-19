"""Phase 9 ExplainAudit AI tests against live PostgreSQL 17."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.user import UserRole
from app.repositories import user_repository

TEST_EMAILS = (
    "pytest-p9ea-admin@example.com",
    "pytest-p9ea-official1@example.com",
    "pytest-p9ea-official2@example.com",
    "pytest-p9ea-citizen@example.com",
)
CODE_PREFIX = "P9EA-"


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
def pg_ea_env():
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL is not configured for live ExplainAudit tests.")

    _cleanup()
    db = SessionLocal()
    try:
        admin = user_repository.create_user(
            db,
            full_name="P9 EA Admin",
            email=TEST_EMAILS[0],
            hashed_password=hash_password("AdminPass123"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        off1 = user_repository.create_user(
            db,
            full_name="P9 EA Official 1",
            email=TEST_EMAILS[1],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        off2 = user_repository.create_user(
            db,
            full_name="P9 EA Official 2",
            email=TEST_EMAILS[2],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        cit = user_repository.create_user(
            db,
            full_name="P9 EA Citizen",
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


def test_explain_audit_explanation_recommendations_timeline_and_human_reviews(pg_ea_env):
    client, tokens = pg_ea_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}
    off1_hdr = {"Authorization": f"Bearer {tokens['official1']}"}
    off2_hdr = {"Authorization": f"Bearer {tokens['official2']}"}
    cit_hdr = {"Authorization": f"Bearer {tokens['citizen']}"}

    pid = _create_project(
        client,
        off1_hdr,
        {
            "project_code": f"{CODE_PREFIX}001",
            "project_name": "Municipal Drainage Rehabilitation",
            "project_category": "Water",
            "contractor_name": "Deccan Hydro Works",
            "implementing_authority": "Municipal Water Board",
            "project_location": "Ward 14",
            "district": "Bengaluru Urban",
            "state": "Karnataka",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "sanctioned_amount": "50.00",
            "expenditure_amount": "65.00",
            "start_date": "2024-01-01",
            "expected_completion_date": "2025-01-01",
            "reported_progress": 55.0,
            "project_status": "in_progress",
        },
    )

    # 1. Full ExplainAudit dossier + explanation + recommendations
    dossier_resp = client.get(f"/api/v1/explain-audit/projects/{pid}", headers=off1_hdr)
    assert dossier_resp.status_code == 200, dossier_resp.text
    dossier = dossier_resp.json()
    initial_score = dossier["assessment"]["overall_risk_score"]
    assert initial_score is not None

    expl = client.get(f"/api/v1/explain-audit/projects/{pid}/explanation", headers=off1_hdr).json()
    assert expl["explanation_method"] == "DETERMINISTIC_TEMPLATE_V1"
    assert expl["project_code"] == f"{CODE_PREFIX}001"
    assert len(expl["main_contributing_dimensions"]) == 6
    assert len(expl["supporting_evidence"]) >= 1
    assert len(expl["missing_information"]) >= 1  # No photographic evidence or DEM yet

    recs = client.get(f"/api/v1/explain-audit/projects/{pid}/recommendations", headers=off1_hdr).json()
    assert len(recs["recommendations"]) >= 2
    assert all(r["source_engines"] for r in recs["recommendations"])

    # Initial timeline has only 1 assessment -> INSUFFICIENT_HISTORY
    tl_initial = client.get(f"/api/v1/explain-audit/projects/{pid}/timeline", headers=off1_hdr).json()
    assert tl_initial["history_status"] == "INSUFFICIENT_HISTORY"
    assert tl_initial["assessment_versions_count"] == 1

    # 2. Controlled Human Review: short rationale (<10 chars) rejected -> 422
    bad_rev = client.post(
        f"/api/v1/explain-audit/projects/{pid}/reviews",
        headers=off1_hdr,
        json={"review_status": "UNDER_INVESTIGATION", "rationale": "Too short"},
    )
    assert bad_rev.status_code == 422

    # Valid human review created by Official 1
    rev = client.post(
        f"/api/v1/explain-audit/projects/{pid}/reviews",
        headers=off1_hdr,
        json={
            "review_status": "UNDER_INVESTIGATION",
            "rationale": "Expenditure exceeds sanctioned cap; requesting measurement book and vouchers.",
            "investigation_notes": "Assigned to district technical audit team.",
            "flagged_finding_ids": [expl["highest_impact_signals"][0]["signal_id"]],
            "requested_documentation": "Stage 3 measurement book and revised administrative sanction.",
        },
    )
    assert rev.status_code == 201, rev.text
    rev_data = rev.json()
    assert rev_data["reviewer_name"] == "P9 EA Official 1"
    assert rev_data["reviewer_role"] == "official"
    assert rev_data["review_status"] == "UNDER_INVESTIGATION"

    # Human review MUST NOT modify the automated risk score!
    after_rev = client.get(f"/api/v1/risk-fusion/projects/{pid}", headers=off1_hdr).json()
    assert after_rev["overall_risk_score"] == initial_score

    # Official 2 cannot update Official 1's review (403); Official 1 and Admin can update (200)
    assert (
        client.patch(
            f"/api/v1/explain-audit/reviews/{rev_data['id']}",
            headers=off2_hdr,
            json={"review_status": "CLOSED", "rationale": "Unauthorized modification attempt."},
        ).status_code
        == 403
    )

    upd = client.patch(
        f"/api/v1/explain-audit/reviews/{rev_data['id']}",
        headers=admin_hdr,
        json={
            "review_status": "ADDITIONAL_INFORMATION_REQUIRED",
            "rationale": "Supervisor reviewed dossier and requested verified site photographs.",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["review_status"] == "ADDITIONAL_INFORMATION_REQUIRED"

    # 3. Update project to resolve cost overrun, refresh Risk Fusion, verify timeline shows AVAILABLE & both actor types
    patch_proj = client.patch(
        f"/api/v1/projects/{pid}",
        headers=admin_hdr,
        json={"expenditure_amount": "35.00", "reported_progress": 85.0},
    )
    assert patch_proj.status_code == 200
    assert client.post(f"/api/v1/risk-fusion/projects/{pid}/refresh", headers=admin_hdr).status_code == 200

    tl_after = client.get(f"/api/v1/explain-audit/projects/{pid}/timeline", headers=admin_hdr).json()
    assert tl_after["history_status"] == "AVAILABLE"
    assert tl_after["assessment_versions_count"] == 2
    actor_types = {e["actor_type"] for e in tl_after["events"]}
    assert actor_types == {"AUTOMATED_ANALYTICS", "HUMAN_REVIEWER"}

    # 4. RBAC: Anonymous (401), Public Citizen (403), Official 2 (403)
    for path in (
        f"/api/v1/explain-audit/projects/{pid}",
        f"/api/v1/explain-audit/projects/{pid}/explanation",
        f"/api/v1/explain-audit/projects/{pid}/recommendations",
        f"/api/v1/explain-audit/projects/{pid}/timeline",
        f"/api/v1/explain-audit/projects/{pid}/reviews",
    ):
        assert client.get(path).status_code == 401
        assert client.get(path, headers=cit_hdr).status_code == 403
        assert client.get(path, headers=off2_hdr).status_code == 403
