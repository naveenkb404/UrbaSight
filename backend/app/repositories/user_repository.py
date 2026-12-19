from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User, UserRole


def normalize_email(email: str) -> str:
    """Normalize email addresses consistently."""
    return email.strip().lower()


def get_by_id(db: Session, user_id: int) -> Optional[User]:
    """Fetch a user by primary key."""
    return db.get(User, user_id)


def get_by_email(db: Session, email: str) -> Optional[User]:
    """Fetch a user by normalized email address."""
    stmt = select(User).where(User.email == normalize_email(email))
    return db.execute(stmt).scalar_one_or_none()


def list_users(db: Session, skip: int = 0, limit: int = 100) -> List[User]:
    """List users ordered by creation time descending."""
    stmt = select(User).order_by(User.id.desc()).offset(skip).limit(limit)
    return list(db.execute(stmt).scalars().all())


def create_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    hashed_password: str,
    role: UserRole,
    is_active: bool = True,
    is_verified: bool = False,
) -> User:
    """Persist a new user record."""
    user = User(
        full_name=full_name.strip(),
        email=normalize_email(email),
        hashed_password=hashed_password,
        role=role.value,
        is_active=is_active,
        is_verified=is_verified,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_last_login(db: Session, user: User) -> User:
    """Record the latest login timestamp."""
    user.last_login = datetime.now(timezone.utc)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_status(
    db: Session,
    user: User,
    *,
    is_active: bool,
    is_verified: Optional[bool] = None,
) -> User:
    """Update user activation and optional verification status."""
    user.is_active = is_active
    if is_verified is not None:
        user.is_verified = is_verified
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_password(
    db: Session,
    user: User,
    *,
    hashed_password: str,
) -> User:
    """Update only the user's password hash and updated_at timestamp."""
    user.hashed_password = hashed_password
    user.updated_at = datetime.now(timezone.utc)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
