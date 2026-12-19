"""Initial foundational projects table

Revision ID: 0001_initial_projects
Revises:
Create Date: 2026-12-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0001_initial_projects"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create foundational projects table."""
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_code", sa.String(length=32), nullable=False),
        sa.Column("project_name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("project_category", sa.String(length=120), nullable=False),
        sa.Column("project_location", sa.String(length=255), nullable=False),
        sa.Column("latitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("longitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("district", sa.String(length=100), nullable=False),
        sa.Column("state", sa.String(length=100), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("local_area", sa.String(length=120), nullable=True),
        sa.Column("pincode", sa.String(length=16), nullable=True),
        sa.Column("sanctioned_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column(
            "expenditure_amount",
            sa.Numeric(precision=14, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("expected_completion_date", sa.Date(), nullable=True),
        sa.Column(
            "reported_progress",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("0.00"),
            nullable=False,
        ),
        sa.Column(
            "project_status",
            sa.String(length=64),
            server_default=sa.text("'Sanctioned'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "sanctioned_amount >= 0",
            name="ck_projects_sanctioned_amount_non_negative",
        ),
        sa.CheckConstraint(
            "expenditure_amount >= 0",
            name="ck_projects_expenditure_amount_non_negative",
        ),
        sa.CheckConstraint(
            "reported_progress >= 0 AND reported_progress <= 100",
            name="ck_projects_reported_progress_range",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_projects_project_code", "projects", ["project_code"], unique=True)
    op.create_index("ix_projects_project_category", "projects", ["project_category"], unique=False)
    op.create_index("ix_projects_district", "projects", ["district"], unique=False)
    op.create_index("ix_projects_state", "projects", ["state"], unique=False)
    op.create_index("ix_projects_project_status", "projects", ["project_status"], unique=False)
    op.create_index("ix_projects_state_district", "projects", ["state", "district"], unique=False)


def downgrade() -> None:
    """Drop foundational projects table."""
    op.drop_index("ix_projects_state_district", table_name="projects")
    op.drop_index("ix_projects_project_status", table_name="projects")
    op.drop_index("ix_projects_state", table_name="projects")
    op.drop_index("ix_projects_district", table_name="projects")
    op.drop_index("ix_projects_project_category", table_name="projects")
    op.drop_index("ix_projects_project_code", table_name="projects")
    op.drop_table("projects")
