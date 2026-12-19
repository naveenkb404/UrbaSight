from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.main import app
from app.models.user import User, UserRole
from app.repositories import user_repository


class InMemoryUserStore:
    """In-memory test double for user_repository when live PostgreSQL is not configured."""

    def __init__(self) -> None:
        self.users: Dict[int, User] = {}
        self.next_id = 1

    def get_by_id(self, _db, user_id: int) -> Optional[User]:
        return self.users.get(user_id)

    def get_by_email(self, _db, email: str) -> Optional[User]:
        normalized = email.strip().lower()
        return next((u for u in self.users.values() if u.email == normalized), None)

    def list_users(self, _db, skip: int = 0, limit: int = 100) -> List[User]:
        ordered = sorted(self.users.values(), key=lambda u: u.id, reverse=True)
        return ordered[skip : skip + limit]

    def create_user(
        self,
        _db,
        *,
        full_name: str,
        email: str,
        hashed_password: str,
        role: UserRole,
        is_active: bool = True,
        is_verified: bool = False,
    ) -> User:
        now = datetime.now(timezone.utc)
        user = User(
            id=self.next_id,
            full_name=full_name.strip(),
            email=email.strip().lower(),
            hashed_password=hashed_password,
            role=role.value,
            is_active=is_active,
            is_verified=is_verified,
            created_at=now,
            updated_at=now,
            last_login=None,
        )
        self.users[self.next_id] = user
        self.next_id += 1
        return user

    def update_last_login(self, _db, user: User) -> User:
        user.last_login = datetime.now(timezone.utc)
        user.updated_at = datetime.now(timezone.utc)
        return user

    def update_status(
        self,
        _db,
        user: User,
        *,
        is_active: bool,
        is_verified: Optional[bool] = None,
    ) -> User:
        user.is_active = is_active
        if is_verified is not None:
            user.is_verified = is_verified
        user.updated_at = datetime.now(timezone.utc)
        return user

    def update_password(self, _db, user: User, *, hashed_password: str) -> User:
        user.hashed_password = hashed_password
        user.updated_at = datetime.now(timezone.utc)
        return user


@pytest.fixture()
def auth_client(monkeypatch) -> tuple[TestClient, InMemoryUserStore]:
    """Configure JWT test secret, override get_db, and wire InMemoryUserStore."""
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars")
    store = InMemoryUserStore()

    monkeypatch.setattr(user_repository, "get_by_id", store.get_by_id)
    monkeypatch.setattr(user_repository, "get_by_email", store.get_by_email)
    monkeypatch.setattr(user_repository, "list_users", store.list_users)
    monkeypatch.setattr(user_repository, "create_user", store.create_user)
    monkeypatch.setattr(user_repository, "update_last_login", store.update_last_login)
    monkeypatch.setattr(user_repository, "update_status", store.update_status)
    monkeypatch.setattr(user_repository, "update_password", store.update_password)

    def _override_get_db():
        yield object()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app), store
    finally:
        app.dependency_overrides.clear()


def _create_user_and_login(
    client: TestClient,
    store: InMemoryUserStore,
    *,
    full_name: str,
    email: str,
    password: str,
    role: UserRole,
    is_active: bool = True,
) -> tuple[User, str]:
    user = store.create_user(
        None,
        full_name=full_name,
        email=email,
        hashed_password=hash_password(password),
        role=role,
        is_active=is_active,
        is_verified=True,
    )
    if not is_active:
        return user, ""
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return user, resp.json()["access_token"]


def test_argon2_password_hashing_and_verification():
    hashed = hash_password("StrongPass123")
    assert hashed.startswith("$argon2")
    assert hashed != "StrongPass123"
    assert verify_password("StrongPass123", hashed) is True
    assert verify_password("WrongPass123", hashed) is False


def test_user_model_and_alembic_migration_present():
    assert "users" in Base.metadata.tables
    users_table = Base.metadata.tables["users"]
    assert {"id", "full_name", "email", "hashed_password", "role", "is_active", "is_verified"}.issubset(
        set(users_table.columns.keys())
    )

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    revisions = [rev.revision for rev in script.walk_revisions()]
    assert "0002_create_users_table" in revisions


def test_citizen_registration_and_privilege_escalation_prevention(auth_client):
    client, _store = auth_client

    # Valid citizen registration
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Citizen",
            "email": "Priya@Example.COM ",
            "password": "CitizenPass123",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == "priya@example.com"
    assert body["role"] == "public"
    assert "hashed_password" not in body
    assert "password" not in body

    # Duplicate email rejection
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Duplicate",
            "email": "priya@example.com",
            "password": "CitizenPass123",
        },
    )
    assert dup.status_code == 409

    # Invalid email rejection
    bad_email = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Bad Email", "email": "not-an-email", "password": "CitizenPass123"},
    )
    assert bad_email.status_code == 422

    # Invalid password rejection
    bad_pw = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Weak Pass", "email": "weak@example.com", "password": "weak"},
    )
    assert bad_pw.status_code == 422

    # Prevent public admin or official registration
    for attempted_role in ("admin", "official"):
        escalate = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Escalation Attempt",
                "email": f"{attempted_role}@example.com",
                "password": "StrongPass123",
                "role": attempted_role,
            },
        )
        assert escalate.status_code == 422


def test_login_and_jwt_validation_scenarios(auth_client):
    client, store = auth_client
    user, token = _create_user_and_login(
        client,
        store,
        full_name="Active Official",
        email="official@gov.in",
        password="OfficialPass123",
        role=UserRole.OFFICIAL,
    )

    # /me with valid token
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "official"
    assert "hashed_password" not in me.json()

    # Invalid password
    bad_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "official@gov.in", "password": "WrongPassword99"},
    )
    assert bad_pw.status_code == 401

    # Unknown account
    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@gov.in", "password": "OfficialPass123"},
    )
    assert unknown.status_code == 401

    # Deactivated account login
    _create_user_and_login(
        client,
        store,
        full_name="Disabled User",
        email="disabled@gov.in",
        password="DisabledPass123",
        role=UserRole.CITIZEN,
        is_active=False,
    )
    disabled_login = client.post(
        "/api/v1/auth/login",
        json={"email": "disabled@gov.in", "password": "DisabledPass123"},
    )
    assert disabled_login.status_code == 403

    # Invalid JWT
    bad_jwt = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.valid.jwt"})
    assert bad_jwt.status_code == 401

    # Expired JWT
    expired_token = create_access_token(
        subject=user.id,
        role=user.role,
        expires_delta=timedelta(minutes=-5),
    )
    expired_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert expired_res.status_code == 401


def test_rbac_permission_matrix_and_manipulated_role_rejection(auth_client):
    client, store = auth_client
    _admin, admin_token = _create_user_and_login(
        client, store, full_name="Admin User", email="admin@urbasight.gov.in", password="AdminPass123", role=UserRole.ADMIN
    )
    _official, official_token = _create_user_and_login(
        client, store, full_name="Official User", email="official@urbasight.gov.in", password="OfficialPass123", role=UserRole.OFFICIAL
    )
    citizen, citizen_token = _create_user_and_login(
        client, store, full_name="Citizen User", email="citizen@example.com", password="CitizenPass123", role=UserRole.CITIZEN
    )

    # Missing token (and no persisted session cookie)
    client.cookies.clear()
    assert client.get("/api/v1/access/admin-panel").status_code == 401
    assert client.get("/api/v1/access/public-portal").status_code == 401

    # Admin access
    assert client.get("/api/v1/access/admin-panel", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200
    assert client.get("/api/v1/access/government-dashboard", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200
    assert client.get("/api/v1/access/risk-investigation", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200
    assert client.get("/api/v1/access/public-portal", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200

    # Official access
    assert client.get("/api/v1/access/admin-panel", headers={"Authorization": f"Bearer {official_token}"}).status_code == 403
    assert client.get("/api/v1/access/government-dashboard", headers={"Authorization": f"Bearer {official_token}"}).status_code == 200
    assert client.get("/api/v1/access/risk-investigation", headers={"Authorization": f"Bearer {official_token}"}).status_code == 200
    assert client.get("/api/v1/access/public-portal", headers={"Authorization": f"Bearer {official_token}"}).status_code == 200

    # Citizen access
    assert client.get("/api/v1/access/admin-panel", headers={"Authorization": f"Bearer {citizen_token}"}).status_code == 403
    assert client.get("/api/v1/access/government-dashboard", headers={"Authorization": f"Bearer {citizen_token}"}).status_code == 403
    assert client.get("/api/v1/access/risk-investigation", headers={"Authorization": f"Bearer {citizen_token}"}).status_code == 403
    assert client.get("/api/v1/access/public-portal", headers={"Authorization": f"Bearer {citizen_token}"}).status_code == 200

    # Manipulated frontend role / tampered claim: backend validates role from DB record, not token claim or headers
    tampered_role_token = create_access_token(subject=citizen.id, role="admin")
    assert (
        client.get(
            "/api/v1/access/admin-panel",
            headers={"Authorization": f"Bearer {tampered_role_token}", "X-User-Role": "admin"},
        ).status_code
        == 403
    )


def test_admin_user_management_and_deactivated_token_rejection(auth_client):
    client, store = auth_client
    _admin, admin_token = _create_user_and_login(
        client, store, full_name="Admin", email="admin@urbasight.gov.in", password="AdminPass123", role=UserRole.ADMIN
    )
    _citizen, citizen_token = _create_user_and_login(
        client, store, full_name="Citizen", email="citizen@example.com", password="CitizenPass123", role=UserRole.CITIZEN
    )

    # Non-admin cannot provision official or list/manage users
    assert (
        client.post(
            "/api/v1/auth/official-accounts",
            headers={"Authorization": f"Bearer {citizen_token}"},
            json={"full_name": "Rogue Official", "email": "rogue@gov.in", "password": "OfficialPass123"},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {citizen_token}"}).status_code == 403

    # Admin provisions official
    prov = client.post(
        "/api/v1/auth/official-accounts",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"full_name": "New Auditor", "email": "auditor@gov.in", "password": "OfficialPass123"},
    )
    assert prov.status_code == 201
    official_id = prov.json()["id"]
    assert prov.json()["role"] == "official"

    # Official logs in
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "auditor@gov.in", "password": "OfficialPass123"},
    )
    assert login_res.status_code == 200
    official_token = login_res.json()["access_token"]

    # Admin lists users
    users_res = client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert users_res.status_code == 200
    assert len(users_res.json()) == 3

    # Admin deactivates official
    deact = client.patch(
        f"/api/v1/auth/users/{official_id}/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    # Deactivated official's existing JWT is rejected
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {official_token}"}).status_code == 403


def test_reset_admin_password_cli_safeguards(auth_client, monkeypatch, capsys):
    from unittest.mock import MagicMock

    from app import cli

    _client, store = auth_client
    admin = store.create_user(
        None,
        full_name="System Administrator",
        email="admin@urbasight.gov.in",
        hashed_password=hash_password("OldAdminPass123"),
        role=UserRole.ADMIN,
        is_active=True,
        is_verified=True,
    )
    store.create_user(
        None,
        full_name="Regular Citizen",
        email="citizen@example.com",
        hashed_password=hash_password("CitizenPass123"),
        role=UserRole.CITIZEN,
        is_active=True,
        is_verified=False,
    )

    mock_session = MagicMock()
    monkeypatch.setattr(cli, "SessionLocal", lambda: mock_session)

    # Mismatched confirmation rejected
    assert cli.reset_admin_password("admin@urbasight.gov.in", "NewPass123", "OtherPass123") == 1
    # Weak password rejected and secret not echoed
    assert cli.reset_admin_password("admin@urbasight.gov.in", "weak", "weak") == 1
    captured = capsys.readouterr()
    assert "weak" not in captured.err
    # Non-admin account rejected
    assert cli.reset_admin_password("citizen@example.com", "NewStrong123", "NewStrong123") == 1
    # Unknown account rejected
    assert cli.reset_admin_password("missing@urbasight.gov.in", "NewStrong123", "NewStrong123") == 1

    # Valid Administrator password update preserves ID, role, active status
    assert cli.reset_admin_password("admin@urbasight.gov.in", "NewStrong123", "NewStrong123") == 0
    captured = capsys.readouterr()
    assert "NewStrong123" not in captured.out
    assert "$argon2" not in captured.out
    assert admin.id == 1
    assert admin.role == UserRole.ADMIN.value
    assert admin.is_active is True
    assert verify_password("NewStrong123", admin.hashed_password) is True
    assert verify_password("OldAdminPass123", admin.hashed_password) is False
