"""Create evidence management and VisionVerify analysis tables

Revision ID: 0005_evidence_and_vision
Revises: 0004_add_postgis_location_geom
Create Date: 2026-12-18

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0005_evidence_and_vision"
down_revision: Union[str, Sequence[str], None] = "0004_add_postgis_location_geom"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create project_evidence, evidence_analyses, evidence_findings, and evidence_reviews."""
    op.create_table(
        "project_evidence",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("evidence_uid", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("submitted_by_user_id", sa.Integer(), nullable=True),
        sa.Column("evidence_type", sa.String(length=48), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=128), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
        sa.Column("perceptual_hash", sa.String(length=32), nullable=True),
        sa.Column("capture_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("capture_latitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column("capture_longitude", sa.Numeric(precision=9, scale=6), nullable=True),
        sa.Column(
            "processing_status",
            sa.String(length=32),
            server_default=sa.text("'UPLOADED'"),
            nullable=False,
        ),
        sa.Column(
            "verification_status",
            sa.String(length=32),
            server_default=sa.text("'PENDING_REVIEW'"),
            nullable=False,
        ),
        sa.Column(
            "is_archived",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "uploaded_at",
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
        sa.CheckConstraint("file_size_bytes > 0", name="ck_project_evidence_size_positive"),
        sa.CheckConstraint(
            "capture_latitude IS NULL OR (capture_latitude >= -90 AND capture_latitude <= 90)",
            name="ck_project_evidence_lat_range",
        ),
        sa.CheckConstraint(
            "capture_longitude IS NULL OR (capture_longitude >= -180 AND capture_longitude <= 180)",
            name="ck_project_evidence_lng_range",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["submitted_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("stored_filename"),
    )
    op.create_index("ix_project_evidence_uid", "project_evidence", ["evidence_uid"], unique=True)
    op.create_index("ix_project_evidence_project_id", "project_evidence", ["project_id"])
    op.create_index("ix_project_evidence_submitted_by", "project_evidence", ["submitted_by_user_id"])
    op.create_index("ix_project_evidence_type", "project_evidence", ["evidence_type"])
    op.create_index("ix_project_evidence_sha256", "project_evidence", ["sha256_checksum"])
    op.create_index("ix_project_evidence_phash", "project_evidence", ["perceptual_hash"])
    op.create_index("ix_project_evidence_proc_status", "project_evidence", ["processing_status"])
    op.create_index("ix_project_evidence_verif_status", "project_evidence", ["verification_status"])
    op.create_index("ix_project_evidence_archived", "project_evidence", ["is_archived"])

    op.create_table(
        "evidence_analyses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("evidence_id", sa.Integer(), nullable=False),
        sa.Column("pipeline_status", sa.String(length=32), nullable=False),
        sa.Column("image_quality", sa.String(length=32), nullable=True),
        sa.Column("quality_score", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("quality_explanation", sa.Text(), nullable=True),
        sa.Column("image_width", sa.Integer(), nullable=True),
        sa.Column("image_height", sa.Integer(), nullable=True),
        sa.Column("blur_score", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("brightness_mean", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("contrast_std", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("exif_metadata", sa.JSON(), nullable=True),
        sa.Column("predicted_category", sa.String(length=64), nullable=True),
        sa.Column("classification_confidence", sa.Numeric(precision=5, scale=4), nullable=True),
        sa.Column("model_info", sa.String(length=160), nullable=True),
        sa.Column("classification_explanation", sa.Text(), nullable=True),
        sa.Column("comparison_summary", sa.JSON(), nullable=True),
        sa.Column("pipeline_stages", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "analyzed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["evidence_id"], ["project_evidence.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evidence_analyses_evidence_id", "evidence_analyses", ["evidence_id"])

    op.create_table(
        "evidence_findings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("evidence_id", sa.Integer(), nullable=False),
        sa.Column("analysis_id", sa.Integer(), nullable=False),
        sa.Column("finding_code", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("supporting_metrics", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["evidence_id"], ["project_evidence.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["analysis_id"], ["evidence_analyses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evidence_findings_evidence_id", "evidence_findings", ["evidence_id"])
    op.create_index("ix_evidence_findings_analysis_id", "evidence_findings", ["analysis_id"])

    op.create_table(
        "evidence_reviews",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("evidence_id", sa.Integer(), nullable=False),
        sa.Column("reviewer_user_id", sa.Integer(), nullable=True),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("review_notes", sa.Text(), nullable=False),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["evidence_id"], ["project_evidence.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewer_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evidence_reviews_evidence_id", "evidence_reviews", ["evidence_id"])
    op.create_index("ix_evidence_reviews_reviewer_id", "evidence_reviews", ["reviewer_user_id"])


def downgrade() -> None:
    """Drop Phase 7 evidence and VisionVerify tables without modifying projects or users."""
    op.drop_index("ix_evidence_reviews_reviewer_id", table_name="evidence_reviews")
    op.drop_index("ix_evidence_reviews_evidence_id", table_name="evidence_reviews")
    op.drop_table("evidence_reviews")

    op.drop_index("ix_evidence_findings_analysis_id", table_name="evidence_findings")
    op.drop_index("ix_evidence_findings_evidence_id", table_name="evidence_findings")
    op.drop_table("evidence_findings")

    op.drop_index("ix_evidence_analyses_evidence_id", table_name="evidence_analyses")
    op.drop_table("evidence_analyses")

    op.drop_index("ix_project_evidence_archived", table_name="project_evidence")
    op.drop_index("ix_project_evidence_verif_status", table_name="project_evidence")
    op.drop_index("ix_project_evidence_proc_status", table_name="project_evidence")
    op.drop_index("ix_project_evidence_phash", table_name="project_evidence")
    op.drop_index("ix_project_evidence_sha256", table_name="project_evidence")
    op.drop_index("ix_project_evidence_type", table_name="project_evidence")
    op.drop_index("ix_project_evidence_submitted_by", table_name="project_evidence")
    op.drop_index("ix_project_evidence_project_id", table_name="project_evidence")
    op.drop_index("ix_project_evidence_uid", table_name="project_evidence")
    op.drop_table("project_evidence")
