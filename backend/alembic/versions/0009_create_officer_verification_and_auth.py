"""Create Stage C officer verification, TOTP MFA, session, and security audit tables.

Revision ID: 0009_officer_verification_auth
Revises: 0008_citizen_workspace
Create Date: 2026-12-19
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0009_officer_verification_auth"
down_revision: Union[str, None] = "0008_citizen_workspace"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Additive security columns on users (preserves all existing records)
    op.add_column("users", sa.Column("officer_status", sa.String(length=40), nullable=True))
    op.add_column(
        "users",
        sa.Column("mfa_required", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column("users", sa.Column("jurisdiction_state", sa.String(length=100), nullable=True))
    op.add_column("users", sa.Column("jurisdiction_district", sa.String(length=100), nullable=True))
    op.add_column(
        "users",
        sa.Column("sessions_invalidated_before", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_users_officer_status", "users", ["officer_status"], unique=False)

    # 2. Officer applications
    op.create_table(
        "officer_applications",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("application_reference", sa.String(length=40), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("official_email", sa.String(length=255), nullable=False),
        sa.Column("contact_number", sa.String(length=32), nullable=False),
        sa.Column("designation", sa.String(length=150), nullable=False),
        sa.Column("department", sa.String(length=180), nullable=False),
        sa.Column("office_location", sa.String(length=255), nullable=False),
        sa.Column("state", sa.String(length=100), nullable=False),
        sa.Column("district", sa.String(length=100), nullable=False),
        sa.Column("jurisdiction_area", sa.String(length=180), nullable=False),
        sa.Column("employee_id", sa.String(length=80), nullable=True),
        sa.Column(
            "status",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'PENDING_APPROVAL'"),
        ),
        sa.Column("applicant_notes", sa.Text(), nullable=True),
        sa.Column("public_status_message", sa.Text(), nullable=True),
        sa.Column("additional_info_request", sa.Text(), nullable=True),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by_admin_id", sa.Integer(), nullable=True),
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
            "status IN ('PENDING_APPROVAL', 'UNDER_REVIEW', 'ADDITIONAL_INFORMATION_REQUIRED', "
            "'APPROVED', 'REJECTED', 'SUSPENDED')",
            name="ck_officer_applications_valid_status",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("application_reference"),
    )
    op.create_index(
        "ix_officer_applications_application_reference",
        "officer_applications",
        ["application_reference"],
        unique=True,
    )
    op.create_index("ix_officer_applications_user_id", "officer_applications", ["user_id"])
    op.create_index(
        "ix_officer_applications_official_email", "officer_applications", ["official_email"]
    )
    op.create_index("ix_officer_applications_status", "officer_applications", ["status"])
    op.create_index(
        "ix_officer_applications_status_submitted",
        "officer_applications",
        ["status", "submitted_at"],
    )

    # 3. Private verification documents
    op.create_table(
        "officer_verification_documents",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Integer(), nullable=True),
        sa.Column("document_type", sa.String(length=64), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=128), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["application_id"], ["officer_applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stored_filename"),
    )
    op.create_index(
        "ix_officer_verification_documents_application_id",
        "officer_verification_documents",
        ["application_id"],
    )

    # 4. Immutable review history
    op.create_table(
        "officer_application_reviews",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("previous_status", sa.String(length=40), nullable=False),
        sa.Column("new_status", sa.String(length=40), nullable=False),
        sa.Column("acting_admin_id", sa.Integer(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("applicant_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["application_id"], ["officer_applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["acting_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_officer_application_reviews_application_id",
        "officer_application_reviews",
        ["application_id"],
    )
    op.create_index(
        "ix_officer_application_reviews_acting_admin_id",
        "officer_application_reviews",
        ["acting_admin_id"],
    )

    # 5. Server-managed user sessions
    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("mfa_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "last_activity_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.String(length=120), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("jti"),
    )
    op.create_index("ix_user_sessions_jti", "user_sessions", ["jti"], unique=True)
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    op.create_index("ix_user_sessions_expires_at", "user_sessions", ["expires_at"])
    op.create_index("ix_user_sessions_user_active", "user_sessions", ["user_id", "revoked_at"])

    # 6. User MFA (encrypted TOTP)
    op.create_table(
        "user_mfa",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("encrypted_secret", sa.Text(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("enrolled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_totp_step", sa.BigInteger(), nullable=True),
        sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_user_mfa_user_id", "user_mfa", ["user_id"], unique=True)

    # 7. MFA single-use hashed recovery codes
    op.create_table(
        "mfa_recovery_codes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("code_hash", sa.String(length=255), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mfa_recovery_codes_user_id", "mfa_recovery_codes", ["user_id"])

    # 8. Append-only security audit logs
    op.create_table(
        "security_audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("target_user_id", sa.Integer(), nullable=True),
        sa.Column("target_application_id", sa.Integer(), nullable=True),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "outcome IN ('SUCCESS', 'FAILURE', 'DENIED')",
            name="ck_security_audit_logs_outcome",
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_security_audit_logs_event_type", "security_audit_logs", ["event_type"])
    op.create_index(
        "ix_security_audit_logs_actor_user_id", "security_audit_logs", ["actor_user_id"]
    )
    op.create_index(
        "ix_security_audit_logs_target_user_id", "security_audit_logs", ["target_user_id"]
    )
    op.create_index(
        "ix_security_audit_logs_target_application_id",
        "security_audit_logs",
        ["target_application_id"],
    )
    op.create_index("ix_security_audit_logs_outcome", "security_audit_logs", ["outcome"])
    op.create_index("ix_security_audit_logs_created_at", "security_audit_logs", ["created_at"])
    op.create_index(
        "ix_security_audit_event_created", "security_audit_logs", ["event_type", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("security_audit_logs")
    op.drop_table("mfa_recovery_codes")
    op.drop_table("user_mfa")
    op.drop_table("user_sessions")
    op.drop_table("officer_application_reviews")
    op.drop_table("officer_verification_documents")
    op.drop_table("officer_applications")

    op.drop_index("ix_users_officer_status", table_name="users")
    op.drop_column("users", "sessions_invalidated_before")
    op.drop_column("users", "jurisdiction_district")
    op.drop_column("users", "jurisdiction_state")
    op.drop_column("users", "mfa_required")
    op.drop_column("users", "officer_status")
