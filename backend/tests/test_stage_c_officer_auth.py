"""Stage C Officer Verification, Private Storage, TOTP MFA, Sessions & Audit tests (live PG 17)."""

import io
from pathlib import Path
import time

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from PIL import Image
import pyotp
import pytest
from sqlalchemy import select, text

from app.core.config import settings
from app.core.database import Base, SessionLocal
from app.core.security import create_access_token, hash_password
from app.core.storage import get_officer_document_storage
from app.main import app
from app.models.officer_auth import (
    MFARecoveryCode,
    OfficerApplication,
    OfficerVerificationDocument,
    SecurityAuditLog,
    UserMFA,
)
from app.models.user import UserRole
from app.repositories import user_repository

TEST_EMAIL_PREFIX = "pytest-stagec-"
TEST_PROJECT_PREFIX = "STGC-"


def _make_valid_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (24, 24), color=(13, 148, 136)).save(buf, format="PNG")
    return buf.getvalue()


def _make_valid_pdf_bytes() -> bytes:
    return b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def _cleanup_stage_c_records() -> None:
    if SessionLocal is None:
        return
    db = SessionLocal()
    storage = get_officer_document_storage()
    try:
        # Clean up stored private files for test applicants
        user_ids = [
            row[0]
            for row in db.execute(
                text("SELECT id FROM users WHERE email LIKE :prefix"),
                {"prefix": f"{TEST_EMAIL_PREFIX}%"},
            ).fetchall()
        ]
        if user_ids:
            docs = db.execute(
                text(
                    "SELECT d.stored_filename FROM officer_verification_documents d "
                    "JOIN officer_applications a ON a.id = d.application_id "
                    "WHERE a.user_id = ANY(:uids)"
                ),
                {"uids": user_ids},
            ).fetchall()
            for (fname,) in docs:
                try:
                    storage.delete(fname)
                except ValueError:
                    pass

            db.execute(
                text(
                    "DELETE FROM security_audit_logs "
                    "WHERE actor_user_id = ANY(:uids) OR target_user_id = ANY(:uids)"
                ),
                {"uids": user_ids},
            )
        db.execute(
            text("DELETE FROM projects WHERE project_code LIKE :prefix"),
            {"prefix": f"{TEST_PROJECT_PREFIX}%"},
        )
        db.execute(
            text("DELETE FROM users WHERE email LIKE :prefix"),
            {"prefix": f"{TEST_EMAIL_PREFIX}%"},
        )
        db.commit()
    finally:
        db.close()


@pytest.fixture()
def pg_stage_c_env(monkeypatch):
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL is not configured for live PostgreSQL Stage C tests.")

    # Ensure rate limits don't flake across multi-step test assertions unless explicitly tested
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", False)
    _cleanup_stage_c_records()

    db = SessionLocal()
    try:
        admin = user_repository.create_user(
            db,
            full_name="StageC Admin",
            email=f"{TEST_EMAIL_PREFIX}admin@example.com",
            hashed_password=hash_password("AdminStageC123!"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        citizen = user_repository.create_user(
            db,
            full_name="StageC Citizen",
            email=f"{TEST_EMAIL_PREFIX}citizen@example.com",
            hashed_password=hash_password("CitizenStageC123!"),
            role=UserRole.CITIZEN,
            is_active=True,
            is_verified=False,
        )
        tokens = {
            "admin": create_access_token(subject=admin.id, role=admin.role),
            "citizen": create_access_token(subject=citizen.id, role=citizen.role),
        }
        users = {"admin": admin, "citizen": citizen}
    finally:
        db.close()

    with TestClient(app) as client:
        yield {"client": client, "tokens": tokens, "users": users}

    _cleanup_stage_c_records()


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _application_form_data(email: str, password: str = "OfficerPass123!") -> dict[str, str]:
    return {
        "full_name": "Rajesh Verification Officer",
        "official_email": email,
        "password": password,
        "contact_number": "+919820012345",
        "designation": "Executive Engineer",
        "department": "Public Works Department",
        "office_location": "Civil Lines Collectorate",
        "state": "Maharashtra",
        "district": "Pune",
        "jurisdiction_area": "Pune Urban Subdivision",
        "employee_id": "PWD-MH-901",
    }


def test_stage_c_tables_and_migration_0009_registered():
    expected_tables = {
        "officer_applications",
        "officer_verification_documents",
        "officer_application_reviews",
        "user_sessions",
        "user_mfa",
        "mfa_recovery_codes",
        "security_audit_logs",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    revisions = [rev.revision for rev in script.walk_revisions()]
    assert "0009_officer_verification_auth" in revisions


def test_officer_application_validation_storage_review_and_rbac_matrix(pg_stage_c_env, monkeypatch):
    client: TestClient = pg_stage_c_env["client"]
    admin_hdr = _auth(pg_stage_c_env["tokens"]["admin"])
    citizen_hdr = _auth(pg_stage_c_env["tokens"]["citizen"])

    png_bytes = _make_valid_png_bytes()
    pdf_bytes = _make_valid_pdf_bytes()
    officer_email = f"{TEST_EMAIL_PREFIX}officer1@example.com"

    # 1. Invalid file type rejected (422)
    bad_file_resp = client.post(
        "/api/v1/officer-applications",
        data=_application_form_data(officer_email),
        files={
            "official_id_card": ("script.txt", b"not-a-pdf", "text/plain"),
            "employment_proof": ("proof.pdf", pdf_bytes, "application/pdf"),
        },
    )
    assert bad_file_resp.status_code == 422

    # 2. Oversized file rejected (413)
    monkeypatch.setattr(settings, "MAX_OFFICER_DOC_UPLOAD_BYTES", 64)
    oversized_resp = client.post(
        "/api/v1/officer-applications",
        data=_application_form_data(officer_email),
        files={
            "official_id_card": ("big.png", png_bytes, "image/png"),
            "employment_proof": ("proof.pdf", pdf_bytes, "application/pdf"),
        },
    )
    assert oversized_resp.status_code == 413
    monkeypatch.setattr(settings, "MAX_OFFICER_DOC_UPLOAD_BYTES", 5 * 1024 * 1024)

    # 3. Valid application submission -> 201 PENDING_APPROVAL
    submit_resp = client.post(
        "/api/v1/officer-applications",
        data=_application_form_data(officer_email),
        files={
            "official_id_card": ("id_card.png", png_bytes, "image/png"),
            "employment_proof": ("appointment.pdf", pdf_bytes, "application/pdf"),
        },
    )
    assert submit_resp.status_code == 201, submit_resp.text
    app_data = submit_resp.json()
    app_id = app_data["id"]
    assert app_data["status"] == "PENDING_APPROVAL"
    assert app_data["application_reference"].startswith("OFF-")
    assert len(app_data["documents"]) == 2
    # Must never expose stored_filename or filesystem path
    for doc in app_data["documents"]:
        assert "stored_filename" not in doc
        assert "path" not in doc

    # 4. Duplicate email/application rejected (409)
    dup_resp = client.post(
        "/api/v1/officer-applications",
        data=_application_form_data(officer_email),
        files={
            "official_id_card": ("id_card.png", png_bytes, "image/png"),
            "employment_proof": ("appointment.pdf", pdf_bytes, "application/pdf"),
        },
    )
    assert dup_resp.status_code == 409

    # 5. Pending applicant can login to check own status, but CANNOT access government workspace
    pending_login = client.post(
        "/api/v1/auth/login",
        json={"email": officer_email, "password": "OfficerPass123!"},
    )
    assert pending_login.status_code == 200
    pending_token = pending_login.json()["access_token"]
    assert pending_login.json()["user"]["role"] == "public"
    assert pending_login.json()["user"]["officer_status"] == "PENDING_APPROVAL"

    own_status = client.get("/api/v1/officer-applications/me", headers=_auth(pending_token))
    assert own_status.status_code == 200
    assert "reviews" not in own_status.json()  # Internal admin review history hidden from applicant

    # Denied on government workspace & admin review endpoints
    assert client.get("/api/v1/access/government-dashboard", headers=_auth(pending_token)).status_code == 403
    assert client.get("/api/v1/admin/officer-applications", headers=_auth(pending_token)).status_code == 403
    assert client.get("/api/v1/admin/officer-applications", headers=citizen_hdr).status_code == 403

    doc_id = app_data["documents"][0]["id"]
    assert (
        client.get(
            f"/api/v1/admin/officer-applications/{app_id}/documents/{doc_id}",
            headers=_auth(pending_token),
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/admin/officer-applications/{app_id}/documents/{doc_id}",
            headers=citizen_hdr,
        ).status_code
        == 403
    )

    # 6. Admin lists applications and retrieves private document with safe headers
    list_resp = client.get("/api/v1/admin/officer-applications?status=PENDING_APPROVAL", headers=admin_hdr)
    assert list_resp.status_code == 200
    assert any(item["id"] == app_id for item in list_resp.json()["items"])

    doc_resp = client.get(
        f"/api/v1/admin/officer-applications/{app_id}/documents/{doc_id}",
        headers=admin_hdr,
    )
    assert doc_resp.status_code == 200
    assert doc_resp.headers.get("x-content-type-options") == "nosniff"
    assert "no-store" in (doc_resp.headers.get("cache-control") or "")
    assert doc_resp.content == png_bytes

    # 7. Invalid state transition (PENDING_APPROVAL -> APPROVED directly) rejected (400)
    skip_resp = client.post(
        f"/api/v1/admin/officer-applications/{app_id}/approve",
        headers=admin_hdr,
        json={"reason": "Attempting to skip review"},
    )
    assert skip_resp.status_code == 400

    # 8. Valid state machine: PENDING_APPROVAL -> UNDER_REVIEW -> ADDITIONAL_INFO -> applicant resubmit -> APPROVED
    r1 = client.post(
        f"/api/v1/admin/officer-applications/{app_id}/start-review",
        headers=admin_hdr,
        json={"reason": "Assigned for document verification"},
    )
    assert r1.status_code == 200
    assert r1.json()["status"] == "UNDER_REVIEW"

    r2 = client.post(
        f"/api/v1/admin/officer-applications/{app_id}/request-info",
        headers=admin_hdr,
        json={
            "reason": "Internal note: verify current posting order",
            "applicant_message": "Please confirm your current posting order reference.",
        },
    )
    assert r2.status_code == 200
    assert r2.json()["status"] == "ADDITIONAL_INFORMATION_REQUIRED"

    # Applicant sees applicant_message but NOT internal reason
    status_after_req = client.get("/api/v1/officer-applications/me", headers=_auth(pending_token)).json()
    assert status_after_req["additional_info_request"] == "Please confirm your current posting order reference."
    assert "Internal note" not in str(status_after_req)

    # Applicant resubmits clarification + supporting PDF
    resubmit = client.post(
        "/api/v1/officer-applications/me/additional-info",
        headers=_auth(pending_token),
        data={"clarification_notes": "Posting order PWD-2026-441 attached."},
        files={"supporting_document": ("posting.pdf", pdf_bytes, "application/pdf")},
    )
    assert resubmit.status_code == 200
    assert resubmit.json()["status"] == "UNDER_REVIEW"
    assert len(resubmit.json()["documents"]) == 3

    # Self-review protection test (simulate if admin somehow owned application)
    db = SessionLocal()
    try:
        app_row = db.scalar(select(OfficerApplication).where(OfficerApplication.id == app_id))
        original_uid = app_row.user_id
        app_row.user_id = pg_stage_c_env["users"]["admin"].id
        db.commit()
    finally:
        db.close()

    self_approve = client.post(
        f"/api/v1/admin/officer-applications/{app_id}/approve",
        headers=admin_hdr,
        json={"reason": "Self approval must fail"},
    )
    assert self_approve.status_code == 403

    db = SessionLocal()
    try:
        app_row = db.scalar(select(OfficerApplication).where(OfficerApplication.id == app_id))
        app_row.user_id = original_uid
        db.commit()
    finally:
        db.close()

    # Admin approves application transactionally
    approve_resp = client.post(
        f"/api/v1/admin/officer-applications/{app_id}/approve",
        headers=admin_hdr,
        json={"reason": "All government identity documents verified."},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "APPROVED"

    # Pre-approval session MUST be revoked immediately upon approval
    assert client.get("/api/v1/auth/me", headers=_auth(pending_token)).status_code == 401


def test_totp_mfa_replay_recovery_jurisdiction_suspension_and_sessions(pg_stage_c_env, monkeypatch):
    client: TestClient = pg_stage_c_env["client"]
    admin_hdr = _auth(pg_stage_c_env["tokens"]["admin"])

    officer_email = f"{TEST_EMAIL_PREFIX}mfa_officer@example.com"
    png_bytes = _make_valid_png_bytes()
    pdf_bytes = _make_valid_pdf_bytes()

    # Submit and approve an officer assigned to Pune, Maharashtra
    sub = client.post(
        "/api/v1/officer-applications",
        data=_application_form_data(officer_email),
        files={
            "official_id_card": ("id.png", png_bytes, "image/png"),
            "employment_proof": ("emp.pdf", pdf_bytes, "application/pdf"),
        },
    )
    assert sub.status_code == 201
    app_id = sub.json()["id"]
    assert (
        client.post(
            f"/api/v1/admin/officer-applications/{app_id}/start-review",
            headers=admin_hdr,
            json={"reason": "Start verification review"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/admin/officer-applications/{app_id}/approve",
            headers=admin_hdr,
            json={"reason": "Verified official credentials"},
        ).status_code
        == 200
    )

    # Admin creates two projects: one in officer's Pune jurisdiction, one outside (Jaipur)
    p_pune = client.post(
        "/api/v1/projects",
        headers=admin_hdr,
        json={
            "project_code": "STGC-PUNE-1",
            "project_name": "Pune Water Main",
            "project_category": "Water Supply",
            "project_location": "Shivajinagar",
            "district": "Pune",
            "state": "Maharashtra",
            "sanctioned_amount": "1000000.00",
        },
    )
    assert p_pune.status_code == 201
    p_pune_id = p_pune.json()["id"]

    p_jaipur = client.post(
        "/api/v1/projects",
        headers=admin_hdr,
        json={
            "project_code": "STGC-JAI-1",
            "project_name": "Jaipur Road Repair",
            "project_category": "Roads & Highways",
            "project_location": "Malviya Nagar",
            "district": "Jaipur",
            "state": "Rajasthan",
            "sanctioned_amount": "1000000.00",
        },
    )
    assert p_jaipur.status_code == 201
    p_jaipur_id = p_jaipur.json()["id"]

    # 1. Approved officer logs in -> ENROLLMENT_REQUIRED with restricted mfa_token
    login1 = client.post(
        "/api/v1/auth/login",
        json={"email": officer_email, "password": "OfficerPass123!"},
    )
    assert login1.status_code == 200
    body1 = login1.json()
    assert body1["mfa_status"] == "ENROLLMENT_REQUIRED"
    assert body1["access_token"] == ""
    setup_token = body1["mfa_token"]
    officer_user_id = body1["user"]["id"]

    # Restricted setup token CANNOT access government workspace endpoints
    assert (
        client.get("/api/v1/access/government-dashboard", headers=_auth(setup_token)).status_code
        == 401
    )

    # 2. Missing MFA_ENCRYPTION_KEY fails safely (503)
    saved_key = settings.MFA_ENCRYPTION_KEY
    monkeypatch.setattr(settings, "MFA_ENCRYPTION_KEY", "")
    fail_enroll = client.post("/api/v1/auth/mfa/enroll", headers=_auth(setup_token))
    assert fail_enroll.status_code == 503
    monkeypatch.setattr(settings, "MFA_ENCRYPTION_KEY", saved_key)

    # 3. Start MFA enrollment -> encrypted at rest + local SVG QR code
    enroll = client.post("/api/v1/auth/mfa/enroll", headers=_auth(setup_token))
    assert enroll.status_code == 200, enroll.text
    enroll_body = enroll.json()
    plain_secret = enroll_body["manual_setup_key"]
    assert enroll_body["qr_code_data_uri"].startswith("data:image/svg+xml;base64,")

    db = SessionLocal()
    try:
        mfa_row = db.scalar(select(UserMFA).where(UserMFA.user_id == officer_user_id))
        assert mfa_row is not None
        assert plain_secret not in mfa_row.encrypted_secret  # Encrypted at rest
        assert mfa_row.is_enabled is False
    finally:
        db.close()

    # 4. Invalid TOTP rejected, valid TOTP confirms enrollment & returns 8 one-time recovery codes
    assert (
        client.post(
            "/api/v1/auth/mfa/confirm",
            headers=_auth(setup_token),
            json={"code": "000000"},
        ).status_code
        == 401
    )

    totp = pyotp.TOTP(plain_secret)
    initial_code = totp.now()
    confirm = client.post(
        "/api/v1/auth/mfa/confirm",
        headers=_auth(setup_token),
        json={"code": initial_code},
    )
    assert confirm.status_code == 200, confirm.text
    confirm_body = confirm.json()
    mfa_access_token = confirm_body["access_token"]
    recovery_codes = confirm_body["recovery_codes"]
    assert len(recovery_codes) == 8

    # Recovery codes stored ONLY as Argon2id hashes
    db = SessionLocal()
    try:
        rc_rows = list(
            db.scalars(select(MFARecoveryCode).where(MFARecoveryCode.user_id == officer_user_id)).all()
        )
        assert len(rc_rows) == 8
        for row in rc_rows:
            assert row.code_hash.startswith("$argon2")
            assert all(rc not in row.code_hash for rc in recovery_codes)
    finally:
        db.close()

    # 5. Approved + MFA-verified officer accesses gov dashboard & Pune project, DENIED on Jaipur project
    assert (
        client.get("/api/v1/access/government-dashboard", headers=_auth(mfa_access_token)).status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/projects/{p_pune_id}", headers=_auth(mfa_access_token)).status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/projects/{p_jaipur_id}", headers=_auth(mfa_access_token)).status_code
        == 403
    )

    # 6. Cookie + CSRF enforcement on mutating request (logout)
    cookie_client = TestClient(app)
    # Challenge login on a fresh client
    login2 = cookie_client.post(
        "/api/v1/auth/login",
        json={"email": officer_email, "password": "OfficerPass123!"},
    )
    assert login2.status_code == 200
    assert login2.json()["mfa_status"] == "CHALLENGE_REQUIRED"
    challenge_token = login2.json()["mfa_token"]

    # 7. Replay protection: reusing the exact same TOTP step code MUST fail (401)
    replay_resp = cookie_client.post(
        "/api/v1/auth/mfa/verify",
        headers=_auth(challenge_token),
        json={"code": initial_code},
    )
    assert replay_resp.status_code == 401

    # 8. Advancing time step succeeds
    next_ts = time.time() + 60
    monkeypatch.setattr("app.services.mfa_service.time.time", lambda: next_ts)
    next_code = totp.at(int(next_ts))
    verify_ok = cookie_client.post(
        "/api/v1/auth/mfa/verify",
        headers=_auth(challenge_token),
        json={"code": next_code},
    )
    assert verify_ok.status_code == 200
    session2_token = verify_ok.json()["access_token"]
    assert "urbasight_session" in cookie_client.cookies
    assert "urbasight_csrf" in cookie_client.cookies

    # Cookie-authenticated POST without CSRF header rejected (403)
    no_csrf_logout = cookie_client.post("/api/v1/auth/logout")
    assert no_csrf_logout.status_code == 403

    # Cookie-authenticated POST WITH matching CSRF header succeeds (200) & revokes session
    csrf_val = cookie_client.cookies.get("urbasight_csrf")
    ok_logout = cookie_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_val})
    assert ok_logout.status_code == 200

    # Reusing revoked token fails immediately (401)
    assert client.get("/api/v1/auth/me", headers=_auth(session2_token)).status_code == 401

    # 9. Single-use recovery code works once, fails on reuse
    login3 = client.post(
        "/api/v1/auth/login",
        json={"email": officer_email, "password": "OfficerPass123!"},
    )
    ch3 = login3.json()["mfa_token"]
    rec1 = client.post(
        "/api/v1/auth/mfa/recovery",
        headers=_auth(ch3),
        json={"recovery_code": recovery_codes[0]},
    )
    assert rec1.status_code == 200
    assert rec1.json()["remaining_recovery_codes"] == 7

    rec1_reuse = client.post(
        "/api/v1/auth/mfa/recovery",
        headers=_auth(ch3),
        json={"recovery_code": recovery_codes[0]},
    )
    assert rec1_reuse.status_code == 401

    # 10. Suspension immediately revokes active officer tokens and blocks login
    suspend_resp = client.post(
        f"/api/v1/admin/officer-applications/{app_id}/suspend",
        headers=admin_hdr,
        json={"reason": "Administrative suspension during audit"},
    )
    assert suspend_resp.status_code == 200
    assert suspend_resp.json()["status"] == "SUSPENDED"

    assert (
        client.get("/api/v1/access/government-dashboard", headers=_auth(mfa_access_token)).status_code
        in (401, 403)
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": officer_email, "password": "OfficerPass123!"},
        ).status_code
        == 403
    )

    # 11. Security audit log recorded critical events with zero leaked secrets
    audit_resp = client.get("/api/v1/admin/audit-logs?page_size=200", headers=admin_hdr)
    assert audit_resp.status_code == 200
    events = {item["event_type"] for item in audit_resp.json()["items"]}
    assert {
        "OFFICER_APPLICATION_SUBMITTED",
        "OFFICER_APPLICATION_APPROVED",
        "MFA_ENROLLMENT_STARTED",
        "MFA_ENROLLMENT_COMPLETED",
        "MFA_RECOVERY_CODE_USED",
        "OFFICER_SUSPENDED",
        "LOGOUT",
    }.issubset(events)
    audit_text = str(audit_resp.json())
    assert plain_secret not in audit_text
    assert recovery_codes[0] not in audit_text
    assert "OfficerPass123!" not in audit_text


def test_rejected_officer_admin_mfa_reset_and_session_management(pg_stage_c_env):
    client: TestClient = pg_stage_c_env["client"]
    admin_hdr = _auth(pg_stage_c_env["tokens"]["admin"])
    citizen_hdr = _auth(pg_stage_c_env["tokens"]["citizen"])
    png_bytes = _make_valid_png_bytes()
    pdf_bytes = _make_valid_pdf_bytes()

    # 1. Rejected officer stays blocked from government endpoints
    rej_email = f"{TEST_EMAIL_PREFIX}rejected@example.com"
    sub = client.post(
        "/api/v1/officer-applications",
        data=_application_form_data(rej_email),
        files={
            "official_id_card": ("id.png", png_bytes, "image/png"),
            "employment_proof": ("emp.pdf", pdf_bytes, "application/pdf"),
        },
    )
    assert sub.status_code == 201
    rej_app_id = sub.json()["id"]
    assert (
        client.post(
            f"/api/v1/admin/officer-applications/{rej_app_id}/start-review",
            headers=admin_hdr,
            json={"reason": "Begin verification check"},
        ).status_code
        == 200
    )
    rej = client.post(
        f"/api/v1/admin/officer-applications/{rej_app_id}/reject",
        headers=admin_hdr,
        json={
            "reason": "Unable to verify department credentials",
            "applicant_message": "Your credentials could not be verified at this time.",
        },
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"

    rej_login = client.post(
        "/api/v1/auth/login",
        json={"email": rej_email, "password": "OfficerPass123!"},
    )
    assert rej_login.status_code == 200
    rej_token = rej_login.json()["access_token"]
    assert client.get("/api/v1/access/government-dashboard", headers=_auth(rej_token)).status_code == 403

    # 2. Session listing and manual session revocation
    sessions_resp = client.get("/api/v1/auth/sessions", headers=_auth(rej_token))
    assert sessions_resp.status_code == 200
    assert sessions_resp.json()["total"] >= 1
    sess_id = sessions_resp.json()["items"][0]["id"]

    # Another user (citizen) cannot revoke rej user's session (403)
    assert client.delete(f"/api/v1/auth/sessions/{sess_id}", headers=citizen_hdr).status_code == 403

    # Owner can revoke their own session and token immediately fails (401)
    rev = client.delete(f"/api/v1/auth/sessions/{sess_id}", headers=_auth(rej_token))
    assert rev.status_code == 200
    assert client.get("/api/v1/auth/me", headers=_auth(rej_token)).status_code == 401

    # 3. Admin MFA reset authorization check
    rej_uid = rej_login.json()["user"]["id"]
    assert (
        client.post(
            f"/api/v1/auth/admin/users/{rej_uid}/mfa/reset",
            headers=citizen_hdr,
            json={"reason": "Citizen cannot reset MFA"},
        ).status_code
        == 403
    )
    reset_ok = client.post(
        f"/api/v1/auth/admin/users/{rej_uid}/mfa/reset",
        headers=admin_hdr,
        json={"reason": "Lost authenticator device verified by admin"},
    )
    assert reset_ok.status_code == 200
    assert reset_ok.json()["mfa_reset"] is True

