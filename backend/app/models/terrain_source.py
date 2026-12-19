from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class TerrainDataSource(Base):
    """Registry of external geographical/terrain/boundary data sources & provenance.

    Stores dataset provenance only; never fabricates elevation or boundary data
    when no authoritative external dataset is configured.
    """

    __tablename__ = "terrain_data_sources"
    __table_args__ = (
        CheckConstraint(
            "data_category IN ('DEM', 'ADMIN_BOUNDARY', 'GEO_REFERENCE', 'ENVIRONMENTAL')",
            name="ck_terrain_data_sources_category",
        ),
        CheckConstraint(
            "reliability_level IN ('AUTHORITATIVE', 'ESTABLISHED_PUBLIC', 'PRELIMINARY', 'UNAVAILABLE')",
            name="ck_terrain_data_sources_reliability",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    provider_name: Mapped[str] = mapped_column(String(160), nullable=False)
    dataset_identifier: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)
    data_category: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    spatial_resolution: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    coordinate_reference_system: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default="EPSG:4326"
    )
    coverage_description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reliability_level: Mapped[str] = mapped_column(
        String(48), nullable=False, server_default="ESTABLISHED_PUBLIC"
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, index=True, nullable=False, server_default=text("true")
    )
    last_retrieved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
