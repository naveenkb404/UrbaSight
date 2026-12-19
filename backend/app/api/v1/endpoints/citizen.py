from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_active_user
from app.models.user import User
from app.schemas.citizen import (
    CitizenAlertsResponse,
    CitizenDashboardResponse,
    CitizenPreferenceResponse,
    CitizenPreferenceUpdateRequest,
    SavedProjectActionResponse,
    SavedProjectListResponse,
)
from app.services import citizen_service

router = APIRouter(prefix="/citizen", tags=["citizen-workspace"])


@router.get(
    "/dashboard",
    response_model=CitizenDashboardResponse,
    summary="Retrieve authenticated citizen workspace summary",
)
def get_citizen_dashboard(
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> CitizenDashboardResponse:
    return citizen_service.get_dashboard(db, current_user.id)


@router.get(
    "/preferences",
    response_model=CitizenPreferenceResponse,
    summary="Get citizen locality and category preferences",
)
def get_citizen_preferences(
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> CitizenPreferenceResponse:
    return citizen_service.get_preferences(db, current_user.id)


@router.put(
    "/preferences",
    response_model=CitizenPreferenceResponse,
    summary="Update citizen locality and category preferences",
)
def update_citizen_preferences(
    payload: CitizenPreferenceUpdateRequest,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> CitizenPreferenceResponse:
    return citizen_service.update_preferences(db, current_user.id, payload)


@router.get(
    "/saved-projects",
    response_model=SavedProjectListResponse,
    summary="List citizen saved public projects",
)
def list_citizen_saved_projects(
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> SavedProjectListResponse:
    return citizen_service.list_saved_projects(db, current_user.id)


@router.post(
    "/saved-projects/{project_id}",
    response_model=SavedProjectActionResponse,
    status_code=status.HTTP_200_OK,
    summary="Bookmark a public project to the citizen watchlist",
)
def save_citizen_project(
    project_id: int,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> SavedProjectActionResponse:
    return citizen_service.save_project(db, current_user.id, project_id)


@router.delete(
    "/saved-projects/{project_id}",
    response_model=SavedProjectActionResponse,
    summary="Remove a bookmarked project from the citizen watchlist",
)
def delete_citizen_saved_project(
    project_id: int,
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> SavedProjectActionResponse:
    return citizen_service.remove_saved_project(db, current_user.id, project_id)


@router.get(
    "/alerts",
    response_model=CitizenAlertsResponse,
    summary="List real public project update alerts for saved and locality projects",
)
def get_citizen_alerts(
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> CitizenAlertsResponse:
    return citizen_service.get_alerts(db, current_user.id)


@router.post(
    "/alerts/mark-read",
    response_model=CitizenAlertsResponse,
    summary="Mark all current citizen alerts as read",
)
def mark_citizen_alerts_read(
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
) -> CitizenAlertsResponse:
    return citizen_service.mark_alerts_read(db, current_user.id)
