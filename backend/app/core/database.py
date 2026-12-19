from collections.abc import Generator
from typing import Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 declarative base for all database models."""


def create_db_engine(database_url: Optional[str] = None) -> Optional[Engine]:
    """Create a SQLAlchemy engine for PostgreSQL when DATABASE_URL is configured."""
    url = database_url or settings.DATABASE_URL
    if not url:
        return None
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
    )


engine: Optional[Engine] = create_db_engine()
SessionLocal: Optional[sessionmaker[Session]] = (
    sessionmaker(autocommit=False, autoflush=False, bind=engine)
    if engine is not None
    else None
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a managed SQLAlchemy session."""
    if SessionLocal is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection is not configured.",
        )

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connection() -> Tuple[bool, str]:
    """Execute a real PostgreSQL connectivity check without exposing credentials."""
    if engine is None:
        return False, "Database is not configured."

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True, "PostgreSQL connection healthy."
    except SQLAlchemyError:
        return False, "PostgreSQL connection failed."
