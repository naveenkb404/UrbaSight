"""PostgreSQL persistence for versioned Risk Fusion assessments and Audit Reviews."""

from typing import Dict, List, Optional

from sqlalchemy import desc, func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.models.project import Project
from app.models.risk_fusion import (
    AuditReview,
    RiskAssessment,
    RiskAssessmentSignal,
    RiskSignalCorrelation,
)
from app.models.user import User, UserRole


def fetch_authorized_active_projects(
    db: Session,
    *,
    current_user: User,
    limit: int = 200,
) -> List[Project]:
    stmt = select(Project).where(Project.is_archived.is_(False))
    if current_user.role == UserRole.OFFICIAL.value:
        stmt = stmt.where(
            or_(
                Project.created_by_user_id.is_(None),
                Project.created_by_user_id == current_user.id,
            )
        )
    stmt = stmt.order_by(Project.created_at.desc(), Project.id.desc()).limit(limit)
    return list(db.execute(stmt).scalars().all())


def get_latest_assessment(db: Session, project_id: int) -> Optional[RiskAssessment]:
    stmt = (
        select(RiskAssessment)
        .options(
            selectinload(RiskAssessment.signals),
            selectinload(RiskAssessment.correlations),
        )
        .where(
            RiskAssessment.project_id == project_id,
            RiskAssessment.is_latest.is_(True),
        )
        .order_by(desc(RiskAssessment.version_number), desc(RiskAssessment.id))
        .limit(1)
    )
    return db.execute(stmt).scalars().first()


def get_next_version_number(db: Session, project_id: int) -> int:
    max_v = db.execute(
        select(func.max(RiskAssessment.version_number)).where(
            RiskAssessment.project_id == project_id
        )
    ).scalar()
    return int(max_v or 0) + 1


def persist_new_assessment_snapshot(
    db: Session,
    *,
    assessment_fields: Dict,
    signals_payloads: List[Dict],
    correlations_payloads: List[Dict],
) -> RiskAssessment:
    """Preserve all prior versions by marking them non-latest, then insert a new version."""
    project_id = assessment_fields["project_id"]
    db.execute(
        update(RiskAssessment)
        .where(
            RiskAssessment.project_id == project_id,
            RiskAssessment.is_latest.is_(True),
        )
        .values(is_latest=False)
    )

    assessment = RiskAssessment(**assessment_fields)
    db.add(assessment)
    db.flush()

    for sp in signals_payloads:
        db.add(RiskAssessmentSignal(assessment_id=assessment.id, **sp))

    for cp in correlations_payloads:
        db.add(RiskSignalCorrelation(assessment_id=assessment.id, **cp))

    db.commit()
    return get_latest_assessment(db, project_id)  # type: ignore[return-value]


def list_assessment_history(db: Session, project_id: int, limit: int = 50) -> List[RiskAssessment]:
    stmt = (
        select(RiskAssessment)
        .options(
            selectinload(RiskAssessment.signals),
            selectinload(RiskAssessment.correlations),
        )
        .where(RiskAssessment.project_id == project_id)
        .order_by(desc(RiskAssessment.version_number), desc(RiskAssessment.id))
        .limit(limit)
    )
    return list(db.execute(stmt).scalars().all())


def get_latest_review_status_map(db: Session, project_ids: List[int]) -> Dict[int, str]:
    if not project_ids:
        return {}
    stmt = (
        select(AuditReview)
        .where(AuditReview.project_id.in_(project_ids))
        .order_by(desc(AuditReview.created_at), desc(AuditReview.id))
    )
    result: Dict[int, str] = {}
    for rev in db.execute(stmt).scalars().all():
        if rev.project_id not in result:
            result[rev.project_id] = rev.review_status
    return result
