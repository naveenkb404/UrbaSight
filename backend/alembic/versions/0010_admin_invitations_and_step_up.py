"""Create Stage D admin_invitations table, step_up_verified_at, and enforce admin MFA flag.

Revision ID: 0010_admin_invitations_step_up
Revises: 0009_officer_verification_auth
Create Date: 2026-12-19
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0010_admin_invitations_step_up"
down_revision: Union[str, None] = "0009_officer_verification_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "user_sessions",
        sa.Column("step_up_verified_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "admin_invitations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("recipient_email", sa.String(length=255), nullable=False),
        sa.Column("recipient_full_name", sa.String(length=150), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "intended_role",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'admin'"),
        ),
        sa.Column("issuing_admin_id", sa.Integer(), nullable=True),
        sa.Column("accepted_by_user_id", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=24),
            nullable=False,
            server_default=sa.text("'PENDING'"),
        ),
        sa.Column(
            "delivery_status",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'PENDING'"),
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.CheckConstraint("intended_role IN ('admin')", name="ck_admin_invitations_valid_role"),
        sa.CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'REVOKED', 'EXPIRED')",
            name="ck_admin_invitations_valid_status",
        ),
        sa.ForeignKeyConstraint(["issuing_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["accepted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_admin_invitations_recipient_email", "admin_invitations", ["recipient_email"])
    op.create_index("ix_admin_invitations_token_hash", "admin_invitations", ["token_hash"], unique=True)
    op.create_index("ix_admin_invitations_issuing_admin_id", "admin_invitations", ["issuing_admin_id"])
    op.create_index("ix_admin_invitations_status", "admin_invitations", ["status"])
    op.create_index("ix_admin_invitations_expires_at", "admin_invitations", ["expires_at"])
    op.create_index(
        "ix_admin_invitations_email_status", "admin_invitations", ["recipient_email", "status"]
    )

    # Enforce mandatory MFA on existing administrator accounts (preserves permanent admin ID & credentials)
    op.execute(sa.text("UPDATE users SET mfa_required = true WHERE role = 'admin'"))


def downgrade() -> None:
    op.drop_table("admin_invitations")
    op.drop_column("user_sessions", "step_up_verified_at")
