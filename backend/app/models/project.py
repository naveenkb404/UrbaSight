from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Project(Base):
    """Public infrastructure project record persisted in PostgreSQL.

    Stores WGS84 latitude/longitude coordinates validated for PostGIS
    spatial compatibility (SRID 4326) and supports safe archival.
    """

    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("sanctioned_amount >= 0", name="ck_projects_sanctioned_amount_non_negative"),
        CheckConstraint("expenditure_amount >= 0", name="ck_projects_expenditure_amount_non_negative"),
        CheckConstraint(
            "reported_progress >= 0 AND reported_progress <= 100",
            name="ck_projects_reported_progress_range",
        ),
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90 AND latitude <= 90)",
            name="ck_projects_latitude_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)",
            name="ck_projects_longitude_range",
        ),
        Index("ix_projects_state_district", "state", "district"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    project_name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    project_category: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    contractor_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    implementing_authority: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    project_location: Mapped[str] = mapped_column(String(255), nullable=False)
    latitude: Mapped[Optional[Decimal]] = mapped_column(Numeric(9, 6), nullable=True)
    longitude: Mapped[Optional[Decimal]] = mapped_column(Numeric(9, 6), nullable=True)
    district: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    state: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    local_area: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    pincode: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)

    sanctioned_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    expenditure_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), nullable=False, server_default="0.00"
    )

    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expected_completion_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    reported_progress: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, server_default="0.00"
    )
    project_status: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False, server_default="Sanctioned"
    )

    is_archived: Mapped[bool] = mapped_column(
        Boolean, index=True, nullable=False, server_default=text("false")
    )
    archived_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
