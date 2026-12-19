"""Stage D Administrator Workspace, Mandatory Admin MFA, Step-Up & Invitations tests (live PG 17)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
import time

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pyotp
import pytest
from sqlalchemy import select, text

from app.core.config import settings
from app.core.database import Base, SessionLocal
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.officer_auth import AdminInvitation, UserSession
from app.models.user import User, UserRole
from app.repositories import user_repository

TEST_PREFIX = "pytest-staged-"


def _cleanup_stage_d() -> None:
    if SessionLocal is None:
        return
    db = SessionLocal()
    try:
        uids = [
            r[0]
            for r in db.execute(
                text("SELECT id FROM users WHERE email LIKE :p"),
                {"p": f"{TEST_PREFIX}%"},
            ).fetchall()
        ]
        if uids:
            db.execute(
                text(
                    "DELETE FROM security_audit_logs "
                    "WHERE actor_user_id = ANY(:uids) OR target_user_id = ANY(:uids)"
                ),
                {"uids": uids},
            )
        db.execute(
            text("DELETE FROM admin_invitations WHERE recipient_email LIKE :p"),
            {"p": f"{TEST_PREFIX}%"},
        )
        db.execute(
            text("DELETE FROM users WHERE email LIKE :p"),
            {"p": f"{TEST_PREFIX}%"},
        )
        db.commit()
    finally:
        db.close()


@pytest.fixture()
def pg_stage_d_env(monkeypatch):
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL is not configured for live PostgreSQL Stage D tests.")

    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", False)
    _cleanup_stage_d()

    db = SessionLocal()
    try:
        mfa_admin = User(
            full_name="StageD MFA Admin",
            email=f"{TEST_PREFIX}admin@example.com",
            hashed_password=hash_password("AdminStageD123!"),
            role=UserRole.ADMIN.value,
            is_active=True,
            is_verified=True,
            mfa_required=True,
        )
        citizen = user_repository.create_user(
            db,
            full_name="StageD Citizen",
            email=f"{TEST_PREFIX}citizen@example.com",
            hashed_password=hash_password("CitizenStageD123!"),
            role=UserRole.CITIZEN,
            is_active=True,
            is_verified=False,
        )
        db.add(mfa_admin)
        db.commit()
        db.refresh(mfa_admin)
        db.refresh(citizen)
        users = {
            "admin": {"id": mfa_admin.id, "email": mfa_admin.email, "role": mfa_admin.role},
            "citizen": {"id": citizen.id, "email": citizen.email, "role": citizen.role},
        }
    finally:
        db.close()

    with TestClient(app) as client:
        yield {"client": client, "users": users}

    _cleanup_stage_d()


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _enroll_and_authenticate_admin(client: TestClient, email: str, password: str) -> tuple[str, str]:
    """Login an MFA-required admin, complete TOTP enrollment, and return (access_token, totp_secret)."""
    r_login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r_login.status_code == 200
    body = r_login.json()
    assert body["mfa_status"] == "ENROLLMENT_REQUIRED"
    assert body["access_token"] == ""
    setup_token = body["mfa_token"]

    r_enroll = client.post("/api/v1/auth/mfa/enroll", headers=_auth(setup_token))
    assert r_enroll.status_code == 200
    secret = r_enroll.json()["manual_setup_key"]

    code = pyotp.TOTP(secret).now()
    r_confirm = client.post(
        "/api/v1/auth/mfa/confirm",
        headers=_auth(setup_token),
        json={"code": code},
    )
    assert r_confirm.status_code == 200
    return r_confirm.json()["access_token"], secret


def test_stage_d_migration_0010_and_permanent_admin_mfa_required():
    assert "admin_invitations" in Base.metadata.tables
    assert "step_up_verified_at" in Base.metadata.tables["user_sessions"].columns

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    revisions = [rev.revision for rev in script.walk_revisions()]
    assert "0010_admin_invitations_step_up" in revisions

    if SessionLocal is not None:
        db = SessionLocal()
        try:
            perm = db.scalar(select(User).where(User.id == 1))
            if perm is not None and perm.role == UserRole.ADMIN.value:
                assert perm.mfa_required is True
        finally:
            db.close()


def test_admin_mfa_enforcement_overview_and_step_up_expiration(pg_stage_d_env, monkeypatch):
    client: TestClient = pg_stage_d_env["client"]
    admin = pg_stage_d_env["users"]["admin"]
    citizen = pg_stage_d_env["users"]["citizen"]

    # Anonymous & Citizen denied
    assert client.get("/api/v1/admin/overview").status_code == 401
    ctz_token = create_access_token(subject=citizen["id"], role=citizen["role"])
    assert client.get("/api/v1/admin/overview", headers=_auth(ctz_token)).status_code == 403

    # Admin with mfa_required=True WITHOUT completed MFA denied even with a signed access token
    unverified_admin_token = create_access_token(subject=admin["id"], role=admin["role"], mfa_verified=False)
    assert client.get("/api/v1/admin/overview", headers=_auth(unverified_admin_token)).status_code == 403

    # Admin completes MFA enrollment -> allowed on /admin/overview
    admin_token, admin_secret = _enroll_and_authenticate_admin(
        client, admin["email"], "AdminStageD123!"
    )
    ov = client.get("/api/v1/admin/overview", headers=_auth(admin_token))
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["total_users"] >= 2
    assert isinstance(ov_data["recent_security_events"], list)

    # Expire step-up window by backdating session.step_up_verified_at -> 403 X-Step-Up-Required
    db = SessionLocal()
    try:
        sess = db.scalar(
            select(UserSession)
            .where(UserSession.user_id == admin["id"], UserSession.revoked_at.is_(None))
            .order_by(UserSession.created_at.desc())
        )
        assert sess is not None
        sess.step_up_verified_at = datetime.now(timezone.utc) - timedelta(minutes=30)
        db.commit()
    finally:
        db.close()

    blocked_inv = client.post(
        "/api/v1/admin/invitations",
        headers=_auth(admin_token),
        json={
            "recipient_email": f"{TEST_PREFIX}stepup@example.com",
            "recipient_full_name": "Step Up Invitee",
            "intended_role": "admin",
        },
    )
    assert blocked_inv.status_code == 403
    assert blocked_inv.headers.get("x-step-up-required") == "true"

    # Perform fresh TOTP step-up (advance 60s so replay guard accepts fresh step)
    next_ts = time.time() + 60
    monkeypatch.setattr("app.services.mfa_service.time.time", lambda: next_ts)
    fresh_code = pyotp.TOTP(admin_secret).at(int(next_ts))
    step_up_resp = client.post(
        "/api/v1/auth/mfa/step-up",
        headers=_auth(admin_token),
        json={"code": fresh_code},
    )
    assert step_up_resp.status_code == 200
    assert step_up_resp.json()["step_up_verified"] is True

    # Now sensitive invitation creation succeeds
    ok_inv = client.post(
        "/api/v1/admin/invitations",
        headers=_auth(admin_token),
        json={
            "recipient_email": f"{TEST_PREFIX}stepup@example.com",
            "recipient_full_name": "Step Up Invitee",
            "intended_role": "admin",
        },
    )
    assert ok_inv.status_code == 201


def test_admin_invitations_hashing_revocation_expiry_replay_and_concurrency(pg_stage_d_env):
    client: TestClient = pg_stage_d_env["client"]
    admin = pg_stage_d_env["users"]["admin"]
    citizen = pg_stage_d_env["users"]["citizen"]
    admin_token, _secret = _enroll_and_authenticate_admin(client, admin["email"], "AdminStageD123!")
    ctz_token = create_access_token(subject=citizen["id"], role=citizen["role"])

    # Non-admin cannot create invitations
    assert (
        client.post(
            "/api/v1/admin/invitations",
            headers=_auth(ctz_token),
            json={
                "recipient_email": f"{TEST_PREFIX}unauth@example.com",
                "recipient_full_name": "Unauth",
                "intended_role": "admin",
            },
        ).status_code
        == 403
    )

    # 1. Create invitation -> verify SHA-256 hash stored (never plaintext)
    inv_email = f"{TEST_PREFIX}invited1@example.com"
    create_resp = client.post(
        "/api/v1/admin/invitations",
        headers=_auth(admin_token),
        json={
            "recipient_email": inv_email,
            "recipient_full_name": "Invited Admin One",
            "intended_role": "admin",
            "expires_in_hours": 24,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    c_body = create_resp.json()
    dev_url = c_body["dev_acceptance_url"]
    assert dev_url and "/admin/accept-invite/" in dev_url
    raw_token = dev_url.rsplit("/", 1)[-1]
    inv_id = c_body["invitation"]["id"]

    # DB stores ONLY token_hash; list endpoint never reveals token_hash or raw_token
    db = SessionLocal()
    try:
        inv_row = db.scalar(select(AdminInvitation).where(AdminInvitation.id == inv_id))
        assert inv_row is not None
        assert raw_token not in inv_row.token_hash
        assert len(inv_row.token_hash) == 64
    finally:
        db.close()

    list_resp = client.get("/api/v1/admin/invitations", headers=_auth(admin_token))
    assert list_resp.status_code == 200
    assert raw_token not in str(list_resp.json())
    assert "token_hash" not in str(list_resp.json())

    # 2. Verify token succeeds; recipient mismatch rejected (403)
    ver = client.get(f"/api/v1/auth/admin-invitations/verify/{raw_token}")
    assert ver.status_code == 200
    assert ver.json()["recipient_email"] == inv_email

    mismatch = client.post(
        "/api/v1/auth/admin-invitations/accept",
        json={
            "token": raw_token,
            "recipient_email": f"{TEST_PREFIX}wrong@example.com",
            "full_name": "Wrong Person",
            "password": "InvitedAdmin123!",
        },
    )
    assert mismatch.status_code == 403

    # 3. Concurrent acceptance test: two threads race with exact same token -> ONLY ONE succeeds
    def _try_accept():
        with TestClient(app) as local_client:
            return local_client.post(
                "/api/v1/auth/admin-invitations/accept",
                json={
                    "token": raw_token,
                    "recipient_email": inv_email,
                    "full_name": "Invited Admin One",
                    "password": "InvitedAdmin123!",
                },
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_try_accept)
        f2 = pool.submit(_try_accept)
        r1, r2 = f1.result(), f2.result()

    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses == [201, 410], f"Expected [201, 410], got {statuses}"
    winner = r1 if r1.status_code == 201 else r2
    w_body = winner.json()
    assert w_body["user"]["role"] == "admin"
    assert w_body["user"]["mfa_required"] is True
    assert w_body["mfa_status"] == "ENROLLMENT_REQUIRED"
    # Pre-MFA setup token cannot access /admin/overview
    assert (
        client.get("/api/v1/admin/overview", headers=_auth(w_body["mfa_token"])).status_code == 401
    )

    # 4. Replay after acceptance strictly rejected (410)
    replay = client.post(
        "/api/v1/auth/admin-invitations/accept",
        json={
            "token": raw_token,
            "recipient_email": inv_email,
            "full_name": "Invited Admin One",
            "password": "InvitedAdmin123!",
        },
    )
    assert replay.status_code == 410

    # 5. Revocation test
    rev_email = f"{TEST_PREFIX}revoked@example.com"
    inv2 = client.post(
        "/api/v1/admin/invitations",
        headers=_auth(admin_token),
        json={
            "recipient_email": rev_email,
            "recipient_full_name": "Revoked Invitee",
            "intended_role": "admin",
        },
    ).json()
    inv2_token = inv2["dev_acceptance_url"].rsplit("/", 1)[-1]
    rev_resp = client.post(
        f"/api/v1/admin/invitations/{inv2['invitation']['id']}/revoke",
        headers=_auth(admin_token),
        json={"reason": "Role assignment cancelled prior to onboarding"},
    )
    assert rev_resp.status_code == 200
    assert rev_resp.json()["status"] == "REVOKED"
    assert client.get(f"/api/v1/auth/admin-invitations/verify/{inv2_token}").status_code == 410

    # 6. Expiration test
    exp_email = f"{TEST_PREFIX}expired@example.com"
    inv3 = client.post(
        "/api/v1/admin/invitations",
        headers=_auth(admin_token),
        json={
            "recipient_email": exp_email,
            "recipient_full_name": "Expired Invitee",
            "intended_role": "admin",
        },
    ).json()
    inv3_id = inv3["invitation"]["id"]
    inv3_token = inv3["dev_acceptance_url"].rsplit("/", 1)[-1]
    db = SessionLocal()
    try:
        row = db.scalar(select(AdminInvitation).where(AdminInvitation.id == inv3_id))
        row.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()
    finally:
        db.close()
    assert client.get(f"/api/v1/auth/admin-invitations/verify/{inv3_token}").status_code == 410


def test_admin_user_management_safeguards_sessions_and_audit_logs(pg_stage_d_env):
    client: TestClient = pg_stage_d_env["client"]
    admin = pg_stage_d_env["users"]["admin"]
    citizen = pg_stage_d_env["users"]["citizen"]
    admin_token, _secret = _enroll_and_authenticate_admin(client, admin["email"], "AdminStageD123!")

    # Login citizen to create a tracked session
    ctz_login = client.post(
        "/api/v1/auth/login",
        json={"email": citizen["email"], "password": "CitizenStageD123!"},
    )
    assert ctz_login.status_code == 200
    ctz_token = ctz_login.json()["access_token"]

    # 1. List & inspect users
    u_list = client.get(f"/api/v1/admin/users?search={TEST_PREFIX}", headers=_auth(admin_token))
    assert u_list.status_code == 200
    assert u_list.json()["total"] >= 2

    u_det = client.get(f"/api/v1/admin/users/{citizen['id']}", headers=_auth(admin_token))
    assert u_det.status_code == 200
    assert u_det.json()["active_sessions_count"] >= 1

    # 2. Permanent admin (id=1) & self-deactivation safeguards
    perm_deact = client.patch(
        "/api/v1/admin/users/1/status",
        headers=_auth(admin_token),
        json={"is_active": False, "reason": "Must be blocked for permanent admin"},
    )
    assert perm_deact.status_code == 403

    self_deact = client.patch(
        f"/api/v1/admin/users/{admin['id']}/status",
        headers=_auth(admin_token),
        json={"is_active": False, "reason": "Must block self deactivation"},
    )
    assert self_deact.status_code == 400

    # 3. Session management: list never exposes raw token/JTI; admin revokes citizen session
    sess_list = client.get(
        f"/api/v1/admin/sessions?user_id={citizen['id']}&active_only=true",
        headers=_auth(admin_token),
    )
    assert sess_list.status_code == 200
    assert sess_list.json()["total"] >= 1
    assert ctz_token not in str(sess_list.json())
    assert "jti" not in str(sess_list.json()["items"][0])
    target_sess_id = sess_list.json()["items"][0]["id"]

    rev_sess = client.delete(
        f"/api/v1/admin/sessions/{target_sess_id}?reason=Suspicious+activity+check",
        headers=_auth(admin_token),
    )
    assert rev_sess.status_code == 200
    assert client.get("/api/v1/auth/me", headers=_auth(ctz_token)).status_code == 401

    # 4. Deactivate citizen & audit log read-only checks
    deact = client.patch(
        f"/api/v1/admin/users/{citizen['id']}/status",
        headers=_auth(admin_token),
        json={"is_active": False, "reason": "Policy test deactivation"},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    logs = client.get(
        "/api/v1/admin/audit-logs?outcome=SUCCESS&event_type=ADMIN_USER_STATUS_CHANGED",
        headers=_auth(admin_token),
    )
    assert logs.status_code == 200
    assert logs.json()["total"] >= 1
    assert client.delete("/api/v1/admin/audit-logs", headers=_auth(admin_token)).status_code == 405
