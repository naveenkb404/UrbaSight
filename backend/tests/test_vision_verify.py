"""Phase 7 VisionVerify AI & Evidence Processing tests against live PostgreSQL 17."""

import hashlib
import io
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import create_access_token, hash_password
from app.core.storage import LocalEvidenceStorage
from app.main import app
from app.models.user import UserRole
from app.repositories import user_repository

TEST_EMAILS = (
    "pytest-p7-admin@example.com",
    "pytest-p7-official1@example.com",
    "pytest-p7-official2@example.com",
    "pytest-p7-citizen@example.com",
)
CODE_PREFIX = "P7EV-"


def _cleanup() -> None:
    if SessionLocal is None:
        return
    storage = LocalEvidenceStorage()
    db = SessionLocal()
    try:
        rows = db.execute(
            text(
                "SELECT pe.stored_filename "
                "FROM project_evidence pe "
                "JOIN projects p ON p.id = pe.project_id "
                "WHERE p.project_code LIKE :prefix"
            ),
            {"prefix": f"{CODE_PREFIX}%"},
        ).fetchall()
        for (stored_name,) in rows:
            storage.delete(stored_name)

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


def _make_detailed_image(
    fmt: str = "JPEG",
    size: tuple[int, int] = (800, 600),
    pattern: str = "grid",
    with_exif: bool = False,
) -> bytes:
    """Create a deterministic, sharp synthetic image suitable for quality/dHash tests."""
    img = Image.new("RGB", size, (110, 125, 140))
    draw = ImageDraw.Draw(img)
    w, h = size

    if pattern == "grid":
        for x in range(0, w, 24):
            draw.line([(x, 0), (x, h)], fill=(235, 240, 245), width=3)
        for y in range(0, h, 24):
            draw.line([(0, y), (w, y)], fill=(35, 45, 55), width=3)
        draw.rectangle([w // 4, h // 4, 3 * w // 4, 3 * h // 4], outline=(255, 200, 40), width=8)
    elif pattern == "diagonal":
        draw.rectangle([0, 0, w, h], fill=(40, 60, 80))
        for offset in range(-h, w, 30):
            draw.line([(offset, 0), (offset + h, h)], fill=(240, 220, 120), width=6)
        draw.ellipse([w // 3, h // 5, 2 * w // 3, 4 * h // 5], fill=(200, 70, 50), outline=(255, 255, 255), width=6)
    elif pattern == "dark_blank":
        draw.rectangle([0, 0, w, h], fill=(12, 12, 14))

    buf = io.BytesIO()
    if fmt == "JPEG" and with_exif:
        exif = Image.Exif()
        exif[0x010F] = "UrbaCam"
        exif[0x0110] = "FieldUnit-X1"
        exif[0x9003] = "2026:03:15 10:25:30"
        img.save(buf, format="JPEG", quality=92, exif=exif.tobytes())
    else:
        img.save(buf, format=fmt)
    return buf.getvalue()


def _make_minimal_pdf() -> bytes:
    return b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF\n"


@pytest.fixture()
def pg_evidence_env():
    """Provision isolated Phase 7 test accounts in PostgreSQL 17 and clean up DB + files afterward."""
    if not settings.DATABASE_URL or SessionLocal is None:
        pytest.skip("DATABASE_URL is not configured for live Phase 7 evidence tests.")

    _cleanup()
    db = SessionLocal()
    try:
        admin = user_repository.create_user(
            db,
            full_name="P7 Admin",
            email=TEST_EMAILS[0],
            hashed_password=hash_password("AdminPass123"),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
        official1 = user_repository.create_user(
            db,
            full_name="P7 Official One",
            email=TEST_EMAILS[1],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        official2 = user_repository.create_user(
            db,
            full_name="P7 Official Two",
            email=TEST_EMAILS[2],
            hashed_password=hash_password("OfficialPass123"),
            role=UserRole.OFFICIAL,
            is_active=True,
            is_verified=True,
        )
        citizen = user_repository.create_user(
            db,
            full_name="P7 Citizen",
            email=TEST_EMAILS[3],
            hashed_password=hash_password("CitizenPass123"),
            role=UserRole.CITIZEN,
            is_active=True,
            is_verified=False,
        )
        tokens = {
            "admin": create_access_token(subject=admin.id, role=admin.role),
            "official1": create_access_token(subject=official1.id, role=official1.role),
            "official2": create_access_token(subject=official2.id, role=official2.role),
            "citizen": create_access_token(subject=citizen.id, role=citizen.role),
        }
    finally:
        db.close()

    try:
        yield TestClient(app), tokens
    finally:
        _cleanup()


def _create_project(client: TestClient, headers: dict, code: str, progress: float = 65.0) -> int:
    resp = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "project_code": code,
            "project_name": f"Phase 7 Evidence Test Road {code}",
            "project_category": "Road",
            "project_location": "Sector 9, Bengaluru",
            "district": "Bengaluru Urban",
            "state": "Karnataka",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "sanctioned_amount": "5000000.00",
            "expenditure_amount": "3000000.00",
            "start_date": "2025-10-01",
            "expected_completion_date": "2026-12-31",
            "reported_progress": progress,
            "project_status": "in_progress",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_evidence_migration_0005_registered_and_tables_exist():
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    revisions = [rev.revision for rev in script.walk_revisions()]
    assert "0005_evidence_and_vision" in revisions

    if SessionLocal is not None:
        db = SessionLocal()
        try:
            tables = {
                row[0]
                for row in db.execute(
                    text(
                        "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = 'public'"
                    )
                ).fetchall()
            }
            assert {
                "project_evidence",
                "evidence_analyses",
                "evidence_findings",
                "evidence_reviews",
            }.issubset(tables)
        finally:
            db.close()


def test_evidence_upload_validation_security_and_file_retrieval(pg_evidence_env, monkeypatch):
    client, tokens = pg_evidence_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}
    project_id = _create_project(client, admin_hdr, f"{CODE_PREFIX}VAL01")

    # 1. Valid JPEG, PNG, WEBP, PDF uploads + path traversal sanitization
    jpeg_bytes = _make_detailed_image("JPEG", (640, 480))
    png_bytes = _make_detailed_image("PNG", (640, 480))
    webp_bytes = _make_detailed_image("WEBP", (640, 480))
    pdf_bytes = _make_minimal_pdf()

    resp_jpg = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("../../etc/passwd.jpg", jpeg_bytes, "image/jpeg")},
        data={"evidence_type": "construction_photo", "title": "Road Bed Photo"},
    )
    assert resp_jpg.status_code == 201, resp_jpg.text
    jpg_data = resp_jpg.json()
    assert jpg_data["sha256_checksum"] == hashlib.sha256(jpeg_bytes).hexdigest()
    assert jpg_data["mime_type"] == "image/jpeg"
    assert jpg_data["processing_status"] == "VALIDATED"
    assert jpg_data["verification_status"] == "PENDING_REVIEW"
    assert ".." not in jpg_data["original_filename"]
    assert "/" not in jpg_data["original_filename"]
    assert "stored_filename" not in jpg_data

    # Secure file retrieval preserves exact bytes and security headers
    file_resp = client.get(f"/api/v1/evidence/{jpg_data['id']}/file", headers=admin_hdr)
    assert file_resp.status_code == 200
    assert file_resp.content == jpeg_bytes
    assert file_resp.headers.get("x-content-type-options") == "nosniff"
    assert "no-store" in (file_resp.headers.get("cache-control") or "")

    # PNG, WEBP, PDF uploads succeed
    for fname, content, mime, etype in [
        ("site.png", png_bytes, "image/png", "progress_photo"),
        ("site.webp", webp_bytes, "image/webp", "infrastructure_photo"),
        ("certificate.pdf", pdf_bytes, "application/pdf", "supporting_document"),
    ]:
        r = client.post(
            f"/api/v1/evidence/projects/{project_id}/upload",
            headers=admin_hdr,
            files={"file": (fname, content, mime)},
            data={"evidence_type": etype},
        )
        assert r.status_code == 201, r.text
        assert r.json()["mime_type"] == mime

    # 2. Unsupported file format -> 415
    r_bad_type = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("script.sh", b"#!/bin/sh\necho hi\n", "text/plain")},
        data={"evidence_type": "progress_photo"},
    )
    assert r_bad_type.status_code == 415

    # 3. MIME mismatch (PNG bytes declared as image/jpeg) -> 400
    r_mismatch = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("spoof.jpg", png_bytes, "image/jpeg")},
        data={"evidence_type": "progress_photo"},
    )
    assert r_mismatch.status_code == 400

    # 4. Corrupted image (valid JPEG magic header, invalid body) -> 400
    r_corrupt = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("broken.jpg", b"\xff\xd8\xff\xe0" + b"corrupted_bytes" * 20, "image/jpeg")},
        data={"evidence_type": "progress_photo"},
    )
    assert r_corrupt.status_code == 400

    # 5. Tiny image below minimum 32x32 -> 400
    tiny_png = _make_detailed_image("PNG", (16, 16))
    r_tiny = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("tiny.png", tiny_png, "image/png")},
        data={"evidence_type": "progress_photo"},
    )
    assert r_tiny.status_code == 400

    # 6. File size limit enforcement -> 413
    monkeypatch.setattr(settings, "MAX_EVIDENCE_UPLOAD_BYTES", 512)
    r_oversize = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("too_big.jpg", jpeg_bytes, "image/jpeg")},
        data={"evidence_type": "progress_photo"},
    )
    assert r_oversize.status_code == 413


def test_vision_verify_quality_exif_classification_and_duplicate_detection(pg_evidence_env):
    client, tokens = pg_evidence_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}
    project_id = _create_project(client, admin_hdr, f"{CODE_PREFIX}VIS01")

    # 1. Sharp JPEG with EXIF metadata
    sharp_exif_jpg = _make_detailed_image("JPEG", (900, 600), pattern="grid", with_exif=True)
    up1 = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("field_sharp.jpg", sharp_exif_jpg, "image/jpeg")},
        data={"evidence_type": "progress_photo", "title": "Sharp Road Section"},
    )
    assert up1.status_code == 201
    ev1_id = up1.json()["id"]

    an1 = client.post(f"/api/v1/vision-verify/evidence/{ev1_id}/analyze", headers=admin_hdr)
    assert an1.status_code == 200, an1.text
    an1_data = an1.json()
    assert an1_data["pipeline_status"] == "COMPLETED"
    assert an1_data["image_quality"] in {"GOOD", "ACCEPTABLE"}
    assert an1_data["image_width"] == 900
    assert an1_data["image_height"] == 600
    assert an1_data["exif_metadata"]["has_exif"] is True
    assert an1_data["exif_metadata"]["camera_make"] == "UrbaCam"
    assert "unverified" in an1_data["exif_metadata"]["trust_notice"].lower()
    assert an1_data["predicted_category"] in {"INSUFFICIENT_CONFIDENCE", "UNKNOWN"}
    assert len(an1_data["pipeline_stages"]) >= 8

    # Confirm EXIF capture_timestamp persisted separately from uploaded_at & NEVER auto-verified
    ev1_detail = client.get(f"/api/v1/evidence/{ev1_id}", headers=admin_hdr).json()
    assert ev1_detail["processing_status"] == "ANALYZED"
    assert ev1_detail["capture_timestamp"] is not None
    assert ev1_detail["capture_timestamp"].startswith("2026-03-15")
    assert ev1_detail["verification_status"] == "PENDING_REVIEW"

    # 2. Dark blank PNG without EXIF -> LOW_QUALITY or UNUSABLE
    dark_png = _make_detailed_image("PNG", (240, 180), pattern="dark_blank", with_exif=False)
    up2 = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("dark_frame.png", dark_png, "image/png")},
        data={"evidence_type": "progress_photo"},
    )
    assert up2.status_code == 201
    ev2_id = up2.json()["id"]

    an2 = client.post(f"/api/v1/vision-verify/evidence/{ev2_id}/analyze", headers=admin_hdr)
    assert an2.status_code == 200
    an2_data = an2.json()
    assert an2_data["image_quality"] in {"LOW_QUALITY", "UNUSABLE"}
    assert an2_data["exif_metadata"]["has_exif"] is False
    assert any(
        f["finding_code"] in {"IMAGE_QUALITY_LOW_QUALITY", "IMAGE_QUALITY_UNUSABLE"}
        for f in an2_data["findings"]
    )
    assert any(f["finding_code"] == "EXIF_METADATA_ABSENT" for f in an2_data["findings"])

    ev2_detail = client.get(f"/api/v1/evidence/{ev2_id}", headers=admin_hdr).json()
    assert ev2_detail["capture_timestamp"] is None

    # 3. Exact checksum duplicate of first JPEG -> EXACT_CHECKSUM_DUPLICATE finding
    up3 = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("duplicate_copy.jpg", sharp_exif_jpg, "image/jpeg")},
        data={"evidence_type": "progress_photo"},
    )
    assert up3.status_code == 201
    ev3_id = up3.json()["id"]

    an3 = client.post(f"/api/v1/vision-verify/evidence/{ev3_id}/analyze", headers=admin_hdr)
    assert an3.status_code == 200
    an3_data = an3.json()
    assert an3_data["comparison_summary"]["exact_duplicate_count"] >= 1
    assert "not proof of fraud" in an3_data["comparison_summary"]["comparison_note"].lower()
    dup_findings = [f for f in an3_data["findings"] if f["finding_code"] == "EXACT_DUPLICATE_IMAGE"]
    assert len(dup_findings) == 1

    # GET /analysis returns latest stored analysis
    get_an3 = client.get(f"/api/v1/vision-verify/evidence/{ev3_id}/analysis", headers=admin_hdr)
    assert get_an3.status_code == 200
    assert get_an3.json()["id"] == an3_data["id"]


def test_before_after_progress_comparison_and_human_review_workflow(pg_evidence_env):
    client, tokens = pg_evidence_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}
    project_low_id = _create_project(client, admin_hdr, f"{CODE_PREFIX}PRG00", progress=20.0)
    project_id = _create_project(client, admin_hdr, f"{CODE_PREFIX}PRG01", progress=80.0)

    # 1a. Low reported progress + zero evidence -> INSUFFICIENT_EVIDENCE
    comp_low = client.get(
        f"/api/v1/vision-verify/projects/{project_low_id}/progress-comparison",
        headers=admin_hdr,
    )
    assert comp_low.status_code == 200
    assert comp_low.json()["consistency_status"] == "INSUFFICIENT_EVIDENCE"

    # 1b. High reported progress (>=50%) + zero evidence -> POTENTIAL_INCONSISTENCY
    comp_empty = client.get(
        f"/api/v1/vision-verify/projects/{project_id}/progress-comparison",
        headers=admin_hdr,
    )
    assert comp_empty.status_code == 200
    assert comp_empty.json()["consistency_status"] == "POTENTIAL_INCONSISTENCY"

    # 2. Upload distinct before_photo and after_photo and analyze both
    before_img = _make_detailed_image("PNG", (800, 600), pattern="grid")
    after_img = _make_detailed_image("PNG", (800, 600), pattern="diagonal")

    ev_before = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("before.png", before_img, "image/png")},
        data={"evidence_type": "before_photo", "title": "Pre-Construction"},
    ).json()
    ev_after = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("after.png", after_img, "image/png")},
        data={"evidence_type": "after_photo", "title": "Post-Milestone"},
    ).json()

    assert client.post(f"/api/v1/vision-verify/evidence/{ev_before['id']}/analyze", headers=admin_hdr).status_code == 200
    assert client.post(f"/api/v1/vision-verify/evidence/{ev_after['id']}/analyze", headers=admin_hdr).status_code == 200

    # Before human verification -> REQUIRES_HUMAN_REVIEW and before/after summary populated
    summary = client.get(f"/api/v1/vision-verify/projects/{project_id}/summary", headers=admin_hdr).json()
    assert summary["total_evidence"] == 2
    assert summary["analyzed_count"] == 2
    assert summary["pending_review_count"] == 2
    assert summary["verified_count"] == 0
    assert summary["before_after_available"] is True
    assert summary["before_after_comparison"]["visual_change_indicator_pct"] >= 0.0
    assert summary["before_after_comparison"]["perceptual_similarity_pct"] <= 100.0
    assert "caveat" in summary["before_after_comparison"]

    comp_unverified = client.get(
        f"/api/v1/vision-verify/projects/{project_id}/progress-comparison",
        headers=admin_hdr,
    ).json()
    assert comp_unverified["consistency_status"] == "REQUIRES_HUMAN_REVIEW"

    # 3. Record explicit human verification decisions
    rev1 = client.post(
        f"/api/v1/evidence/{ev_before['id']}/review",
        headers=admin_hdr,
        json={"decision": "VERIFIED", "review_notes": "Site baseline confirmed against engineering log."},
    )
    assert rev1.status_code == 201, rev1.text
    assert rev1.json()["decision"] == "VERIFIED"

    rev2 = client.post(
        f"/api/v1/evidence/{ev_after['id']}/review",
        headers=admin_hdr,
        json={"decision": "VERIFIED", "review_notes": "Paving progress confirmed during field audit."},
    )
    assert rev2.status_code == 201

    history = client.get(f"/api/v1/evidence/{ev_before['id']}/review-history", headers=admin_hdr)
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["decision"] == "VERIFIED"

    # 4. After human verification -> CONSISTENT_WITH_REPORTED_PROGRESS
    comp_verified = client.get(
        f"/api/v1/vision-verify/projects/{project_id}/progress-comparison",
        headers=admin_hdr,
    ).json()
    assert comp_verified["verified_evidence_count"] == 2
    assert comp_verified["consistency_status"] == "CONSISTENT_WITH_REPORTED_PROGRESS"
    assert "human auditor review" in comp_verified["reliability_note"].lower()
    assert "cannot independently establish" in comp_verified["analysis_disclaimer"].lower()


def test_evidence_and_vision_rbac_and_archival_isolation(pg_evidence_env):
    client, tokens = pg_evidence_env
    admin_hdr = {"Authorization": f"Bearer {tokens['admin']}"}
    off1_hdr = {"Authorization": f"Bearer {tokens['official1']}"}
    off2_hdr = {"Authorization": f"Bearer {tokens['official2']}"}
    cit_hdr = {"Authorization": f"Bearer {tokens['citizen']}"}

    # Official 1 creates a project and uploads evidence
    project_id = _create_project(client, off1_hdr, f"{CODE_PREFIX}RBAC1")
    img_bytes = _make_detailed_image("PNG", (640, 480))

    up_off1 = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=off1_hdr,
        files={"file": ("off1_site.png", img_bytes, "image/png")},
        data={"evidence_type": "progress_photo"},
    )
    assert up_off1.status_code == 201
    ev_off1_id = up_off1.json()["id"]

    # Anonymous user -> 401 across evidence & VisionVerify endpoints
    assert client.get(f"/api/v1/evidence/projects/{project_id}").status_code == 401
    assert client.get(f"/api/v1/evidence/{ev_off1_id}").status_code == 401
    assert client.get(f"/api/v1/evidence/{ev_off1_id}/file").status_code == 401
    assert client.post(f"/api/v1/vision-verify/evidence/{ev_off1_id}/analyze").status_code == 401
    assert client.get(f"/api/v1/vision-verify/projects/{project_id}/summary").status_code == 401
    assert client.get(f"/api/v1/vision-verify/projects/{project_id}/progress-comparison").status_code == 401

    # Public Citizen -> 403 across evidence & VisionVerify endpoints
    assert client.get(f"/api/v1/evidence/projects/{project_id}", headers=cit_hdr).status_code == 403
    assert client.get(f"/api/v1/evidence/{ev_off1_id}", headers=cit_hdr).status_code == 403
    assert client.get(f"/api/v1/evidence/{ev_off1_id}/file", headers=cit_hdr).status_code == 403
    assert client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=cit_hdr,
        files={"file": ("cit.png", img_bytes, "image/png")},
        data={"evidence_type": "progress_photo"},
    ).status_code == 403
    assert client.post(f"/api/v1/vision-verify/evidence/{ev_off1_id}/analyze", headers=cit_hdr).status_code == 403
    assert client.get(f"/api/v1/vision-verify/projects/{project_id}/summary", headers=cit_hdr).status_code == 403
    assert client.get(f"/api/v1/vision-verify/projects/{project_id}/progress-comparison", headers=cit_hdr).status_code == 403
    assert client.post(
        f"/api/v1/evidence/{ev_off1_id}/review",
        headers=cit_hdr,
        json={"decision": "VERIFIED", "review_notes": "Citizen attempt"},
    ).status_code == 403

    # Official 2 (unrelated official) -> 403 on Official 1's project & evidence
    assert client.get(f"/api/v1/evidence/projects/{project_id}", headers=off2_hdr).status_code == 403
    assert client.get(f"/api/v1/evidence/{ev_off1_id}", headers=off2_hdr).status_code == 403
    assert client.get(f"/api/v1/evidence/{ev_off1_id}/file", headers=off2_hdr).status_code == 403
    assert client.post(f"/api/v1/vision-verify/evidence/{ev_off1_id}/analyze", headers=off2_hdr).status_code == 403
    assert client.delete(f"/api/v1/evidence/{ev_off1_id}", headers=off2_hdr).status_code == 403

    # Admin uploads evidence on Official 1's project; Official 1 cannot archive Admin's evidence
    up_admin = client.post(
        f"/api/v1/evidence/projects/{project_id}/upload",
        headers=admin_hdr,
        files={"file": ("admin_audit.png", img_bytes, "image/png")},
        data={"evidence_type": "infrastructure_photo"},
    )
    assert up_admin.status_code == 201
    ev_admin_id = up_admin.json()["id"]

    assert client.delete(f"/api/v1/evidence/{ev_admin_id}", headers=off1_hdr).status_code == 403

    # Official 1 can archive own evidence; Admin can archive Admin's evidence
    arch_off1 = client.delete(f"/api/v1/evidence/{ev_off1_id}", headers=off1_hdr)
    assert arch_off1.status_code == 200
    assert arch_off1.json()["is_archived"] is True
    assert client.get(f"/api/v1/evidence/{ev_off1_id}", headers=off1_hdr).status_code == 404
    assert client.get(f"/api/v1/evidence/{ev_off1_id}/file", headers=off1_hdr).status_code == 404

    arch_admin = client.delete(f"/api/v1/evidence/{ev_admin_id}", headers=admin_hdr)
    assert arch_admin.status_code == 200
    assert client.get(f"/api/v1/evidence/projects/{project_id}", headers=admin_hdr).json()["total"] == 0
