"""PostgreSQL repository for ExplainAudit human reviews and timeline evidence records."""

from typing import List, Optional, Tuple

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.evidence import EvidenceReview, ProjectEvidence
from app.models.risk_fusion import AuditReview


def create_audit_review(db: Session, **fields) -> AuditReview:
    review = AuditReview(**fields)
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


def get_audit_review_by_id(db: Session, review_id: int) -> Optional[AuditReview]:
    return db.execute(select(AuditReview).where(AuditReview.id == review_id)).scalars().first()


def list_audit_reviews_for_project(
    db: Session, project_id: int, limit: int = 100
) -> List[AuditReview]:
    stmt = (
        select(AuditReview)
        .where(AuditReview.project_id == project_id)
        .order_by(desc(AuditReview.created_at), desc(AuditReview.id))
        .limit(limit)
    )
    return list(db.execute(stmt).scalars().all())


def update_audit_review(db: Session, review: AuditReview, **updates) -> AuditReview:
    for key, value in updates.items():
        setattr(review, key, value)
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


def list_evidence_timeline_records(
    db: Session, project_id: int
) -> Tuple[List[ProjectEvidence], List[EvidenceReview]]:
    ev_rows = list(
        db.execute(
            select(ProjectEvidence)
            .where(ProjectEvidence.project_id == project_id)
            .order_by(ProjectEvidence.uploaded_at.asc())
        )
        .scalars()
        .all()
    )
    ev_ids = [e.id for e in ev_rows]
    if not ev_ids:
        return ev_rows, []
    rev_rows = list(
        db.execute(
            select(EvidenceReview)
            .where(EvidenceReview.evidence_id.in_(ev_ids))
            .order_by(EvidenceReview.reviewed_at.asc())
        )
        .scalars()
        .all()
    )
    return ev_rows, rev_rows
