from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_active_user, require_role
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.schemas.auth import (
    CitizenRegisterRequest,
    LoginRequest,
    LogoutResponse,
    OfficialAccountCreateRequest,
    TokenResponse,
    UserResponse,
    UserStatusUpdateRequest,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a Public Citizen account",
)
def register_citizen(
    payload: CitizenRegisterRequest,
    db: Session = Depends(get_db),
) -> UserResponse:
    """Public registration endpoint. Always assigns the Public Citizen role."""
    user = auth_service.register_citizen(db, payload)
    return UserResponse.model_validate(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate user and issue JWT access token",
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Validate credentials and return a bearer JWT access token."""
    return auth_service.authenticate_user(db, payload)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Logout current session",
)
def logout(
    _current_user: User = Depends(require_active_user),
) -> LogoutResponse:
    """Acknowledge logout for stateless JWT sessions.

    The client must discard the bearer token from memory/storage.
    """
    return LogoutResponse(
        message="Logged out successfully. Discard the access token on the client."
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current authenticated user profile",
)
def read_current_user(
    current_user: User = Depends(require_active_user),
) -> UserResponse:
    """Return the authenticated user's profile and server-verified role."""
    return UserResponse.model_validate(current_user)


@router.post(
    "/official-accounts",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Provision a Government Official account (Admin only)",
)
def create_official_account(
    payload: OfficialAccountCreateRequest,
    _admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Allow an authorized Administrator to provision a Government Official account."""
    user = auth_service.provision_official_account(db, payload)
    return UserResponse.model_validate(user)


@router.get(
    "/users",
    response_model=List[UserResponse],
    summary="List user accounts (Admin only)",
)
def list_users(
    skip: int = 0,
    limit: int = 100,
    _admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> List[UserResponse]:
    """Allow an authorized Administrator to view user accounts."""
    users = user_repository.list_users(db, skip=skip, limit=min(limit, 200))
    return [UserResponse.model_validate(user) for user in users]


@router.patch(
    "/users/{user_id}/status",
    response_model=UserResponse,
    summary="Activate or deactivate a user account (Admin only)",
)
def update_user_status(
    user_id: int,
    payload: UserStatusUpdateRequest,
    admin_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Allow an authorized Administrator to activate, deactivate, or verify an account."""
    user = auth_service.update_user_account_status(
        db,
        target_user_id=user_id,
        acting_admin=admin_user,
        payload=payload,
    )
    return UserResponse.model_validate(user)
