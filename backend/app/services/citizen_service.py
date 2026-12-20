from datetime import datetime, timezone
from typing import Dict, List

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.citizen import CitizenPreference
from app.models.project import Project
from app.repositories import citizen_repository
from app.schemas.citizen import (
    CitizenAlertItemResponse,
    CitizenAlertsResponse,
    CitizenDashboardResponse,
    CitizenPreferenceResponse,
    CitizenPreferenceUpdateRequest,
    SavedProjectActionResponse,
    SavedProjectItemResponse,
    SavedProjectListResponse,
)
from app.schemas.project import PublicProjectResponse


def _to_preference_response(user_id: int, pref: CitizenPreference | None) -> CitizenPreferenceResponse:
    if pref is None:
        return CitizenPreferenceResponse(
            user_id=user_id,
            state=None,
            district=None,
            city=None,
            ward=None,
            pincode=None,
            preferred_categories=[],
            last_alerts_read_at=None,
            updated_at=None,
        )
    return CitizenPreferenceResponse(
        user_id=pref.user_id,
        state=pref.state,
        district=pref.district,
        city=pref.city,
        ward=pref.ward,
        pincode=pref.pincode,
        preferred_categories=list(pref.preferred_categories or []),
        last_alerts_read_at=pref.last_alerts_read_at,
        updated_at=pref.updated_at,
    )


def _build_alerts(
    saved_projects: List[Project],
    locality_projects: List[Project],
    last_read_at: datetime | None,
) -> List[CitizenAlertItemResponse]:
    """Derive factual update alerts strictly from actual saved & locality project records."""
    by_project_id: Dict[int, CitizenAlertItemResponse] = {}

    def _make_item(project: Project, source: str) -> CitizenAlertItemResponse:
        progress_val = float(project.reported_progress)
        is_read = bool(last_read_at is not None and project.updated_at <= last_read_at)
        return CitizenAlertItemResponse(
            alert_id=f"proj-{project.id}-{int(project.updated_at.timestamp())}",
            source=source,  # type: ignore[arg-type]
            project_id=project.id,
            project_code=project.project_code,
            project_name=project.project_name,
            project_status=project.project_status,
            reported_progress=progress_val,
            district=project.district,
            state=project.state,
            summary=(
                f"Recorded status: {project.project_status} "
                f"({progress_val:.0f}% reported progress) in {project.district}, {project.state}."
            ),
            updated_at=project.updated_at,
            is_read=is_read,
        )

    for project in saved_projects:
        by_project_id[project.id] = _make_item(project, "SAVED_PROJECT")

    for project in locality_projects:
        if project.id not in by_project_id:
            by_project_id[project.id] = _make_item(project, "LOCALITY_MATCH")

    alerts = sorted(by_project_id.values(), key=lambda item: item.updated_at, reverse=True)
    return alerts[:50]


def get_preferences(db: Session, user_id: int) -> CitizenPreferenceResponse:
    pref = citizen_repository.get_preference_by_user_id(db, user_id)
    return _to_preference_response(user_id, pref)


def update_preferences(
    db: Session,
    user_id: int,
    payload: CitizenPreferenceUpdateRequest,
) -> CitizenPreferenceResponse:
    pref = citizen_repository.upsert_preferences(
        db,
        user_id=user_id,
        state=payload.state,
        district=payload.district,
        city=payload.city,
        ward=payload.ward,
        pincode=payload.pincode,
        preferred_categories=payload.preferred_categories,
    )
    return _to_preference_response(user_id, pref)


def list_saved_projects(db: Session, user_id: int) -> SavedProjectListResponse:
    rows = citizen_repository.list_saved_projects(db, user_id)
    items = [
        SavedProjectItemResponse(
            saved_id=saved.id,
            project_id=project.id,
            saved_at=saved.created_at,
            project=PublicProjectResponse.model_validate(project),
        )
        for saved, project in rows
    ]
    return SavedProjectListResponse(items=items, total=len(items))


def save_project(db: Session, user_id: int, project_id: int) -> SavedProjectActionResponse:
    project = citizen_repository.get_active_public_project(db, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active public project not found.",
        )
    _, created = citizen_repository.save_project(db, user_id=user_id, project_id=project_id)
    return SavedProjectActionResponse(
        project_id=project_id,
        saved=True,
        message="Project saved to your watchlist." if created else "Project is already in your watchlist.",
    )


def remove_saved_project(db: Session, user_id: int, project_id: int) -> SavedProjectActionResponse:
    removed = citizen_repository.remove_saved_project(db, user_id=user_id, project_id=project_id)
    if not removed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved project entry not found for your account.",
        )
    return SavedProjectActionResponse(
        project_id=project_id,
        saved=False,
        message="Project removed from your watchlist.",
    )


def get_alerts(db: Session, user_id: int) -> CitizenAlertsResponse:
    pref = citizen_repository.get_preference_by_user_id(db, user_id)
    saved_rows = citizen_repository.list_saved_projects(db, user_id)
    saved_projects = [project for _, project in saved_rows]
    locality_projects, _ = citizen_repository.fetch_locality_matching_projects(db, pref, limit=30)

    last_read_at = pref.last_alerts_read_at if pref is not None else None
    alerts = _build_alerts(saved_projects, locality_projects, last_read_at)
    unread_count = sum(1 for item in alerts if not item.is_read)

    return CitizenAlertsResponse(
        items=alerts,
        total=len(alerts),
        unread_count=unread_count,
        last_alerts_read_at=last_read_at,
    )


def mark_alerts_read(db: Session, user_id: int) -> CitizenAlertsResponse:
    now = datetime.now(timezone.utc)
    citizen_repository.mark_alerts_read(db, user_id=user_id, read_at=now)
    return get_alerts(db, user_id)


def get_dashboard(db: Session, user_id: int) -> CitizenDashboardResponse:
    pref = citizen_repository.get_preference_by_user_id(db, user_id)
    saved_rows = citizen_repository.list_saved_projects(db, user_id)
    saved_items = [
        SavedProjectItemResponse(
            saved_id=saved.id,
            project_id=project.id,
            saved_at=saved.created_at,
            project=PublicProjectResponse.model_validate(project),
        )
        for saved, project in saved_rows
    ]
    saved_projects = [project for _, project in saved_rows]
    locality_projects, locality_total = citizen_repository.fetch_locality_matching_projects(
        db, pref, limit=12
    )
    last_read_at = pref.last_alerts_read_at if pref is not None else None
    alerts = _build_alerts(saved_projects, locality_projects, last_read_at)
    unread_count = sum(1 for item in alerts if not item.is_read)

    return CitizenDashboardResponse(
        preferences=_to_preference_response(user_id, pref),
        saved_projects=saved_items,
        saved_count=len(saved_items),
        locality_projects=[PublicProjectResponse.model_validate(p) for p in locality_projects],
        locality_projects_total=locality_total,
        recent_alerts=alerts[:10],
        unread_alerts_count=unread_count,
    )
