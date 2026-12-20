"""Phase 10 Final Integration, Security, RBAC Matrix, and SIH Demo Seed tests."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import select, text

from app.core.config import Settings, settings
from app.core.database import SessionLocal
from app.core.security import create_access_token, hash_password
from app.core.storage import LocalEvidenceStorage
from app.demo_seed import clean_demo_dataset, seed_demo_dataset
from app.main import app, create_application
from app.models.project import Project
from app.models.user import UserRole
from app.repositories import user_repository

TEST_EMAILS = (
    "pytest-p10-admin@example.com",
    "pytest-p10-official@example.com",
    "pytest-p10-citizen@example.com",
)
E2E_PREFIX = "P10E2E-"


def _cleanup_e2e() -> None:
    if SessionLocal is None:
        return
    storage = LocalEvidenceStorage()
    db = SessionLocal()
    try:
        rows = db.execute(
            text(
                "SELECT pe.stored_filename FROM project_evidence pe "
                "JOIN projects p ON p.id = pe.project_id "
                "WHERE p.project_code LIKE :prefix"
            ),
            {"prefix": f"{E2E_PREFIX}%"},
        ).fetchall()
        for (stored,) in rows:
            storage.delete(stored)
        db.execute(
            text("DELETE FROM projects WHERE project_code LIKE :prefix"),
            {"prefix": f"{E2E_PREFIX}%"},
        )
        db.execute(
            text("DELETE FROM users WHERE email IN (:e1, :e2, :e3)"),
            {"e1": TEST_EMAILS[0], "e2": TEST_EMAILS[1], "e3": TEST_EMAILS[2]},
        )
        db.commit()
    finally:
        db.close()


def _make_png() -> bytes:
    img = Image.new("RGB", (640, 480), (100, 120, 140))
    draw = ImageDraw.Draw(img)
    for x in range(0, 640, 20):
        draw.line([(x, 0), (x, 480)], fill=(230, 240, 250), width=3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_production_config_validation_and_security_headers(monkeypatch):
    # Unsafe production settings must fail fast
    with pytest.raises(ValueError, match="DEBUG"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DEBUG=True,
            DATABASE_URL="postgresql+psycopg://u:p@host:5432/db",
            JWT_SECRET_KEY="a" * 40,
            CORS_ORIGINS="https://urbasight.example.gov.in",
        ).validate_production_readiness()

    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DEBUG=False,
            DATABASE_URL="postgresql+psycopg://u:p@host:5432/db",
            JWT_SECRET_KEY="replace_with_a_strong_random_secret_key_at_least_32_chars",
            CORS_ORIGINS="https://urbasight.example.gov.in",
        ).validate_production_readiness()

    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DEBUG=False,
            DATABASE_URL="postgresql+psycopg://u:p@host:5432/db",
            JWT_SECRET_KEY="x9k2m8p4q7r1s5t9v3w6y0z4b8c2d6f0g4h8j2k6",
            CORS_ORIGINS="*",
        ).validate_production_readiness()

    # Valid production config passes cleanly
    Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DEBUG=False,
        DATABASE_URL="postgresql+psycopg://u:p@host:5432/db",
        JWT_SECRET_KEY="x9k2m8p4q7r1s5t9v3w6y0z4b8c2d6f0g4h8j2k6",
        CORS_ORIGINS="https://urbasight.example.gov.in",
    ).validate_production_readiness()

    # Security headers present on responses
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "DENY"
    assert r.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    # Auth rate limiting enforces 429 cleanly on fresh app instance
    monkeypatch.setattr(settings, "AUTH_RATE_LIMIT_PER_MINUTE", 2)
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    limited_client = TestClient(create_application())
    for _ in range(2):
        res = limited_client.post(
            "/api/v1/auth/login",
            json={"email": "nobody-rate-test@example.com", "password": "WrongPassword123"},
        )
        assert res.status_code in (401, 503)
    res_429 = limited_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody-rate-test@example.com", "password": "WrongPassword123"},
    )
    assert res_429.status_code == 429
    assert res_429.headers.get("retry-after") == "60"


def test_demo_seed_idempotency_production_guard_and_safe_cleanup(monkeypatch):
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL not configured.")

    # Guard: refuse seeding or cleanup when ENVIRONMENT=production
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    db = SessionLocal()
    try:
        with pytest.raises(RuntimeError, match="production"):
            seed_demo_dataset(db)
        with pytest.raises(RuntimeError, match="production"):
            clean_demo_dataset(db)
    finally:
        db.close()

    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    _cleanup_e2e()
    db = SessionLocal()
    try:
        # Clean any pre-existing demo records first
        clean_demo_dataset(db)

        # Create a non-demo sentinel project to prove clean_demo_dataset never touches real records
        admin = db.execute(
            select(Project).where(Project.project_code == f"{E2E_PREFIX}SENTINEL")
        ).scalars().first()
        if admin is None:
            sentinel = Project(
                project_code=f"{E2E_PREFIX}SENTINEL",
                project_name="Real Non-Demo Sentinel Project",
                project_category="Road",
                project_location="Sentinel Block",
                district="Bengaluru Urban",
                state="Karnataka",
                sanctioned_amount=10,
                expenditure_amount=5,
                reported_progress=50,
                project_status="in_progress",
            )
            db.add(sentinel)
            db.commit()

        # First seed -> creates all 12 scenarios + synthetic evidence + assessments + review
        res1 = seed_demo_dataset(db)
        assert res1["created_projects"] == 12
        assert res1["created_evidence"] == 4
        assert res1["reviews_created"] == 1

        # Second seed -> strictly idempotent (zero duplicates)
        res2 = seed_demo_dataset(db)
        assert res2["created_projects"] == 0
        assert res2["existing_projects"] == 12
        assert res2["created_evidence"] == 0
        assert res2["reviews_created"] == 0

        # Verify expected flagship classifications via live FastAPI client using an isolated test admin
        # (Permanent admin id=1 now enforces mandatory Stage D TOTP MFA)
        demo_test_admin = user_repository.create_user(
            db,
            full_name="E2E Demo Verifier Admin",
            email=TEST_EMAILS[0],
            hashed_password=hash_password("DemoVerify123!"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        admin_hdr = {
            "Authorization": f"Bearer {create_access_token(subject=demo_test_admin.id, role=demo_test_admin.role)}"
        }
        client = TestClient(app)

        by_code = {
            p.project_code: p.id
            for p in db.execute(select(Project).where(Project.project_code.like("SIH-DEMO-%"))).scalars().all()
        }
        assert len(by_code) == 12

        # Normal verified project -> LOW
        rf_01 = client.get(f"/api/v1/risk-fusion/projects/{by_code['SIH-DEMO-01']}", headers=admin_hdr).json()
        assert rf_01["risk_classification"] == "LOW"
        assert rf_01["evidence_verification_pct"] == 100.0

        # Multi-signal showcase -> HIGH or CRITICAL with correlations & duplicate exclusions
        rf_07 = client.get(f"/api/v1/risk-fusion/projects/{by_code['SIH-DEMO-07']}", headers=admin_hdr).json()
        assert rf_07["risk_classification"] in {"HIGH", "CRITICAL"}
        assert len(rf_07["correlated_groups"]) >= 3
        assert len(rf_07["duplicate_signals_excluded"]) >= 1

        # Null Island coordinate anomaly -> TerraVerify GEOGRAPHICALLY_IMPLAUSIBLE_COORDINATES
        tv_10 = client.get(f"/api/v1/terra-verify/projects/{by_code['SIH-DEMO-10']}", headers=admin_hdr).json()
        assert any(f["finding_type"] == "GEOGRAPHICALLY_IMPLAUSIBLE_COORDINATES" for f in tv_10["findings"])

        # Sparse project -> INSUFFICIENT_DATA with null score
        rf_12 = client.get(f"/api/v1/risk-fusion/projects/{by_code['SIH-DEMO-12']}", headers=admin_hdr).json()
        assert rf_12["risk_classification"] == "INSUFFICIENT_DATA"
        assert rf_12["overall_risk_score"] is None

        # Cleanup removes ONLY SIH-DEMO-* and preserves sentinel + permanent admin
        cleaned = clean_demo_dataset(db)
        assert cleaned["deleted_projects"] == 12
        assert cleaned["deleted_evidence_files"] == 4
        assert db.execute(
            select(Project).where(Project.project_code == f"{E2E_PREFIX}SENTINEL")
        ).scalars().first() is not None
        assert db.execute(text("SELECT count(*) FROM users WHERE id = 1 AND role = 'admin'")).scalar() == 1
    finally:
        db.close()
        _cleanup_e2e()


def test_complete_end_to_end_workflow_and_rbac_matrix():
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL not configured.")

    _cleanup_e2e()
    db = SessionLocal()
    try:
        admin = user_repository.create_user(
            db,
            full_name="P10 Admin",
            email=TEST_EMAILS[0],
            hashed_password=hash_password("AdminPass123"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        official = user_repository.create_user(
            db,
            full_name="P10 Official",
            email=TEST_EMAILS[1],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        citizen = user_repository.create_user(
            db,
            full_name="P10 Citizen",
            email=TEST_EMAILS[2],
            hashed_password=hash_password("CitizenPass123"),
            role=UserRole.CITIZEN,
            is_active=True,
            is_verified=False,
        )
        admin_hdr = {"Authorization": f"Bearer {create_access_token(subject=admin.id, role=admin.role)}"}
        off_hdr = {"Authorization": f"Bearer {create_access_token(subject=official.id, role=official.role)}"}
        cit_hdr = {"Authorization": f"Bearer {create_access_token(subject=citizen.id, role=citizen.role)}"}
    finally:
        db.close()

    client = TestClient(app)
    try:
        # Workflow 1: Create & persist project as Official
        create_resp = client.post(
            "/api/v1/projects",
            headers=off_hdr,
            json={
                "project_code": f"{E2E_PREFIX}FULL1",
                "project_name": "End-to-End Integration Bridge",
                "project_category": "Road",
                "contractor_name": "E2E Builders Pvt Ltd",
                "implementing_authority": "E2E District PWD",
                "project_location": "River Crossing Km 2",
                "district": "Bengaluru Urban",
                "state": "Karnataka",
                "latitude": 12.9716,
                "longitude": 77.5946,
                "sanctioned_amount": "50.00",
                "expenditure_amount": "62.00",
                "start_date": "2024-01-01",
                "expected_completion_date": "2025-01-01",
                "reported_progress": 52.0,
                "project_status": "in_progress",
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        pid = create_resp.json()["id"]

        # Workflow 2 & 4: All 6 engines evaluate the persisted project
        assert client.get(f"/api/v1/project-pulse/projects/{pid}", headers=off_hdr).status_code == 200
        assert client.get(f"/api/v1/fair-cost/projects/{pid}", headers=off_hdr).status_code == 200
        assert client.get(f"/api/v1/geotemporal/projects/{pid}", headers=off_hdr).status_code == 200
        assert client.get(f"/api/v1/network-guard/projects/{pid}", headers=off_hdr).status_code == 200
        assert client.get(f"/api/v1/terra-verify/projects/{pid}", headers=off_hdr).status_code == 200

        # Workflow 3: Evidence upload -> VisionVerify analyze -> remains PENDING_REVIEW -> Human review
        up = client.post(
            f"/api/v1/evidence/projects/{pid}/upload",
            headers=off_hdr,
            files={"file": ("e2e_site.png", _make_png(), "image/png")},
            data={"evidence_type": "progress_photo", "title": "E2E Site Photo"},
        )
        assert up.status_code == 201
        ev_id = up.json()["id"]
        assert client.post(f"/api/v1/vision-verify/evidence/{ev_id}/analyze", headers=off_hdr).status_code == 200
        assert client.get(f"/api/v1/evidence/{ev_id}", headers=off_hdr).json()["verification_status"] == "PENDING_REVIEW"

        assert (
            client.post(
                f"/api/v1/evidence/{ev_id}/review",
                headers=off_hdr,
                json={"decision": "VERIFIED", "review_notes": "E2E auditor verified bridge piers photo."},
            ).status_code
            == 201
        )

        # Workflow 5: Risk Fusion v1 -> ExplainAudit Dossier -> Human Audit Review -> v2 Refresh -> Timeline
        rf1 = client.get(f"/api/v1/risk-fusion/projects/{pid}", headers=off_hdr).json()
        assert rf1["version_number"] == 1
        assert rf1["evidence_verification_pct"] == 100.0

        dossier = client.get(f"/api/v1/explain-audit/projects/{pid}", headers=off_hdr).json()
        assert dossier["explanation"]["project_code"] == f"{E2E_PREFIX}FULL1"
        assert len(dossier["recommendations"]) >= 1

        rev = client.post(
            f"/api/v1/explain-audit/projects/{pid}/reviews",
            headers=off_hdr,
            json={
                "review_status": "REVIEWED",
                "rationale": "E2E human review recorded; expenditure variance queued for finance desk.",
            },
        )
        assert rev.status_code == 201
        assert client.get(f"/api/v1/risk-fusion/projects/{pid}", headers=off_hdr).json()["overall_risk_score"] == rf1["overall_risk_score"]

        # Workflow 6 & RBAC Matrix Verification
        # Public endpoints work anonymously & strip internal fields
        assert client.get("/api/v1/projects/public").status_code == 200
        assert client.get(f"/api/v1/projects/public/{pid}").status_code == 200
        assert client.get("/api/v1/geotemporal/public/distribution").status_code == 200
        assert client.get("/api/v1/terra-verify/public/location-summary").status_code == 200

        # Citizen receives public-scoped project response without internal fields & is denied all privileged modules
        cit_proj = client.get(f"/api/v1/projects/{pid}", headers=cit_hdr)
        assert cit_proj.status_code == 200
        assert "contractor_name" not in cit_proj.json()
        assert "created_by_user_id" not in cit_proj.json()

        for priv_path in (
            f"/api/v1/evidence/projects/{pid}",
            f"/api/v1/network-guard/projects/{pid}",
            f"/api/v1/terra-verify/projects/{pid}",
            f"/api/v1/risk-fusion/projects/{pid}",
            f"/api/v1/explain-audit/projects/{pid}",
            "/api/v1/auth/users",
        ):
            assert client.get(priv_path).status_code == 401
            assert client.get(priv_path, headers=cit_hdr).status_code == 403

        # Official denied Admin user management; Admin permitted
        assert client.get("/api/v1/auth/users", headers=off_hdr).status_code == 403
        assert client.get("/api/v1/auth/users", headers=admin_hdr).status_code == 200
    finally:
        _cleanup_e2e()
