"""Add Phase 8 NetworkGuard project entity indexes and TerraVerify data-source registry.

Revision ID: 0006_phase8_indexes_sources
Revises: 0005_evidence_and_vision
Create Date: 2026-12-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006_phase8_indexes_sources"
down_revision: Union[str, Sequence[str], None] = "0005_evidence_and_vision"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_projects_contractor_name", "projects", ["contractor_name"])
    op.create_index("ix_projects_implementing_authority", "projects", ["implementing_authority"])

    op.create_table(
        "terrain_data_sources",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("provider_name", sa.String(length=160), nullable=False),
        sa.Column("dataset_identifier", sa.String(length=160), nullable=False),
        sa.Column("data_category", sa.String(length=48), nullable=False),
        sa.Column("spatial_resolution", sa.String(length=80), nullable=True),
        sa.Column(
            "coordinate_reference_system",
            sa.String(length=64),
            server_default="EPSG:4326",
            nullable=False,
        ),
        sa.Column("coverage_description", sa.String(length=255), nullable=True),
        sa.Column(
            "reliability_level",
            sa.String(length=48),
            server_default="ESTABLISHED_PUBLIC",
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("last_retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "data_category IN ('DEM', 'ADMIN_BOUNDARY', 'GEO_REFERENCE', 'ENVIRONMENTAL')",
            name="ck_terrain_data_sources_category",
        ),
        sa.CheckConstraint(
            "reliability_level IN ('AUTHORITATIVE', 'ESTABLISHED_PUBLIC', 'PRELIMINARY', 'UNAVAILABLE')",
            name="ck_terrain_data_sources_reliability",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dataset_identifier"),
    )
    op.create_index(
        "ix_terrain_data_sources_dataset_identifier",
        "terrain_data_sources",
        ["dataset_identifier"],
        unique=True,
    )
    op.create_index(
        "ix_terrain_data_sources_data_category",
        "terrain_data_sources",
        ["data_category"],
    )
    op.create_index(
        "ix_terrain_data_sources_is_active",
        "terrain_data_sources",
        ["is_active"],
    )


def downgrade() -> None:
    op.drop_index("ix_terrain_data_sources_is_active", table_name="terrain_data_sources")
    op.drop_index("ix_terrain_data_sources_data_category", table_name="terrain_data_sources")
    op.drop_index("ix_terrain_data_sources_dataset_identifier", table_name="terrain_data_sources")
    op.drop_table("terrain_data_sources")

    op.drop_index("ix_projects_implementing_authority", table_name="projects")
    op.drop_index("ix_projects_contractor_name", table_name="projects")
