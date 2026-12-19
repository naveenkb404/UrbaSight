"""Create Stage B citizen preferences and saved projects tables.

Revision ID: 0008_citizen_workspace
Revises: 0007_risk_fusion_explain_audit
Create Date: 2026-12-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_citizen_workspace"
down_revision: Union[str, Sequence[str], None] = "0007_risk_fusion_explain_audit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "citizen_preferences",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(length=100), nullable=True),
        sa.Column("district", sa.String(length=100), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("ward", sa.String(length=120), nullable=True),
        sa.Column("pincode", sa.String(length=16), nullable=True),
        sa.Column(
            "preferred_categories",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("last_alerts_read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_citizen_preferences_user_id", "citizen_preferences", ["user_id"], unique=True)

    op.create_table(
        "citizen_saved_projects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "project_id", name="uq_citizen_saved_user_project"),
    )
    op.create_index("ix_citizen_saved_projects_user_id", "citizen_saved_projects", ["user_id"])
    op.create_index("ix_citizen_saved_projects_project_id", "citizen_saved_projects", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_citizen_saved_projects_project_id", table_name="citizen_saved_projects")
    op.drop_index("ix_citizen_saved_projects_user_id", table_name="citizen_saved_projects")
    op.drop_table("citizen_saved_projects")

    op.drop_index("ix_citizen_preferences_user_id", table_name="citizen_preferences")
    op.drop_table("citizen_preferences")
