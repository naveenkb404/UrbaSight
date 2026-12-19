"""Create Phase 9 Risk Fusion and ExplainAudit human review tables.

Revision ID: 0007_risk_fusion_explain_audit
Revises: 0006_phase8_indexes_sources
Create Date: 2026-12-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_risk_fusion_explain_audit"
down_revision: Union[str, Sequence[str], None] = "0006_phase8_indexes_sources"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "risk_assessments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("assessment_uid", sa.String(length=48), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("scoring_config_version", sa.String(length=32), nullable=False),
        sa.Column("triggered_by_user_id", sa.Integer(), nullable=True),
        sa.Column("overall_risk_score", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("risk_classification", sa.String(length=32), nullable=False),
        sa.Column("confidence_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("confidence_level", sa.String(length=16), nullable=False),
        sa.Column("data_coverage_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("evidence_verification_pct", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("available_dimensions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("unavailable_dimensions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("dimension_scores", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("contributing_engines", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("missing_information", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("duplicate_signals_excluded", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("recommended_priorities", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("methodology_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_latest", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("assessed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "risk_classification IN ('INSUFFICIENT_DATA', 'LOW', 'MODERATE', 'HIGH', 'CRITICAL')",
            name="ck_risk_assessments_classification",
        ),
        sa.CheckConstraint(
            "confidence_level IN ('LOW', 'MODERATE', 'HIGH')",
            name="ck_risk_assessments_confidence_level",
        ),
        sa.CheckConstraint(
            "overall_risk_score IS NULL OR (overall_risk_score >= 0 AND overall_risk_score <= 100)",
            name="ck_risk_assessments_score_range",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["triggered_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("assessment_uid"),
    )
    op.create_index("ix_risk_assessments_assessment_uid", "risk_assessments", ["assessment_uid"], unique=True)
    op.create_index("ix_risk_assessments_project_id", "risk_assessments", ["project_id"])
    op.create_index("ix_risk_assessments_risk_classification", "risk_assessments", ["risk_classification"])
    op.create_index("ix_risk_assessments_is_latest", "risk_assessments", ["is_latest"])
    op.create_index("ix_risk_assessments_triggered_by_user_id", "risk_assessments", ["triggered_by_user_id"])

    op.create_table(
        "risk_assessment_signals",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("assessment_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("signal_id", sa.String(length=80), nullable=False),
        sa.Column("source_engine", sa.String(length=32), nullable=False),
        sa.Column("dimension", sa.String(length=40), nullable=False),
        sa.Column("finding_type", sa.String(length=120), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("confidence", sa.Numeric(precision=5, scale=4), nullable=True),
        sa.Column("evidence_quality", sa.String(length=32), nullable=False),
        sa.Column("observation", sa.Text(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("supporting_references", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("data_completeness", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("is_verified", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("requires_human_review", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_duplicate_excluded", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("duplicate_reason", sa.Text(), nullable=True),
        sa.Column("source_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_engine IN ('PROJECT_PULSE', 'FAIR_COST', 'GEO_TEMPORAL', 'VISION_VERIFY', 'NETWORK_GUARD', 'TERRA_VERIFY')",
            name="ck_risk_signals_source_engine",
        ),
        sa.CheckConstraint(
            "severity IN ('INSUFFICIENT_DATA', 'INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="ck_risk_signals_severity",
        ),
        sa.CheckConstraint(
            "evidence_quality IN ('VERIFIED_EVIDENCE', 'ANALYTICAL_OBSERVATION', 'UNVERIFIED_OBSERVATION', 'INSUFFICIENT_INFORMATION')",
            name="ck_risk_signals_evidence_quality",
        ),
        sa.ForeignKeyConstraint(["assessment_id"], ["risk_assessments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_risk_assessment_signals_assessment_id", "risk_assessment_signals", ["assessment_id"])
    op.create_index("ix_risk_assessment_signals_project_id", "risk_assessment_signals", ["project_id"])
    op.create_index("ix_risk_assessment_signals_source_engine", "risk_assessment_signals", ["source_engine"])
    op.create_index("ix_risk_assessment_signals_dimension", "risk_assessment_signals", ["dimension"])

    op.create_table(
        "risk_signal_correlations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("assessment_id", sa.Integer(), nullable=False),
        sa.Column("correlation_code", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("source_engines", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("signal_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("interpretation", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["assessment_id"], ["risk_assessments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_risk_signal_correlations_assessment_id", "risk_signal_correlations", ["assessment_id"])

    op.create_table(
        "audit_reviews",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("assessment_id", sa.Integer(), nullable=True),
        sa.Column("reviewer_user_id", sa.Integer(), nullable=True),
        sa.Column("reviewer_name", sa.String(length=150), nullable=False),
        sa.Column("reviewer_role", sa.String(length=32), nullable=False),
        sa.Column("review_status", sa.String(length=48), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("investigation_notes", sa.Text(), nullable=True),
        sa.Column("flagged_finding_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("requested_documentation", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "review_status IN ('PENDING_REVIEW', 'UNDER_INVESTIGATION', 'ADDITIONAL_INFORMATION_REQUIRED', 'REVIEWED', 'CLOSED')",
            name="ck_audit_reviews_status",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assessment_id"], ["risk_assessments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewer_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_reviews_project_id", "audit_reviews", ["project_id"])
    op.create_index("ix_audit_reviews_assessment_id", "audit_reviews", ["assessment_id"])
    op.create_index("ix_audit_reviews_reviewer_user_id", "audit_reviews", ["reviewer_user_id"])
    op.create_index("ix_audit_reviews_review_status", "audit_reviews", ["review_status"])


def downgrade() -> None:
    op.drop_index("ix_audit_reviews_review_status", table_name="audit_reviews")
    op.drop_index("ix_audit_reviews_reviewer_user_id", table_name="audit_reviews")
    op.drop_index("ix_audit_reviews_assessment_id", table_name="audit_reviews")
    op.drop_index("ix_audit_reviews_project_id", table_name="audit_reviews")
    op.drop_table("audit_reviews")

    op.drop_index("ix_risk_signal_correlations_assessment_id", table_name="risk_signal_correlations")
    op.drop_table("risk_signal_correlations")

    op.drop_index("ix_risk_assessment_signals_dimension", table_name="risk_assessment_signals")
    op.drop_index("ix_risk_assessment_signals_source_engine", table_name="risk_assessment_signals")
    op.drop_index("ix_risk_assessment_signals_project_id", table_name="risk_assessment_signals")
    op.drop_index("ix_risk_assessment_signals_assessment_id", table_name="risk_assessment_signals")
    op.drop_table("risk_assessment_signals")

    op.drop_index("ix_risk_assessments_triggered_by_user_id", table_name="risk_assessments")
    op.drop_index("ix_risk_assessments_is_latest", table_name="risk_assessments")
    op.drop_index("ix_risk_assessments_risk_classification", table_name="risk_assessments")
    op.drop_index("ix_risk_assessments_project_id", table_name="risk_assessments")
    op.drop_index("ix_risk_assessments_assessment_uid", table_name="risk_assessments")
    op.drop_table("risk_assessments")
