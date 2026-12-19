"""Extend projects table for Phase 4 management, archival, and provenance

Revision ID: 0003_extend_projects_phase4
Revises: 0002_create_users_table
Create Date: 2026-12-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0003_extend_projects_phase4"
down_revision: Union[str, Sequence[str], None] = "0002_create_users_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add contractor/authority, soft-archive, provenance, and coordinate checks to projects."""
    op.add_column("projects", sa.Column("contractor_name", sa.String(length=255), nullable=True))
    op.add_column(
        "projects", sa.Column("implementing_authority", sa.String(length=255), nullable=True)
    )
    op.add_column(
        "projects",
        sa.Column(
            "is_archived",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "projects",
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "projects",
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
    )

    op.create_foreign_key(
        "fk_projects_created_by_user_id",
        "projects",
        "users",
        ["created_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_projects_is_archived", "projects", ["is_archived"], unique=False)
    op.create_index(
        "ix_projects_created_by_user_id", "projects", ["created_by_user_id"], unique=False
    )
    op.create_check_constraint(
        "ck_projects_latitude_range",
        "projects",
        "latitude IS NULL OR (latitude >= -90 AND latitude <= 90)",
    )
    op.create_check_constraint(
        "ck_projects_longitude_range",
        "projects",
        "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)",
    )


def downgrade() -> None:
    """Remove Phase 4 columns and constraints from projects without dropping existing records."""
    op.drop_constraint("ck_projects_longitude_range", "projects", type_="check")
    op.drop_constraint("ck_projects_latitude_range", "projects", type_="check")
    op.drop_index("ix_projects_created_by_user_id", table_name="projects")
    op.drop_index("ix_projects_is_archived", table_name="projects")
    op.drop_constraint("fk_projects_created_by_user_id", "projects", type_="foreignkey")
    op.drop_column("projects", "created_by_user_id")
    op.drop_column("projects", "archived_at")
    op.drop_column("projects", "is_archived")
    op.drop_column("projects", "implementing_authority")
    op.drop_column("projects", "contractor_name")
