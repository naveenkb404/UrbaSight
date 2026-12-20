from datetime import datetime
from typing import List, Optional, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.citizen import CitizenPreference, CitizenSavedProject
from app.models.project import Project


def get_preference_by_user_id(db: Session, user_id: int) -> Optional[CitizenPreference]:
    return db.scalar(select(CitizenPreference).where(CitizenPreference.user_id == user_id))


def upsert_preferences(
    db: Session,
    *,
    user_id: int,
    state: Optional[str],
    district: Optional[str],
    city: Optional[str],
    ward: Optional[str],
    pincode: Optional[str],
    preferred_categories: List[str],
) -> CitizenPreference:
    pref = get_preference_by_user_id(db, user_id)
    if pref is None:
        pref = CitizenPreference(
            user_id=user_id,
            state=state,
            district=district,
            city=city,
            ward=ward,
            pincode=pincode,
            preferred_categories=list(preferred_categories),
        )
        db.add(pref)
    else:
        pref.state = state
        pref.district = district
        pref.city = city
        pref.ward = ward
        pref.pincode = pincode
        pref.preferred_categories = list(preferred_categories)
    db.commit()
    db.refresh(pref)
    return pref


def mark_alerts_read(db: Session, *, user_id: int, read_at: datetime) -> CitizenPreference:
    pref = get_preference_by_user_id(db, user_id)
    if pref is None:
        pref = CitizenPreference(
            user_id=user_id,
            preferred_categories=[],
            last_alerts_read_at=read_at,
        )
        db.add(pref)
    else:
        pref.last_alerts_read_at = read_at
    db.commit()
    db.refresh(pref)
    return pref


def get_active_public_project(db: Session, project_id: int) -> Optional[Project]:
    return db.scalar(
        select(Project).where(
            Project.id == project_id,
            Project.is_archived.is_(False),
        )
    )


def list_saved_projects(
    db: Session,
    user_id: int,
) -> List[Tuple[CitizenSavedProject, Project]]:
    stmt = (
        select(CitizenSavedProject, Project)
        .join(Project, Project.id == CitizenSavedProject.project_id)
        .where(
            CitizenSavedProject.user_id == user_id,
            Project.is_archived.is_(False),
        )
        .order_by(CitizenSavedProject.created_at.desc())
    )
    return list(db.execute(stmt).all())


def save_project(db: Session, *, user_id: int, project_id: int) -> Tuple[CitizenSavedProject, bool]:
    existing = db.scalar(
        select(CitizenSavedProject).where(
            CitizenSavedProject.user_id == user_id,
            CitizenSavedProject.project_id == project_id,
        )
    )
    if existing is not None:
        return existing, False

    record = CitizenSavedProject(user_id=user_id, project_id=project_id)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record, True


def remove_saved_project(db: Session, *, user_id: int, project_id: int) -> bool:
    existing = db.scalar(
        select(CitizenSavedProject).where(
            CitizenSavedProject.user_id == user_id,
            CitizenSavedProject.project_id == project_id,
        )
    )
    if existing is None:
        return False

    db.delete(existing)
    db.commit()
    return True


def fetch_locality_matching_projects(
    db: Session,
    pref: Optional[CitizenPreference],
    *,
    limit: int = 20,
) -> Tuple[List[Project], int]:
    if pref is None:
        return [], 0

    has_any_filter = any(
        [
            pref.state,
            pref.district,
            pref.city,
            pref.ward,
            pref.pincode,
            bool(pref.preferred_categories),
        ]
    )
    if not has_any_filter:
        return [], 0

    conditions = [Project.is_archived.is_(False)]
    if pref.state:
        conditions.append(func.lower(Project.state) == pref.state.lower())
    if pref.district:
        conditions.append(func.lower(Project.district) == pref.district.lower())
    if pref.city:
        conditions.append(func.lower(Project.city) == pref.city.lower())
    if pref.pincode:
        conditions.append(Project.pincode == pref.pincode)
    if pref.ward:
        ward_pattern = f"%{pref.ward}%"
        conditions.append(
            or_(
                Project.local_area.ilike(ward_pattern),
                Project.project_location.ilike(ward_pattern),
            )
        )
    if pref.preferred_categories:
        lowered = [c.lower() for c in pref.preferred_categories]
        conditions.append(func.lower(Project.project_category).in_(lowered))

    total = db.scalar(select(func.count()).select_from(Project).where(*conditions)) or 0
    items = list(
        db.scalars(
            select(Project)
            .where(*conditions)
            .order_by(Project.updated_at.desc())
            .limit(limit)
        ).all()
    )
    return items, int(total)
