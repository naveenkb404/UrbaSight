"""Phase 5 ProjectPulse AI and FairCost AI tests against live PostgreSQL 17."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.project import Project
from app.models.user import UserRole
from app.repositories import user_repository
from app.services import fair_cost_service, project_pulse_service

TEST_EMAILS = (
    "pytest-p5-admin@example.com",
    "pytest-p5-official@example.com",
    "pytest-p5-citizen@example.com",
)
CODE_PREFIX = "P5TEST-"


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
def pg_p5_env():
    """Provision isolated Phase 5 test users in PostgreSQL 17 and clean up afterward."""
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL is not configured for live PostgreSQL analytics tests.")

    _cleanup()
    db = SessionLocal()
    try:
        admin = user_repository.create_user(
            db,
            full_name="P5 Admin",
            email=TEST_EMAILS[0],
            hashed_password=hash_password("AdminPass123"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        official = user_repository.create_user(
            db,
            full_name="P5 Official",
            email=TEST_EMAILS[1],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        citizen = user_repository.create_user(
            db,
            full_name="P5 Citizen",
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


def _make_model(**overrides) -> Project:
    now = datetime.now(timezone.utc)
    defaults = dict(
        id=999,
        project_code="UNIT-1",
        project_name="Unit Test Road",
        project_category="Roadways",
        project_location="Sector 1",
        district="Coimbatore",
        state="Tamil Nadu",
        sanctioned_amount=Decimal("100.00"),
        expenditure_amount=Decimal("40.00"),
        start_date=date(2026, 1, 1),
        expected_completion_date=date(2026, 12, 31),
        reported_progress=Decimal("50.00"),
        project_status="In Progress",
        is_archived=False,
        created_at=now,
        updated_at=now,
    )
    defaults.update(overrides)
    return Project(**defaults)


def test_project_pulse_deterministic_conditions_and_missing_data():
    ref_date = date(2026, 7, 2)  # Mid-year (~50% elapsed)

    # 1. On track
    on_track = project_pulse_service.analyze_project(
        _make_model(reported_progress=Decimal("50.00"), expenditure_amount=Decimal("45.00")),
        reference_date=ref_date,
    )
    assert on_track.timeline_condition == "ON_TRACK"
    assert on_track.risk_severity == "LOW"
    assert on_track.health_indicator == "HEALTHY"
    assert on_track.expected_progress is not None

    # 2. Severely delayed + spend divergence
    delayed = project_pulse_service.analyze_project(
        _make_model(reported_progress=Decimal("15.00"), expenditure_amount=Decimal("80.00")),
        reference_date=ref_date,
    )
    assert delayed.timeline_condition == "SEVERELY_DELAYED"
    assert delayed.risk_severity == "HIGH"
    codes = {i.code for i in delayed.risk_indicators}
    assert "PROGRESS_BEHIND_SCHEDULE" in codes
    assert "PROGRESS_SPEND_DIVERGENCE" in codes
    assert len(delayed.recommended_actions) >= 2

    # 3. Overdue past deadline
    overdue = project_pulse_service.analyze_project(
        _make_model(
            expected_completion_date=date(2026, 4, 1),
            reported_progress=Decimal("40.00"),
        ),
        reference_date=ref_date,
    )
    assert overdue.timeline_condition == "OVERDUE"
    assert overdue.risk_severity == "CRITICAL"
    assert any(i.code == "DEADLINE_EXCEEDED" for i in overdue.risk_indicators)

    # 4. Approaching deadline with low progress
    approaching = project_pulse_service.analyze_project(
        _make_model(
            expected_completion_date=date(2026, 7, 20),
            reported_progress=Decimal("55.00"),
        ),
        reference_date=ref_date,
    )
    assert approaching.timeline_condition == "DEADLINE_APPROACHING"
    assert any(i.code == "DEADLINE_APPROACHING_LOW_PROGRESS" for i in approaching.risk_indicators)

    # 5. Missing schedule dates -> INSUFFICIENT_DATA, no fabricated expected_progress
    missing = project_pulse_service.analyze_project(
        _make_model(
            start_date=None,
            expected_completion_date=None,
            reported_progress=Decimal("30.00"),
            expenditure_amount=Decimal("25.00"),
        ),
        reference_date=ref_date,
    )
    assert missing.timeline_condition == "INSUFFICIENT_DATA"
    assert missing.expected_progress is None
    assert missing.health_score is None
    assert any(i.code == "TIMELINE_INSUFFICIENT_DATA" for i in missing.risk_indicators)

    # 6. Stalled / inactive record
    stalled_time = datetime.now(timezone.utc) - timedelta(days=65)
    stalled = project_pulse_service.analyze_project(
        _make_model(
            reported_progress=Decimal("52.00"),
            updated_at=stalled_time,
        ),
        reference_date=ref_date,
    )
    assert stalled.timeline_condition == "STALLED"
    assert any(i.code == "PROGRESS_STALLED_INACTIVE" for i in stalled.risk_indicators)


def test_fair_cost_deterministic_calculations_overruns_and_peers():
    # 1. Normal with insufficient peers
    p_normal = _make_model(
        sanctioned_amount=Decimal("50.00"),
        expenditure_amount=Decimal("25.00"),
        reported_progress=Decimal("50.00"),
    )
    res_norm = fair_cost_service.analyze_project(p_normal, category_peers=[p_normal])
    assert res_norm.remaining_budget == Decimal("25.00")
    assert res_norm.expenditure_utilization_pct == Decimal("50.00")
    assert res_norm.budget_variance == Decimal("-25.00")
    assert res_norm.risk_classification == "NORMAL"
    assert res_norm.category_benchmark.peer_comparison_status == "INSUFFICIENT_PEERS"

    # 2. Cost overrun (>20%)
    p_over = _make_model(
        sanctioned_amount=Decimal("50.00"),
        expenditure_amount=Decimal("65.00"),
        reported_progress=Decimal("40.00"),
    )
    res_over = fair_cost_service.analyze_project(p_over, category_peers=[p_over])
    assert res_over.remaining_budget == Decimal("-15.00")
    assert res_over.budget_variance == Decimal("15.00")
    assert res_over.budget_variance_pct == Decimal("30.00")
    assert res_over.risk_classification == "HIGH_COST_ANOMALY"
    codes = {i.code for i in res_over.risk_indicators}
    assert "COST_OVERRUN" in codes
    assert "HIGH_UTILIZATION_LOW_PROGRESS" in codes
    assert "not proof of fraud" in res_over.analysis_disclaimer.lower()

    # 3. Zero sanctioned budget with zero expenditure -> INSUFFICIENT_DATA
    p_zero = _make_model(sanctioned_amount=Decimal("0.00"), expenditure_amount=Decimal("0.00"))
    res_zero = fair_cost_service.analyze_project(p_zero, category_peers=[p_zero])
    assert res_zero.risk_classification == "INSUFFICIENT_DATA"
    assert res_zero.expenditure_utilization_pct is None

    # 4. Expenditure without sanctioned budget -> CRITICAL / HIGH_COST_ANOMALY
    p_unsanctioned = _make_model(sanctioned_amount=Decimal("0.00"), expenditure_amount=Decimal("12.00"))
    res_uns = fair_cost_service.analyze_project(p_unsanctioned, category_peers=[p_unsanctioned])
    assert res_uns.risk_classification == "HIGH_COST_ANOMALY"
    assert any(i.code == "EXPENDITURE_WITHOUT_SANCTIONED_BUDGET" for i in res_uns.risk_indicators)

    # 5. Category peer outlier detection
    p1 = _make_model(id=1, sanctioned_amount=Decimal("40.00"))
    p2 = _make_model(id=2, sanctioned_amount=Decimal("42.00"))
    p_outlier = _make_model(id=3, sanctioned_amount=Decimal("120.00"), expenditure_amount=Decimal("40.00"))
    res_out = fair_cost_service.analyze_project(p_outlier, category_peers=[p1, p2, p_outlier])
    assert res_out.category_benchmark.peer_comparison_status == "AVAILABLE"
    assert res_out.category_benchmark.peer_count == 3
    assert any(i.code == "UNUSUAL_CATEGORY_ALLOCATION" for i in res_out.risk_indicators)


def test_phase5_live_endpoints_rbac_and_public_restrictions(pg_p5_env):
    client, tokens = pg_p5_env

    # Create two live PostgreSQL projects in the same category for peer benchmarking
    p1 = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
        json={
            "project_code": "P5TEST-01",
            "project_name": "MPLADS School Block A",
            "project_category": "Education-P5Test",
            "project_location": "RS Puram",
            "district": "Coimbatore",
            "state": "Tamil Nadu",
            "sanctioned_amount": "50.00",
            "expenditure_amount": "62.50",
            "start_date": "2025-01-01",
            "expected_completion_date": "2026-06-01",
            "reported_progress": "40.00",
            "project_status": "In Progress",
        },
    )
    assert p1.status_code == 201
    p1_id = p1.json()["id"]

    p2 = client.post(
        "/api/v1/projects",
        headers={"Authorization": f"Bearer {tokens['official']}"},
        json={
            "project_code": "P5TEST-02",
            "project_name": "MPLADS School Block B",
            "project_category": "Education-P5Test",
            "project_location": "Peelamedu",
            "district": "Coimbatore",
            "state": "Tamil Nadu",
            "sanctioned_amount": "48.00",
            "expenditure_amount": "24.00",
            "start_date": "2026-01-01",
            "expected_completion_date": "2027-06-01",
            "reported_progress": "50.00",
            "project_status": "In Progress",
        },
    )
    assert p2.status_code == 201
    p2_id = p2.json()["id"]

    # Anonymous rejected from privileged endpoints (401)
    assert client.get("/api/v1/project-pulse/summary").status_code == 401
    assert client.get(f"/api/v1/project-pulse/projects/{p1_id}").status_code == 401
    assert client.get("/api/v1/fair-cost/summary").status_code == 401
    assert client.get(f"/api/v1/fair-cost/projects/{p1_id}").status_code == 401

    # Public Citizen rejected from privileged endpoints (403)
    cit_headers = {"Authorization": f"Bearer {tokens['citizen']}"}
    assert client.get("/api/v1/project-pulse/summary", headers=cit_headers).status_code == 403
    assert client.get(f"/api/v1/project-pulse/projects/{p1_id}", headers=cit_headers).status_code == 403
    assert client.get("/api/v1/fair-cost/summary", headers=cit_headers).status_code == 403
    assert client.get(f"/api/v1/fair-cost/projects/{p1_id}", headers=cit_headers).status_code == 403

    # Admin & Official access live PostgreSQL ProjectPulse & FairCost endpoints
    for role in ("admin", "official"):
        hdrs = {"Authorization": f"Bearer {tokens[role]}"}
        pulse_sum = client.get("/api/v1/project-pulse/summary?category=Education-P5Test", headers=hdrs)
        assert pulse_sum.status_code == 200
        assert pulse_sum.json()["total_projects_analyzed"] == 2

        pulse_det = client.get(f"/api/v1/project-pulse/projects/{p1_id}?as_of_date=2026-12-18", headers=hdrs)
        assert pulse_det.status_code == 200
        assert pulse_det.json()["timeline_condition"] == "OVERDUE"
        assert pulse_det.json()["risk_severity"] == "CRITICAL"

        fc_sum = client.get("/api/v1/fair-cost/summary?category=Education-P5Test", headers=hdrs)
        assert fc_sum.status_code == 200
        assert fc_sum.json()["overrun_project_count"] == 1

        fc_det = client.get(f"/api/v1/fair-cost/projects/{p1_id}", headers=hdrs)
        assert fc_det.status_code == 200
        assert fc_det.json()["risk_classification"] == "HIGH_COST_ANOMALY"
        assert fc_det.json()["category_benchmark"]["peer_comparison_status"] == "AVAILABLE"
        assert fc_det.json()["category_benchmark"]["peer_count"] == 2

    # Public transparency analytics endpoints work without leaking internal fields
    pub_pulse = client.get(f"/api/v1/project-pulse/public/projects/{p2_id}")
    assert pub_pulse.status_code == 200
    assert "recommended_actions" not in pub_pulse.json()
    assert "data_references" not in pub_pulse.json()

    pub_fc = client.get(f"/api/v1/fair-cost/public/projects/{p2_id}")
    assert pub_fc.status_code == 200
    assert "recommended_actions" not in pub_fc.json()
    assert "supporting_data_references" not in pub_fc.json()

    # Archiving hides project from public analytics endpoints (404)
    assert client.delete(
        f"/api/v1/projects/{p2_id}",
        headers={"Authorization": f"Bearer {tokens['admin']}"},
    ).status_code == 200
    assert client.get(f"/api/v1/project-pulse/public/projects/{p2_id}").status_code == 404
    assert client.get(f"/api/v1/fair-cost/public/projects/{p2_id}").status_code == 404
