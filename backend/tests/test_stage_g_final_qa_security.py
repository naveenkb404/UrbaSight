"""Stage G Final Integration, Security Hardening, Evidence E2E & rf-v1.0 Invariance Tests."""

from datetime import date, datetime, timezone
from decimal import Decimal
import io

from fastapi.testclient import TestClient
from PIL import Image
import pyotp
import pytest
from sqlalchemy import delete, select

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.risk_fusion_config import (
    CLASSIFICATION_THRESHOLDS,
    RISK_DIMENSIONS,
    SCORING_CONFIG_VERSION,
)
from app.core.security import hash_password
from app.core.storage import get_evidence_storage, get_officer_document_storage
from app.main import app, create_application
from app.models.evidence import EvidenceAnalysis, EvidenceReview, ProjectEvidence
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
from app.services import email_service, mfa_service, session_service

TEST_PREFIX = "stgg.qa."
TEST_CODE = "STGG-EVID-01"


def _make_sample_png_bytes() -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (640, 480), color=(34, 139, 134))
    for x in range(100, 540, 20):
        for y in range(120, 360, 20):
            img.putpixel((x, y), (240, 240, 240))
    img.save(buf, format="PNG")
    return buf.getvalue()


def _cleanup() -> None:
    db = SessionLocal()
    storage = get_evidence_storage()
    try:
        proj_ids = list(db.scalars(select(Project.id).where(Project.project_code == TEST_CODE)).all())
        user_ids = list(db.scalars(select(User.id).where(User.email.like(f"{TEST_PREFIX}%"))).all())

        if proj_ids:
            ev_rows = list(
                db.scalars(
                    select(ProjectEvidence).where(ProjectEvidence.project_id.in_(proj_ids))
                ).all()
            )
            ev_ids = [e.id for e in ev_rows]
            for e in ev_rows:
                try:
                    storage.delete(e.stored_filename)
                except Exception:
                    pass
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


def _create_verified_user(
    db,
    *,
    email: str,
    role: str,
    officer_status: str | None = None,
    enable_mfa: bool = False,
    jurisdiction_state: str | None = None,
    jurisdiction_district: str | None = None,
) -> tuple[int, dict[str, str]]:
    user = User(
        full_name=f"Stage G {email.split('@')[0]}",
        email=email,
        hashed_password=hash_password("StageGPass123!"),
        role=role,
        is_active=True,
        is_verified=True,
        officer_status=officer_status,
        mfa_required=enable_mfa,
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
def stage_g_env():
    _cleanup()
    db = SessionLocal()
    try:
        admin_id, admin_hdr = _create_verified_user(
            db,
            email=f"{TEST_PREFIX}admin@example.com",
            role=UserRole.ADMIN.value,
            enable_mfa=True,
        )
        _, pune_hdr = _create_verified_user(
            db,
            email=f"{TEST_PREFIX}pune@example.com",
            role=UserRole.OFFICIAL.value,
            officer_status=OfficerApplicationStatus.APPROVED.value,
            enable_mfa=True,
            jurisdiction_state="Maharashtra",
            jurisdiction_district="Pune",
        )
        _, jaipur_hdr = _create_verified_user(
            db,
            email=f"{TEST_PREFIX}jaipur@example.com",
            role=UserRole.OFFICIAL.value,
            officer_status=OfficerApplicationStatus.APPROVED.value,
            enable_mfa=True,
            jurisdiction_state="Rajasthan",
            jurisdiction_district="Jaipur",
        )
        _, citizen_hdr = _create_verified_user(
            db,
            email=f"{TEST_PREFIX}citizen@example.com",
            role=UserRole.CITIZEN.value,
        )

        proj = Project(
            project_code=TEST_CODE,
            project_name="Pune Smart Culvert Verification Pilot",
            project_category="Drainage & Sanitation",
            project_location="Kothrud Sector 3",
            district="Pune",
            state="Maharashtra",
            city="Pune",
            sanctioned_amount=Decimal("260.00"),
            expenditure_amount=Decimal("185.00"),
            reported_progress=Decimal("52.00"),
            project_status="In Progress",
            contractor_name="Deccan Civic Infra",
            implementing_authority="Pune Municipal Corporation",
            start_date=date(2025, 2, 1),
            expected_completion_date=date(2026, 6, 30),
            latitude=Decimal("18.507400"),
            longitude=Decimal("73.807700"),
            created_by_user_id=admin_id,
        )
        db.add(proj)
        db.commit()
        db.refresh(proj)

        yield {
            "admin_hdr": admin_hdr,
            "pune_hdr": pune_hdr,
            "jaipur_hdr": jaipur_hdr,
            "citizen_hdr": citizen_hdr,
            "project_id": proj.id,
        }
    finally:
        db.close()
        _cleanup()


def test_stage_g_security_headers_storage_traversal_smtp_and_rf_v1_invariance(monkeypatch):
    """Verify security headers, health endpoints, storage path-traversal guards, SMTP safety, and rf-v1.0."""
    client = TestClient(app)

    # 1. Health & Security Headers
    for path in ("/", "/health", "/health/db"):
        resp = client.get(path)
        assert resp.status_code == 200
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
        assert "geolocation=()" in (resp.headers.get("Permissions-Policy") or "")
        assert resp.headers.get("X-Request-ID")

    # 2. Storage Path Traversal Protection
    for store in (get_evidence_storage(), get_officer_document_storage()):
        for bad_name in ("../../.env", "../secret.png", "a" * 32 + ".exe", "short.png"):
            with pytest.raises(ValueError):
                store.read_bytes(bad_name)

    # 3. SMTP production safety (never returns raw link when SMTP unconfigured in production)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "")
    status_label, _note, dev_url = email_service.send_admin_invitation_email(
        recipient_email="invitee@example.com",
        recipient_full_name="Invitee",
        acceptance_url="https://urbasight.example/admin/accept-invite/secret-token-value",
        expires_hours=24,
        inviter_name="System Admin",
    )
    assert status_label == "DELIVERY_UNAVAILABLE"
    assert dev_url is None

    # 4. Risk Fusion rf-v1.0 Exact Preservation
    assert SCORING_CONFIG_VERSION == "rf-v1.0"
    assert len(RISK_DIMENSIONS) == 6
    assert sum(d.weight_pct for d in RISK_DIMENSIONS) == 100.0
    assert len(CLASSIFICATION_THRESHOLDS) >= 4


def test_stage_g_rate_limiter_enforces_429_with_retry_after(monkeypatch):
    """Verify sliding-window rate limiter enforces HTTP 429 + Retry-After on repeated auth posts."""
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_PER_MINUTE", 2)
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")

    isolated_app = create_application()
    client = TestClient(isolated_app)
    payload = {"email": "nonexistent.rate.limit@example.com", "password": "WrongPassword123!"}

    r1 = client.post("/api/v1/auth/login", json=payload)
    r2 = client.post("/api/v1/auth/login", json=payload)
    r3 = client.post("/api/v1/auth/login", json=payload)

    assert r1.status_code == 401
    assert r2.status_code == 401
    assert r3.status_code == 429
    assert r3.headers.get("Retry-After") == "60"


def test_stage_g_evidence_workflow_e2e_human_review_and_authorization(stage_g_env):
    """Verify full populated Evidence E2E: upload -> VisionVerify -> human review -> timeline -> RBAC."""
    client = TestClient(app)
    pid = stage_g_env["project_id"]
    pune_hdr = stage_g_env["pune_hdr"]
    jaipur_hdr = stage_g_env["jaipur_hdr"]
    citizen_hdr = stage_g_env["citizen_hdr"]

    png_bytes = _make_sample_png_bytes()

    # 1. Authorized Pune officer uploads valid PNG progress photograph
    up = client.post(
        f"/api/v1/evidence/projects/{pid}/upload",
        headers=pune_hdr,
        files={"file": ("site_progress_stage_g.png", png_bytes, "image/png")},
        data={
            "evidence_type": "progress_photo",
            "title": "Culvert Wing Wall Casting",
            "notes": "Field inspection photograph taken during Stage G verification.",
        },
    )
    assert up.status_code == 201, up.text
    ev = up.json()
    ev_id = ev["id"]
    assert ev["verification_status"] == "PENDING_REVIEW"
    assert len(ev["sha256_checksum"]) == 64
    assert "stored_filename" not in ev  # Never expose internal storage paths

    # 2. Run VisionVerify AI analysis -> automated pipeline NEVER auto-approves
    an = client.post(f"/api/v1/vision-verify/evidence/{ev_id}/analyze", headers=pune_hdr)
    assert an.status_code == 200, an.text
    an_body = an.json()
    assert an_body["pipeline_status"] in ("ANALYZED", "COMPLETED")

    ev_after_an = client.get(f"/api/v1/evidence/{ev_id}", headers=pune_hdr)
    assert ev_after_an.status_code == 200
    assert ev_after_an.json()["verification_status"] == "PENDING_REVIEW"

    # 3. Private file retrieval checks security headers & blocks unauthorized users
    file_ok = client.get(f"/api/v1/evidence/{ev_id}/file", headers=pune_hdr)
    assert file_ok.status_code == 200
    assert file_ok.headers.get("Cache-Control") == "private, no-store"
    assert file_ok.headers.get("X-Content-Type-Options") == "nosniff"
    assert file_ok.content == png_bytes

    assert client.get(f"/api/v1/evidence/{ev_id}/file").status_code == 401
    assert client.get(f"/api/v1/evidence/{ev_id}/file", headers=citizen_hdr).status_code == 403
    assert client.get(f"/api/v1/evidence/{ev_id}/file", headers=jaipur_hdr).status_code == 403
    assert client.get(f"/api/v1/evidence/{ev_id}", headers=jaipur_hdr).status_code == 403

    # 4. Human officer records authoritative VERIFIED decision
    rev = client.post(
        f"/api/v1/evidence/{ev_id}/review",
        headers=pune_hdr,
        json={
            "decision": "VERIFIED",
            "review_notes": "Confirmed wing wall steel reinforcement and concrete pour on site.",
        },
    )
    assert rev.status_code == 201, rev.text
    assert rev.json()["decision"] == "VERIFIED"

    # 5. Reflected in evidence summary, review history, and ExplainAudit chronological timeline
    vis_sum = client.get(f"/api/v1/vision-verify/projects/{pid}/summary", headers=pune_hdr)
    assert vis_sum.status_code == 200
    assert vis_sum.json()["verified_count"] == 1
    assert vis_sum.json()["pending_review_count"] == 0

    timeline = client.get(f"/api/v1/explain-audit/projects/{pid}/timeline", headers=pune_hdr)
    assert timeline.status_code == 200
    event_types = {e["event_type"] for e in timeline.json()["events"]}
    assert "EVIDENCE_SUBMITTED" in event_types
    assert "EVIDENCE_REVIEWED" in event_types
