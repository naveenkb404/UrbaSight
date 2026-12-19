from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.evidence import (
    EvidenceAnalysis,
    EvidenceFinding,
    EvidenceReview,
    ProjectEvidence,
)


def create_evidence(db: Session, **fields: Any) -> ProjectEvidence:
    record = ProjectEvidence(**fields)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_by_id(db: Session, evidence_id: int) -> Optional[ProjectEvidence]:
    return db.get(ProjectEvidence, evidence_id)


def list_for_project(
    db: Session,
    *,
    project_id: int,
    include_archived: bool = False,
    page: int = 1,
    page_size: int = 50,
) -> Tuple[List[ProjectEvidence], int]:
    filters = [ProjectEvidence.project_id == project_id]
    if not include_archived:
        filters.append(ProjectEvidence.is_archived.is_(False))

    total = int(
        db.execute(select(func.count(ProjectEvidence.id)).where(*filters)).scalar_one()
    )
    items = list(
        db.execute(
            select(ProjectEvidence)
            .where(*filters)
            .order_by(ProjectEvidence.uploaded_at.desc(), ProjectEvidence.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    return items, total


def find_checksum_matches(
    db: Session,
    *,
    sha256_checksum: str,
    exclude_evidence_id: int,
) -> List[ProjectEvidence]:
    stmt = select(ProjectEvidence).where(
        ProjectEvidence.sha256_checksum == sha256_checksum,
        ProjectEvidence.id != exclude_evidence_id,
        ProjectEvidence.is_archived.is_(False),
    )
    return list(db.execute(stmt).scalars().all())


def list_project_images_with_hash(
    db: Session,
    *,
    project_id: int,
    exclude_evidence_id: Optional[int] = None,
) -> List[ProjectEvidence]:
    filters = [
        ProjectEvidence.project_id == project_id,
        ProjectEvidence.is_archived.is_(False),
        ProjectEvidence.perceptual_hash.is_not(None),
    ]
    if exclude_evidence_id is not None:
        filters.append(ProjectEvidence.id != exclude_evidence_id)
    stmt = select(ProjectEvidence).where(*filters).order_by(ProjectEvidence.uploaded_at.asc())
    return list(db.execute(stmt).scalars().all())


def update_evidence(db: Session, evidence: ProjectEvidence, **updates: Any) -> ProjectEvidence:
    for key, val in updates.items():
        setattr(evidence, key, val)
    evidence.updated_at = datetime.now(timezone.utc)
    db.add(evidence)
    db.commit()
    db.refresh(evidence)
    return evidence


def archive_evidence(db: Session, evidence: ProjectEvidence) -> ProjectEvidence:
    now = datetime.now(timezone.utc)
    evidence.is_archived = True
    evidence.archived_at = now
    evidence.updated_at = now
    db.add(evidence)
    db.commit()
    db.refresh(evidence)
    return evidence


def create_analysis_with_findings(
    db: Session,
    *,
    analysis_fields: Dict[str, Any],
    findings_payloads: List[Dict[str, Any]],
) -> EvidenceAnalysis:
    analysis = EvidenceAnalysis(**analysis_fields)
    db.add(analysis)
    db.flush()

    for f_data in findings_payloads:
        finding = EvidenceFinding(
            evidence_id=analysis.evidence_id,
            analysis_id=analysis.id,
            **f_data,
        )
        db.add(finding)

    db.commit()
    return get_latest_analysis(db, analysis.evidence_id)  # type: ignore[return-value]


def get_latest_analysis(db: Session, evidence_id: int) -> Optional[EvidenceAnalysis]:
    stmt = (
        select(EvidenceAnalysis)
        .options(selectinload(EvidenceAnalysis.findings))
        .where(EvidenceAnalysis.evidence_id == evidence_id)
        .order_by(EvidenceAnalysis.analyzed_at.desc(), EvidenceAnalysis.id.desc())
        .limit(1)
    )
    return db.execute(stmt).scalar_one_or_none()


def create_review(
    db: Session,
    *,
    evidence: ProjectEvidence,
    reviewer_user_id: int,
    decision: str,
    review_notes: str,
) -> EvidenceReview:
    review = EvidenceReview(
        evidence_id=evidence.id,
        reviewer_user_id=reviewer_user_id,
        decision=decision,
        review_notes=review_notes,
    )
    evidence.verification_status = decision
    evidence.updated_at = datetime.now(timezone.utc)
    db.add(review)
    db.add(evidence)
    db.commit()
    db.refresh(review)
    return review


def list_reviews(db: Session, evidence_id: int) -> List[EvidenceReview]:
    stmt = (
        select(EvidenceReview)
        .where(EvidenceReview.evidence_id == evidence_id)
        .order_by(EvidenceReview.reviewed_at.desc(), EvidenceReview.id.desc())
    )
    return list(db.execute(stmt).scalars().all())
