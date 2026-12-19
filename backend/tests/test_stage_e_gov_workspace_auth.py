"""Stage E Government Official Workspace Authorization & Cross-Engine Jurisdiction Audit Tests.

Verifies every user class against Projects and all eight intelligence engines:
  - Anonymous user (401)
  - Public Citizen (403 on all intelligence engines)
  - Pending / Under Review / Additional Info / Rejected / Suspended Officer (403)
  - Approved Officer without MFA (403)
  - Approved MFA-verified Officer accessing in-jurisdiction project (200 across all 8 engines)
  - Approved MFA-verified Officer accessing out-of-jurisdiction project (403 across all 8 engines)
  - Jurisdiction filter escape prevention on /projects, /project-pulse, /fair-cost, /geotemporal
"""

from datetime import date, datetime, timezone
from decimal import Decimal
import secrets

from fastapi.testclient import TestClient
import pyotp
import pytest
from sqlalchemy import delete, select

from app.core.database import SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.evidence import EvidenceAnalysis, EvidenceReview, ProjectEvidence
from app.models.officer_auth import (
    MFARecoveryCode,
    OfficerApplication,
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

TEST_PREFIX = "stge.auth."
TEST_CODES = ("STGE-PUNE-01", "STGE-JAIPUR-01")


def _cleanup() -> None:
    db = SessionLocal()
    try:
        proj_ids = list(
            db.scalars(select(Project.id).where(Project.project_code.in_(TEST_CODES))).all()
        )
        user_ids = list(
            db.scalars(select(User.id).where(User.email.like(f"{TEST_PREFIX}%"))).all()
        )

        if proj_ids:
            ev_ids = list(
                db.scalars(
                    select(ProjectEvidence.id).where(ProjectEvidence.project_id.in_(proj_ids))
                ).all()
            )
            if ev_ids:
                db.execute(delete(EvidenceAnalysis).where(EvidenceAnalysis.evidence_id.in_(ev_ids)))
                db.execute(delete(EvidenceReview).where(EvidenceReview.evidence_id.in_(ev_ids)))
                db.execute(delete(ProjectEvidence).where(ProjectEvidence.id.in_(ev_ids)))

            assess_ids = list(
                db.scalars(
                    select(RiskAssessment.id).where(RiskAssessment.project_id.in_(proj_ids))
                ).all()
            )
            if assess_ids:
                db.execute(
                    delete(RiskAssessmentSignal).where(
                        RiskAssessmentSignal.assessment_id.in_(assess_ids)
                    )
                )
                db.execute(
                    delete(RiskSignalCorrelation).where(
                        RiskSignalCorrelation.assessment_id.in_(assess_ids)
                    )
                )
            db.execute(delete(AuditReview).where(AuditReview.project_id.in_(proj_ids)))
            db.execute(delete(RiskAssessment).where(RiskAssessment.project_id.in_(proj_ids)))
            db.execute(delete(Project).where(Project.id.in_(proj_ids)))

        if user_ids:
            app_ids = list(
                db.scalars(
                    select(OfficerApplication.id).where(OfficerApplication.user_id.in_(user_ids))
                ).all()
            )
            if app_ids:
                db.execute(delete(OfficerApplication).where(OfficerApplication.id.in_(app_ids)))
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


def _create_user_with_session(
    db,
    *,
    email: str,
    role: str,
    is_active: bool = True,
    officer_status: str | None = None,
    mfa_required: bool = False,
    enable_mfa_and_verify: bool = False,
    jurisdiction_state: str | None = None,
    jurisdiction_district: str | None = None,
) -> tuple[int, dict[str, str]]:
    user = User(
        full_name=f"Stage E {email.split('@')[0]}",
        email=email,
        hashed_password=hash_password("StageEPass123!"),
        role=role,
        is_active=is_active,
        is_verified=True,
        officer_status=officer_status,
        mfa_required=mfa_required,
        jurisdiction_state=jurisdiction_state,
        jurisdiction_district=jurisdiction_district,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    mfa_verified = False
    if enable_mfa_and_verify:
        secret = pyotp.random_base32()
        db.add(
            UserMFA(
                user_id=user.id,
                encrypted_secret=mfa_service.encrypt_totp_secret(secret),
                is_enabled=True,
                enrolled_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
        mfa_verified = True

    _sess, token = session_service.create_session_and_token(
        db,
        user=user,
        mfa_verified=mfa_verified,
    )
    db.commit()
    return user.id, {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def stage_e_env():
    _cleanup()
    db = SessionLocal()
    try:
        admin_id, admin_hdr = _create_user_with_session(
            db,
            email=f"{TEST_PREFIX}admin@example.com",
            role=UserRole.ADMIN.value,
            mfa_required=True,
            enable_mfa_and_verify=True,
        )
        _, citizen_hdr = _create_user_with_session(
            db,
            email=f"{TEST_PREFIX}citizen@example.com",
            role=UserRole.CITIZEN.value,
        )
        _, pending_hdr = _create_user_with_session(
            db,
            email=f"{TEST_PREFIX}pending@example.com",
            role=UserRole.OFFICIAL.value,
            officer_status=OfficerApplicationStatus.PENDING_APPROVAL.value,
            mfa_required=True,
        )
        _, under_review_hdr = _create_user_with_session(
            db,
            email=f"{TEST_PREFIX}review@example.com",
            role=UserRole.OFFICIAL.value,
            officer_status=OfficerApplicationStatus.UNDER_REVIEW.value,
            mfa_required=True,
        )
        _, info_req_hdr = _create_user_with_session(
            db,
            email=f"{TEST_PREFIX}inforeq@example.com",
            role=UserRole.OFFICIAL.value,
            officer_status=OfficerApplicationStatus.ADDITIONAL_INFORMATION_REQUIRED.value,
            mfa_required=True,
        )
        _, rejected_hdr = _create_user_with_session(
            db,
            email=f"{TEST_PREFIX}rejected@example.com",
            role=UserRole.OFFICIAL.value,
            officer_status=OfficerApplicationStatus.REJECTED.value,
            mfa_required=True,
        )
        _, suspended_hdr = _create_user_with_session(
            db,
            email=f"{TEST_PREFIX}suspended@example.com",
            role=UserRole.OFFICIAL.value,
            officer_status=OfficerApplicationStatus.SUSPENDED.value,
            mfa_required=True,
        )
        _, approved_no_mfa_hdr = _create_user_with_session(
            db,
            email=f"{TEST_PREFIX}nomfa@example.com",
            role=UserRole.OFFICIAL.value,
            officer_status=OfficerApplicationStatus.APPROVED.value,
            mfa_required=True,
            enable_mfa_and_verify=False,
            jurisdiction_state="Maharashtra",
            jurisdiction_district="Pune",
        )
        _, pune_officer_hdr = _create_user_with_session(
            db,
            email=f"{TEST_PREFIX}pune@example.com",
            role=UserRole.OFFICIAL.value,
            officer_status=OfficerApplicationStatus.APPROVED.value,
            mfa_required=True,
            enable_mfa_and_verify=True,
            jurisdiction_state="Maharashtra",
            jurisdiction_district="Pune",
        )

        # Deactivated approved officer
        deact_id, deact_hdr = _create_user_with_session(
            db,
            email=f"{TEST_PREFIX}deact@example.com",
            role=UserRole.OFFICIAL.value,
            is_active=True,
            officer_status=OfficerApplicationStatus.APPROVED.value,
            mfa_required=True,
            enable_mfa_and_verify=True,
            jurisdiction_state="Maharashtra",
            jurisdiction_district="Pune",
        )
        deact_user = db.get(User, deact_id)
        deact_user.is_active = False
        db.commit()

        # Admin-created projects: one in Pune (authorized), one in Jaipur (unauthorized)
        p_pune = Project(
            project_code="STGE-PUNE-01",
            project_name="Pune Smart Storm Water Drain",
            project_category="Drainage & Sanitation",
            project_location="Kothrud Ward 14",
            district="Pune",
            state="Maharashtra",
            city="Pune",
            sanctioned_amount=Decimal("250.00"),
            expenditure_amount=Decimal("190.00"),
            reported_progress=Decimal("42.00"),
            project_status="In Progress",
            contractor_name="Deccan Infra Works",
            implementing_authority="Pune Municipal Corporation",
            start_date=date(2025, 1, 1),
            expected_completion_date=date(2026, 3, 31),
            latitude=Decimal("18.507400"),
            longitude=Decimal("73.807700"),
            created_by_user_id=admin_id,
        )
        p_jaipur = Project(
            project_code="STGE-JAIPUR-01",
            project_name="Jaipur Arterial Road Overlay",
            project_category="Roads & Highways",
            project_location="Malviya Nagar",
            district="Jaipur",
            state="Rajasthan",
            city="Jaipur",
            sanctioned_amount=Decimal("410.00"),
            expenditure_amount=Decimal("220.00"),
            reported_progress=Decimal("55.00"),
            project_status="In Progress",
            contractor_name="PinkCity Builders",
            implementing_authority="Jaipur Development Authority",
            start_date=date(2025, 2, 1),
            expected_completion_date=date(2026, 6, 30),
            latitude=Decimal("26.854900"),
            longitude=Decimal("75.824300"),
            created_by_user_id=admin_id,
        )
        db.add_all([p_pune, p_jaipur])
        db.commit()
        db.refresh(p_pune)
        db.refresh(p_jaipur)

        yield {
            "admin_hdr": admin_hdr,
            "citizen_hdr": citizen_hdr,
            "denied_officers": {
                "pending": pending_hdr,
                "under_review": under_review_hdr,
                "additional_info": info_req_hdr,
                "rejected": rejected_hdr,
                "suspended": suspended_hdr,
                "approved_no_mfa": approved_no_mfa_hdr,
                "deactivated": deact_hdr,
            },
            "pune_officer_hdr": pune_officer_hdr,
            "pune_id": p_pune.id,
            "jaipur_id": p_jaipur.id,
        }
    finally:
        db.close()
        _cleanup()


def test_stage_e_all_eight_engines_enforce_role_approval_mfa_and_jurisdiction(stage_e_env):
    """Comprehensive Stage E authorization audit across Projects and all 8 intelligence engines."""
    client = TestClient(app)
    pune_id = stage_e_env["pune_id"]
    jaipur_id = stage_e_env["jaipur_id"]
    pune_hdr = stage_e_env["pune_officer_hdr"]
    citizen_hdr = stage_e_env["citizen_hdr"]

    # 1. All 8 intelligence endpoints for an authorized project
    engine_project_paths = [
        f"/api/v1/project-pulse/projects/{pune_id}",
        f"/api/v1/fair-cost/projects/{pune_id}",
        f"/api/v1/geotemporal/projects/{pune_id}",
        f"/api/v1/evidence/projects/{pune_id}",
        f"/api/v1/vision-verify/projects/{pune_id}/summary",
        f"/api/v1/vision-verify/projects/{pune_id}/progress-comparison",
        f"/api/v1/network-guard/projects/{pune_id}",
        f"/api/v1/terra-verify/projects/{pune_id}",
        f"/api/v1/risk-fusion/projects/{pune_id}",
        f"/api/v1/explain-audit/projects/{pune_id}",
    ]

    # Anonymous rejected (401) across Projects + all 8 engines
    assert client.get(f"/api/v1/projects/{pune_id}").status_code == 401
    for path in engine_project_paths:
        assert client.get(path).status_code == 401, f"Anonymous not rejected on {path}"

    # Citizen rejected (403) across all 8 intelligence engines
    for path in engine_project_paths:
        assert client.get(path, headers=citizen_hdr).status_code == 403, f"Citizen allowed on {path}"

    # Unapproved, suspended, deactivated, or non-MFA officers rejected (403) on Projects & all 8 engines
    for label, hdr in stage_e_env["denied_officers"].items():
        assert (
            client.get(f"/api/v1/projects/{pune_id}", headers=hdr).status_code == 403
        ), f"{label} officer allowed on /projects/{{id}}"
        assert (
            client.get("/api/v1/projects", headers=hdr).status_code == 403
        ), f"{label} officer allowed on /projects"
        for path in engine_project_paths:
            resp = client.get(path, headers=hdr)
            assert resp.status_code == 403, f"{label} officer got {resp.status_code} on {path}"

    # Approved MFA-verified Pune officer succeeds (200) on Pune project across Projects + all 8 engines
    pune_proj = client.get(f"/api/v1/projects/{pune_id}", headers=pune_hdr)
    assert pune_proj.status_code == 200
    assert pune_proj.json()["project_code"] == "STGE-PUNE-01"
    for path in engine_project_paths:
        resp = client.get(path, headers=pune_hdr)
        assert resp.status_code == 200, f"Approved Pune officer failed on {path}: {resp.text}"

    # Approved MFA-verified Pune officer DENIED (403) on out-of-jurisdiction Jaipur project across Projects + all 8 engines
    jaipur_paths = [
        f"/api/v1/projects/{jaipur_id}",
        f"/api/v1/project-pulse/projects/{jaipur_id}",
        f"/api/v1/fair-cost/projects/{jaipur_id}",
        f"/api/v1/geotemporal/projects/{jaipur_id}",
        f"/api/v1/evidence/projects/{jaipur_id}",
        f"/api/v1/vision-verify/projects/{jaipur_id}/summary",
        f"/api/v1/network-guard/projects/{jaipur_id}",
        f"/api/v1/terra-verify/projects/{jaipur_id}",
        f"/api/v1/risk-fusion/projects/{jaipur_id}",
        f"/api/v1/explain-audit/projects/{jaipur_id}",
    ]
    for path in jaipur_paths:
        resp = client.get(path, headers=pune_hdr)
        assert resp.status_code == 403, f"Cross-jurisdiction leak on {path}: {resp.status_code}"
        assert "STGE-JAIPUR-01" not in resp.text

    # Jurisdiction filter escape attempt returns zero out-of-jurisdiction records
    escape_list = client.get(
        "/api/v1/projects",
        params={"state": "Rajasthan", "district": "Jaipur"},
        headers=pune_hdr,
    )
    assert escape_list.status_code == 200
    assert escape_list.json()["items"] == []

    # Portfolio intelligence summaries only include authorized Pune jurisdiction
    pulse_sum = client.get("/api/v1/project-pulse/summary", headers=pune_hdr)
    assert pulse_sum.status_code == 200
    pulse_codes = {i["project_code"] for i in pulse_sum.json()["items"]}
    assert "STGE-PUNE-01" in pulse_codes
    assert "STGE-JAIPUR-01" not in pulse_codes

    cost_sum = client.get("/api/v1/fair-cost/summary", headers=pune_hdr)
    assert cost_sum.status_code == 200
    cost_codes = {i["project_code"] for i in cost_sum.json()["items"]}
    assert "STGE-PUNE-01" in cost_codes
    assert "STGE-JAIPUR-01" not in cost_codes

    geo_dist = client.get("/api/v1/geotemporal/distribution", headers=pune_hdr)
    assert geo_dist.status_code == 200
    geo_districts = {d["name"] for d in geo_dist.json()["by_district"]}
    assert "Pune" in geo_districts
    assert "Jaipur" not in geo_districts

    rf_port = client.get("/api/v1/risk-fusion/portfolio", headers=pune_hdr)
    assert rf_port.status_code == 200
    rf_codes = {i["project_code"] for i in rf_port.json()["items"]}
    assert "STGE-PUNE-01" in rf_codes
    assert "STGE-JAIPUR-01" not in rf_codes
