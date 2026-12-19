"""Stage F Cross-Portal Security, Provenance, Notification Isolation & Immutability Regression Tests."""

from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
import pyotp
import pytest
from sqlalchemy import delete, select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.main import app
from app.models.citizen import CitizenPreference, CitizenSavedProject
from app.models.officer_auth import (
    MFARecoveryCode,
    OfficerApplicationStatus,
    SecurityAuditLog,
    UserMFA,
    UserSession,
)
from app.models.project import Project
from app.models.risk_fusion import (
    AuditReview,
    RiskAssessment,
    RiskAssessmentSignal,
    RiskSignalCorrelation,
)
from app.models.user import User, UserRole
from app.services import mfa_service, session_service

TEST_PREFIX = "stgf.reg."
TEST_CODE = "STGF-PROV-01"


def _cleanup() -> None:
    db = SessionLocal()
    try:
        proj_ids = list(db.scalars(select(Project.id).where(Project.project_code == TEST_CODE)).all())
        user_ids = list(db.scalars(select(User.id).where(User.email.like(f"{TEST_PREFIX}%"))).all())

        if proj_ids:
            assess_ids = list(
                db.scalars(select(RiskAssessment.id).where(RiskAssessment.project_id.in_(proj_ids))).all()
            )
            if assess_ids:
                db.execute(delete(RiskAssessmentSignal).where(RiskAssessmentSignal.assessment_id.in_(assess_ids)))
                db.execute(delete(RiskSignalCorrelation).where(RiskSignalCorrelation.assessment_id.in_(assess_ids)))
            db.execute(delete(AuditReview).where(AuditReview.project_id.in_(proj_ids)))
            db.execute(delete(RiskAssessment).where(RiskAssessment.project_id.in_(proj_ids)))
            db.execute(delete(CitizenSavedProject).where(CitizenSavedProject.project_id.in_(proj_ids)))
            db.execute(delete(Project).where(Project.id.in_(proj_ids)))

        if user_ids:
            db.execute(delete(CitizenSavedProject).where(CitizenSavedProject.user_id.in_(user_ids)))
            db.execute(delete(CitizenPreference).where(CitizenPreference.user_id.in_(user_ids)))
            db.execute(delete(MFARecoveryCode).where(MFARecoveryCode.user_id.in_(user_ids)))
            db.execute(delete(UserMFA).where(UserMFA.user_id.in_(user_ids)))
            db.execute(delete(UserSession).where(UserSession.user_id.in_(user_ids)))
            db.execute(
                delete(SecurityAuditLog).where(
                    (SecurityAuditLog.actor_user_id.in_(user_ids))
                    | (SecurityAuditLog.target_user_id.in_(user_ids))
                )
            )
            db.execute(delete(User).where(User.id.in_(user_ids)))
        db.commit()
    finally:
        db.close()


def _make_user(
    db,
    *,
    email: str,
    role: str,
    officer_status: str | None = None,
    mfa_required: bool = False,
    enable_mfa: bool = False,
    jurisdiction_state: str | None = None,
    jurisdiction_district: str | None = None,
) -> tuple[int, dict[str, str]]:
    user = User(
        full_name=f"Stage F {email.split('@')[0]}",
        email=email,
        hashed_password=hash_password("StageFPass123!"),
        role=role,
        is_active=True,
        is_verified=True,
        officer_status=officer_status,
        mfa_required=mfa_required,
        jurisdiction_state=jurisdiction_state,
        jurisdiction_district=jurisdiction_district,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    if enable_mfa:
        db.add(
            UserMFA(
                user_id=user.id,
                encrypted_secret=mfa_service.encrypt_totp_secret(pyotp.random_base32()),
                is_enabled=True,
                enrolled_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
    _s, tok = session_service.create_session_and_token(db, user=user, mfa_verified=enable_mfa)
    db.commit()
    return user.id, {"Authorization": f"Bearer {tok}"}


@pytest.fixture()
def stage_f_env():
    _cleanup()
    db = SessionLocal()
    try:
        admin_id, admin_hdr = _make_user(
            db,
            email=f"{TEST_PREFIX}admin@example.com",
            role=UserRole.ADMIN.value,
            mfa_required=True,
            enable_mfa=True,
        )
        _, official_hdr = _make_user(
            db,
            email=f"{TEST_PREFIX}official@example.com",
            role=UserRole.OFFICIAL.value,
            officer_status=OfficerApplicationStatus.APPROVED.value,
            mfa_required=True,
            enable_mfa=True,
            jurisdiction_state="Karnataka",
            jurisdiction_district="Bengaluru Urban",
        )
        ctz1_id, ctz1_hdr = _make_user(
            db,
            email=f"{TEST_PREFIX}ctz1@example.com",
            role=UserRole.CITIZEN.value,
        )
        _, ctz2_hdr = _make_user(
            db,
            email=f"{TEST_PREFIX}ctz2@example.com",
            role=UserRole.CITIZEN.value,
        )

        proj = Project(
            project_code=TEST_CODE,
            project_name="Bengaluru Lake Rejuvenation Phase II",
            project_category="Water Supply",
            project_location="Bellandur Ward",
            district="Bengaluru Urban",
            state="Karnataka",
            city="Bengaluru",
            sanctioned_amount=Decimal("450.00"),
            expenditure_amount=Decimal("390.00"),
            reported_progress=Decimal("40.00"),
            project_status="In Progress",
            contractor_name="Kaveri Hydro Infra",
            implementing_authority="BBMP Lakes Division",
            start_date=date(2025, 1, 1),
            expected_completion_date=date(2026, 2, 1),
            latitude=Decimal("12.927900"),
            longitude=Decimal("77.676200"),
            created_by_user_id=admin_id,
        )
        db.add(proj)
        db.commit()
        db.refresh(proj)

        db.add(CitizenSavedProject(user_id=ctz1_id, project_id=proj.id))
        db.commit()

        yield {
            "admin_hdr": admin_hdr,
            "official_hdr": official_hdr,
            "ctz1_hdr": ctz1_hdr,
            "ctz2_hdr": ctz2_hdr,
            "project_id": proj.id,
        }
    finally:
        db.close()
        _cleanup()


def test_stage_f_notification_isolation_provenance_and_audit_immutability(stage_f_env):
    """Verify RBAC notification isolation, rf-v1.0 provenance contract, and audit-log immutability."""
    client = TestClient(app)
    pid = stage_f_env["project_id"]
    admin_hdr = stage_f_env["admin_hdr"]
    official_hdr = stage_f_env["official_hdr"]
    ctz1_hdr = stage_f_env["ctz1_hdr"]
    ctz2_hdr = stage_f_env["ctz2_hdr"]

    # 1. Citizen alert isolation (Citizen 2 never sees Citizen 1's saved-project alerts; never auto-marked read)
    a1 = client.get("/api/v1/citizen/alerts", headers=ctz1_hdr)
    assert a1.status_code == 200
    a1_body = a1.json()
    assert len(a1_body["items"]) >= 1
    initial_unread = a1_body["unread_count"]
    assert initial_unread >= 1

    # Re-reading alerts must NOT automatically mark them read
    a1_again = client.get("/api/v1/citizen/alerts", headers=ctz1_hdr)
    assert a1_again.json()["unread_count"] == initial_unread

    # Explicit mark-read updates Citizen 1's watermark cleanly
    mark_res = client.post("/api/v1/citizen/alerts/mark-read", headers=ctz1_hdr)
    assert mark_res.status_code == 200

    a2 = client.get("/api/v1/citizen/alerts", headers=ctz2_hdr)
    assert a2.status_code == 200
    assert a2.json()["items"] == []

    # 2. Cross-portal notification source RBAC isolation
    assert client.get("/api/v1/admin/overview", headers=ctz1_hdr).status_code == 403
    assert client.get("/api/v1/admin/overview", headers=official_hdr).status_code == 403
    assert client.get("/api/v1/admin/overview", headers=admin_hdr).status_code == 200
    assert client.get("/api/v1/admin/officer-applications/1/documents/1").status_code == 401
    assert (
        client.get("/api/v1/admin/officer-applications/1/documents/1", headers=ctz1_hdr).status_code
        == 403
    )
    assert (
        client.get("/api/v1/admin/officer-applications/1/documents/1", headers=official_hdr).status_code
        == 403
    )

    # 3. Audit log immutability: mutating HTTP methods must not be supported
    for method in ("post", "put", "patch", "delete"):
        resp = getattr(client, method)("/api/v1/admin/audit-logs", headers=admin_hdr)
        assert resp.status_code in (404, 405)

    # 4. ExplainAudit dossier & rf-v1.0 provenance contract preserved intact
    dossier = client.get(f"/api/v1/explain-audit/projects/{pid}", headers=official_hdr)
    assert dossier.status_code == 200, dossier.text
    body = dossier.json()
    assert body["assessment"]["scoring_config_version"] == "rf-v1.0"
    assert body["assessment"]["assessment_uid"].startswith(f"RFA-{pid}-V")
    assert len(body["assessment"]["dimension_scores"]) == 6
    assert body["explanation"]["explanation_method"] == "DETERMINISTIC_TEMPLATE_V1"
    assert body["generated_at"]
    assert "not proof" in body["disclaimer"].lower() or "prioritiz" in body["disclaimer"].lower()
