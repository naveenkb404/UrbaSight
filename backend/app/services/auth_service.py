from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User, UserRole
from app.repositories import user_repository
from app.schemas.auth import (
    CitizenRegisterRequest,
    LoginRequest,
    OfficialAccountCreateRequest,
    TokenResponse,
    UserResponse,
    UserStatusUpdateRequest,
)


def register_citizen(db: Session, payload: CitizenRegisterRequest) -> User:
    """Register a new Public Citizen account. Role is enforced server-side."""
    existing = user_repository.get_by_email(db, payload.email)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    hashed = hash_password(payload.password)
    return user_repository.create_user(
        db,
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hashed,
        role=UserRole.CITIZEN,
        is_active=True,
        is_verified=False,
    )


def authenticate_user(db: Session, payload: LoginRequest) -> TokenResponse:
    """Authenticate user credentials and issue a signed JWT access token."""
    user = user_repository.get_by_email(db, payload.email)
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated.",
        )

    user = user_repository.update_last_login(db, user)
    try:
        token = create_access_token(subject=user.id, role=user.role)
    except RuntimeError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service is not configured.",
        )

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


def provision_official_account(
    db: Session,
    payload: OfficialAccountCreateRequest,
) -> User:
    """Create a Government Official account (Administrator-only)."""
    existing = user_repository.get_by_email(db, payload.email)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    hashed = hash_password(payload.password)
    return user_repository.create_user(
        db,
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hashed,
        role=UserRole.OFFICIAL,
        is_active=payload.is_active,
        is_verified=payload.is_verified,
    )


def update_user_account_status(
    db: Session,
    *,
    target_user_id: int,
    acting_admin: User,
    payload: UserStatusUpdateRequest,
) -> User:
    """Activate, deactivate, or verify a user account (Administrator-only)."""
    target_user = user_repository.get_by_id(db, target_user_id)
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User account not found.",
        )

    if target_user.id == acting_admin.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own active account.",
        )

    return user_repository.update_status(
        db,
        target_user,
        is_active=payload.is_active,
        is_verified=payload.is_verified,
    )
