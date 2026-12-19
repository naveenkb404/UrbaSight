"""Controlled, idempotent SIH demonstration dataset seeder and cleaner.

All seeded records are explicitly fictional and prefixed with 'SIH-DEMO-'.
Never runs automatically on startup, refuses to run when ENVIRONMENT=production,
never alters real project records, and preserves the permanent Administrator account.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import io
from typing import Any, Dict, List
from uuid import uuid4

from PIL import Image, ImageDraw
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import get_evidence_storage
from app.models.evidence import ProjectEvidence
from app.models.project import Project
from app.models.user import User, UserRole
from app.repositories import evidence_repository
from app.schemas.explain_audit import AuditReviewCreateRequest
from app.schemas.vision_verify import EvidenceReviewRequest
from app.services import (
    evidence_service,
    explain_audit_service,
    risk_fusion_service,
    vision_verify_service,
)

DEMO_CODE_PREFIX = "SIH-DEMO-"

DEMO_SCENARIOS: List[Dict[str, Any]] = [
    {
        "project_code": "SIH-DEMO-01",
        "project_name": "[SYNTHETIC DEMO] Solar Streetlight Corridor — Sector 4",
        "description": "Synthetic normal baseline project progressing on schedule with human-verified site photograph.",
        "project_category": "Community",
        "contractor_name": "Synthetic GreenGrid Electricals",
        "implementing_authority": "Synthetic Municipal Energy Cell",
        "project_location": "Sector 4 Civic Avenue, Bengaluru",
        "district": "Bengaluru Urban",
        "state": "Karnataka",
        "city": "Bengaluru",
        "latitude": Decimal("12.935200"),
        "longitude": Decimal("77.624500"),
        "sanctioned_amount": Decimal("42.00"),
        "expenditure_amount": Decimal("22.00"),
        "start_date": date(2026, 6, 1),
        "expected_completion_date": date(2027, 6, 1),
        "reported_progress": Decimal("52.00"),
        "project_status": "in_progress",
        "evidence_plan": "verified_sharp",
    },
    {
        "project_code": "SIH-DEMO-02",
        "project_name": "[SYNTHETIC DEMO] Rural Primary Health Sub-Centre Annex",
        "description": "Synthetic delayed infrastructure project past expected completion date.",
        "project_category": "Healthcare",
        "contractor_name": "Synthetic CareBuild Civil Co",
        "implementing_authority": "Synthetic District Health Engineering Wing",
        "project_location": "Pollachi Main Road, Coimbatore",
        "district": "Coimbatore",
        "state": "Tamil Nadu",
        "city": "Coimbatore",
        "latitude": Decimal("11.016800"),
        "longitude": Decimal("76.955800"),
        "sanctioned_amount": Decimal("55.00"),
        "expenditure_amount": Decimal("32.00"),
        "start_date": date(2024, 3, 1),
        "expected_completion_date": date(2025, 9, 1),
        "reported_progress": Decimal("44.00"),
        "project_status": "in_progress",
        "evidence_plan": None,
    },
    {
        "project_code": "SIH-DEMO-03",
        "project_name": "[SYNTHETIC DEMO] Stormwater Culvert Widening — Zone B",
        "description": "Synthetic project with expenditure (88%) significantly ahead of reported progress (25%).",
        "project_category": "Water",
        "contractor_name": "Synthetic Deccan Drain Works",
        "implementing_authority": "Synthetic Urban Drainage Authority",
        "project_location": "Zone B Industrial Bypass, Pune",
        "district": "Pune",
        "state": "Maharashtra",
        "city": "Pune",
        "latitude": Decimal("18.520400"),
        "longitude": Decimal("73.856700"),
        "sanctioned_amount": Decimal("60.00"),
        "expenditure_amount": Decimal("52.80"),
        "start_date": date(2025, 11, 1),
        "expected_completion_date": date(2027, 3, 1),
        "reported_progress": Decimal("25.00"),
        "project_status": "in_progress",
        "evidence_plan": None,
    },
    {
        "project_code": "SIH-DEMO-04",
        "project_name": "[SYNTHETIC DEMO] Community Overhead Water Tank",
        "description": "Synthetic project exceeding sanctioned budget (118% utilization overrun).",
        "project_category": "Water",
        "contractor_name": "Synthetic HydroSpan Builders",
        "implementing_authority": "Synthetic Rural Water Supply Board",
        "project_location": "Block C Tank Road, Hassan",
        "district": "Hassan",
        "state": "Karnataka",
        "city": "Hassan",
        "latitude": Decimal("13.007200"),
        "longitude": Decimal("76.096200"),
        "sanctioned_amount": Decimal("50.00"),
        "expenditure_amount": Decimal("59.00"),
        "start_date": date(2025, 4, 1),
        "expected_completion_date": date(2027, 1, 15),
        "reported_progress": Decimal("68.00"),
        "project_status": "in_progress",
        "evidence_plan": None,
    },
    {
        "project_code": "SIH-DEMO-05",
        "project_name": "[SYNTHETIC DEMO] Ward 9 Anganwadi Modernization",
        "description": "Synthetic project reporting 72% completion with zero submitted photographic evidence.",
        "project_category": "Education",
        "contractor_name": "Synthetic Malabar Civic Builders",
        "implementing_authority": "Synthetic Block Development Office",
        "project_location": "Ward 9 School Lane, Kochi",
        "district": "Ernakulam",
        "state": "Kerala",
        "city": "Kochi",
        "latitude": Decimal("9.931200"),
        "longitude": Decimal("76.267300"),
        "sanctioned_amount": Decimal("28.00"),
        "expenditure_amount": Decimal("19.50"),
        "start_date": date(2025, 9, 1),
        "expected_completion_date": date(2027, 2, 1),
        "reported_progress": Decimal("72.00"),
        "project_status": "in_progress",
        "evidence_plan": None,
    },
    {
        "project_code": "SIH-DEMO-06",
        "project_name": "[SYNTHETIC DEMO] Sub-District Digital Library Wing",
        "description": "Synthetic project reporting 82% progress supported only by an unusable dark unverified image.",
        "project_category": "Education",
        "contractor_name": "Synthetic EduStruct Associates",
        "implementing_authority": "Synthetic District Education Works",
        "project_location": "Library Circle, Mangaluru",
        "district": "Dakshina Kannada",
        "state": "Karnataka",
        "city": "Mangaluru",
        "latitude": Decimal("12.914100"),
        "longitude": Decimal("74.856000"),
        "sanctioned_amount": Decimal("35.00"),
        "expenditure_amount": Decimal("26.00"),
        "start_date": date(2025, 8, 1),
        "expected_completion_date": date(2027, 4, 1),
        "reported_progress": Decimal("82.00"),
        "project_status": "in_progress",
        "evidence_plan": "dark_unusable",
    },
    {
        "project_code": "SIH-DEMO-07",
        "project_name": "[SYNTHETIC DEMO] Eastern Ring Road Corridor Upgrade (Multi-Signal Showcase)",
        "description": "Synthetic multi-signal showcase combining budget overrun, schedule delay, concentrated contractor-authority network, near-duplicate coordinates, and unverified evidence.",
        "project_category": "Road",
        "contractor_name": "Synthetic Apex Civic Infra Consortium",
        "implementing_authority": "Synthetic State Civic Works Board",
        "project_location": "Eastern Ring Road Km 4.2, Bengaluru",
        "district": "Bengaluru Urban",
        "state": "Karnataka",
        "city": "Bengaluru",
        "latitude": Decimal("12.971600"),
        "longitude": Decimal("77.594600"),
        "sanctioned_amount": Decimal("120.00"),
        "expenditure_amount": Decimal("144.00"),
        "start_date": date(2024, 1, 15),
        "expected_completion_date": date(2025, 6, 30),
        "reported_progress": Decimal("58.00"),
        "project_status": "in_progress",
        "evidence_plan": "unverified_duplicate",
        "seed_audit_review": True,
    },
    {
        "project_code": "SIH-DEMO-08",
        "project_name": "[SYNTHETIC DEMO] Heritage Arterial Road Strengthening",
        "description": "Synthetic concentrated contractor & repeated authority project (District 2) with cost and schedule pressure.",
        "project_category": "Road",
        "contractor_name": "Synthetic Apex Civic Infra Consortium",
        "implementing_authority": "Synthetic State Civic Works Board",
        "project_location": "Outer Ring Junction, Mysuru",
        "district": "Mysuru",
        "state": "Karnataka",
        "city": "Mysuru",
        "latitude": Decimal("12.295800"),
        "longitude": Decimal("76.639400"),
        "sanctioned_amount": Decimal("95.00"),
        "expenditure_amount": Decimal("112.00"),
        "start_date": date(2024, 4, 1),
        "expected_completion_date": date(2025, 10, 1),
        "reported_progress": Decimal("46.00"),
        "project_status": "in_progress",
        "evidence_plan": None,
    },
    {
        "project_code": "SIH-DEMO-09",
        "project_name": "[SYNTHETIC DEMO] District Connector Highway Link",
        "description": "Synthetic concentrated contractor & repeated authority project (District 3) establishing multi-district footprint.",
        "project_category": "Road",
        "contractor_name": "Synthetic Apex Civic Infra Consortium",
        "implementing_authority": "Synthetic State Civic Works Board",
        "project_location": "Sugar Mill Bypass, Mandya",
        "district": "Mandya",
        "state": "Karnataka",
        "city": "Mandya",
        "latitude": Decimal("12.521800"),
        "longitude": Decimal("76.895100"),
        "sanctioned_amount": Decimal("85.00"),
        "expenditure_amount": Decimal("38.00"),
        "start_date": date(2026, 2, 1),
        "expected_completion_date": date(2027, 8, 1),
        "reported_progress": Decimal("40.00"),
        "project_status": "in_progress",
        "evidence_plan": None,
    },
    {
        "project_code": "SIH-DEMO-10",
        "project_name": "[SYNTHETIC DEMO] Ward 3 Drainage Desilting (GPS Placeholder Anomaly)",
        "description": "Synthetic project with (0, 0) Null Island placeholder coordinates for TerraVerify detection.",
        "project_category": "Water",
        "contractor_name": "Synthetic Metro Utility Services",
        "implementing_authority": "Synthetic Municipal Stormwater Wing",
        "project_location": "Ward 3 Canal Stretch, Bengaluru",
        "district": "Bengaluru Urban",
        "state": "Karnataka",
        "city": "Bengaluru",
        "latitude": Decimal("0.000000"),
        "longitude": Decimal("0.000000"),
        "sanctioned_amount": Decimal("24.00"),
        "expenditure_amount": Decimal("10.00"),
        "start_date": date(2026, 5, 1),
        "expected_completion_date": date(2027, 5, 1),
        "reported_progress": Decimal("35.00"),
        "project_status": "in_progress",
        "evidence_plan": None,
    },
    {
        "project_code": "SIH-DEMO-11",
        "project_name": "[SYNTHETIC DEMO] Eastern Ring Road Resurfacing Lot B (Near-Duplicate Location)",
        "description": "Synthetic project recorded ~11m from SIH-DEMO-07 with conflicting district metadata and same contractor/authority.",
        "project_category": "Road",
        "contractor_name": "Synthetic Apex Civic Infra Consortium",
        "implementing_authority": "Synthetic State Civic Works Board",
        "project_location": "Eastern Ring Road Km 4.21",
        "district": "Ramanagara",
        "state": "Karnataka",
        "city": "Bengaluru",
        "latitude": Decimal("12.971700"),
        "longitude": Decimal("77.594600"),
        "sanctioned_amount": Decimal("68.00"),
        "expenditure_amount": Decimal("34.00"),
        "start_date": date(2026, 3, 1),
        "expected_completion_date": date(2027, 4, 1),
        "reported_progress": Decimal("48.00"),
        "project_status": "in_progress",
        "evidence_plan": None,
    },
    {
        "project_code": "SIH-DEMO-12",
        "project_name": "[SYNTHETIC DEMO] Pending Baseline Village Footbridge (Insufficient Data)",
        "description": "Synthetic sparse project record missing budget, dates, coordinates, contractor, authority, and evidence.",
        "project_category": "Road",
        "contractor_name": None,
        "implementing_authority": None,
        "project_location": "Unmapped Hamlet Crossing",
        "district": "Tumakuru",
        "state": "Karnataka",
        "city": None,
        "latitude": None,
        "longitude": None,
        "sanctioned_amount": Decimal("0.00"),
        "expenditure_amount": Decimal("0.00"),
        "start_date": None,
        "expected_completion_date": None,
        "reported_progress": Decimal("0.00"),
        "project_status": "Sanctioned",
        "evidence_plan": None,
    },
]


def _make_demo_png(pattern: str) -> bytes:
    img = Image.new("RGB", (640, 480), (110, 130, 150))
    draw = ImageDraw.Draw(img)
    if pattern == "sharp":
        for x in range(0, 640, 24):
            draw.line([(x, 0), (x, 480)], fill=(235, 245, 250), width=3)
        for y in range(0, 480, 24):
            draw.line([(0, y), (640, y)], fill=(30, 45, 60), width=3)
        draw.rectangle([140, 100, 500, 380], outline=(255, 210, 60), width=8)
    elif pattern == "dark":
        draw.rectangle([0, 0, 640, 480], fill=(10, 10, 12))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _attach_demo_evidence(
    db: Session,
    *,
    project: Project,
    admin_user: User,
    plan: str,
) -> int:
    existing_items, _ = evidence_repository.list_for_project(
        db, project_id=project.id, include_archived=True, page=1, page_size=10
    )
    if existing_items:
        return 0

    storage = get_evidence_storage()
    created_count = 0

    def _save_photo(content: bytes, orig_name: str, ev_type: str, title: str, verify: bool = False) -> None:
        nonlocal created_count
        stored_name = f"{uuid4().hex}.png"
        storage.save_bytes(stored_name, content)
        record = evidence_repository.create_evidence(
            db,
            evidence_uid=f"EV-DEMO-{uuid4().hex[:8].upper()}",
            project_id=project.id,
            submitted_by_user_id=admin_user.id,
            evidence_type=ev_type,
            title=title,
            notes="Synthetic SIH demonstration photograph generated programmatically.",
            original_filename=orig_name,
            stored_filename=stored_name,
            mime_type="image/png",
            file_size_bytes=len(content),
            sha256_checksum=hashlib.sha256(content).hexdigest(),
            processing_status="VALIDATED",
            verification_status="PENDING_REVIEW",
        )
        vision_verify_service.analyze_evidence(db, evidence_id=record.id, current_user=admin_user)
        if verify:
            evidence_service.submit_human_review(
                db,
                evidence_id=record.id,
                payload=EvidenceReviewRequest(
                    decision="VERIFIED",
                    review_notes="Synthetic demo baseline photograph approved by field auditor.",
                ),
                current_user=admin_user,
            )
        created_count += 1

    if plan == "verified_sharp":
        _save_photo(
            _make_demo_png("sharp"),
            "sih_demo_sector4_progress.png",
            "progress_photo",
            "[SYNTHETIC DEMO] Verified Solar Pole Installation",
            verify=True,
        )
    elif plan == "dark_unusable":
        _save_photo(
            _make_demo_png("dark"),
            "sih_demo_low_quality_frame.png",
            "progress_photo",
            "[SYNTHETIC DEMO] Low-Light Unclear Interior Photo",
            verify=False,
        )
    elif plan == "unverified_duplicate":
        sharp_bytes = _make_demo_png("sharp")
        _save_photo(
            sharp_bytes,
            "sih_demo_ring_road_stage1.png",
            "before_photo",
            "[SYNTHETIC DEMO] Ring Road Chainage 4+200 (Stage 1)",
            verify=False,
        )
        _save_photo(
            sharp_bytes,
            "sih_demo_ring_road_stage2_copy.png",
            "after_photo",
            "[SYNTHETIC DEMO] Ring Road Chainage 4+200 (Re-uploaded Copy)",
            verify=False,
        )

    return created_count


def _get_seed_admin(db: Session) -> User:
    admin = db.execute(
        select(User)
        .where(User.role == UserRole.ADMIN.value, User.is_active.is_(True))
        .order_by(User.id.asc())
        .limit(1)
    ).scalars().first()
    if admin is None:
        raise RuntimeError(
            "No active Administrator account exists. Run `python -m app.cli bootstrap-admin` first."
        )
    return admin


def seed_demo_dataset(db: Session) -> Dict[str, Any]:
    """Idempotently seed all 12 synthetic SIH demonstration scenarios."""
    if settings.ENVIRONMENT.strip().lower() == "production":
        raise RuntimeError("Refusing to seed synthetic demo data when ENVIRONMENT=production.")

    admin = _get_seed_admin(db)
    created_projects = 0
    existing_projects = 0
    created_evidence = 0
    seeded_projects: List[Project] = []

    for spec in DEMO_SCENARIOS:
        code = spec["project_code"]
        proj = db.execute(select(Project).where(Project.project_code == code)).scalars().first()
        if proj is None:
            proj = Project(
                project_code=code,
                project_name=spec["project_name"],
                description=spec["description"],
                project_category=spec["project_category"],
                contractor_name=spec["contractor_name"],
                implementing_authority=spec["implementing_authority"],
                project_location=spec["project_location"],
                district=spec["district"],
                state=spec["state"],
                city=spec["city"],
                latitude=spec["latitude"],
                longitude=spec["longitude"],
                sanctioned_amount=spec["sanctioned_amount"],
                expenditure_amount=spec["expenditure_amount"],
                start_date=spec["start_date"],
                expected_completion_date=spec["expected_completion_date"],
                reported_progress=spec["reported_progress"],
                project_status=spec["project_status"],
                created_by_user_id=admin.id,
            )
            db.add(proj)
            db.commit()
            db.refresh(proj)
            created_projects += 1
        else:
            existing_projects += 1
        seeded_projects.append(proj)

        plan = spec.get("evidence_plan")
        if plan:
            created_evidence += _attach_demo_evidence(
                db, project=proj, admin_user=admin, plan=plan
            )

    # Run Risk Fusion for all seeded demo projects (only create v1 if none exists, keeping idempotent)
    assessments_created = 0
    reviews_created = 0
    for spec, proj in zip(DEMO_SCENARIOS, seeded_projects):
        assm = risk_fusion_service.get_or_create_project_assessment(
            db, project_id=proj.id, current_user=admin
        )
        if assm.version_number == 1:
            assessments_created += 1

        if spec.get("seed_audit_review"):
            existing_revs = explain_audit_service.list_project_reviews(
                db, project_id=proj.id, current_user=admin
            )
            if existing_revs.total == 0:
                explain_audit_service.create_project_review(
                    db,
                    project_id=proj.id,
                    payload=AuditReviewCreateRequest(
                        review_status="UNDER_INVESTIGATION",
                        rationale=(
                            "Synthetic demo audit review: multi-engine signals (cost overrun, schedule delay, "
                            "near-duplicate geotag, and repeated contractor-authority awards) queued for field verification."
                        ),
                        investigation_notes="Scheduled joint measurement-book and physical site boundary check.",
                        flagged_finding_ids=assm.contributing_signal_ids[:4],
                        requested_documentation="Revised administrative sanction, stage measurement books, fresh georeferenced site photos.",
                    ),
                    current_user=admin,
                )
                reviews_created += 1

    return {
        "status": "SEEDED",
        "total_scenarios": len(DEMO_SCENARIOS),
        "created_projects": created_projects,
        "existing_projects": existing_projects,
        "created_evidence": created_evidence,
        "assessments_ready": assessments_created,
        "reviews_created": reviews_created,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def clean_demo_dataset(db: Session) -> Dict[str, Any]:
    """Remove ONLY 'SIH-DEMO-%' synthetic projects, cascading records, and their stored files."""
    if settings.ENVIRONMENT.strip().lower() == "production":
        raise RuntimeError("Refusing to run demo cleanup when ENVIRONMENT=production.")

    storage = get_evidence_storage()
    ev_rows = db.execute(
        text(
            "SELECT pe.stored_filename "
            "FROM project_evidence pe "
            "JOIN projects p ON p.id = pe.project_id "
            "WHERE p.project_code LIKE :prefix"
        ),
        {"prefix": f"{DEMO_CODE_PREFIX}%"},
    ).fetchall()

    deleted_files = 0
    for (stored_name,) in ev_rows:
        try:
            if storage.exists(stored_name):
                storage.delete(stored_name)
                deleted_files += 1
        except ValueError:
            pass

    res = db.execute(
        text("DELETE FROM projects WHERE project_code LIKE :prefix"),
        {"prefix": f"{DEMO_CODE_PREFIX}%"},
    )
    db.commit()
    return {
        "status": "CLEANED",
        "deleted_projects": int(res.rowcount or 0),
        "deleted_evidence_files": deleted_files,
        "preserved_real_records": True,
    }
