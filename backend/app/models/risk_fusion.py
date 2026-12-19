from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class RiskAssessment(Base):
    """Immutable, versioned Risk Fusion assessment snapshot for a project."""

    __tablename__ = "risk_assessments"
    __table_args__ = (
        CheckConstraint(
            "risk_classification IN ('INSUFFICIENT_DATA', 'LOW', 'MODERATE', 'HIGH', 'CRITICAL')",
            name="ck_risk_assessments_classification",
        ),
        CheckConstraint(
            "confidence_level IN ('LOW', 'MODERATE', 'HIGH')",
            name="ck_risk_assessments_confidence_level",
        ),
        CheckConstraint(
            "overall_risk_score IS NULL OR (overall_risk_score >= 0 AND overall_risk_score <= 100)",
            name="ck_risk_assessments_score_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    assessment_uid: Mapped[str] = mapped_column(String(48), unique=True, index=True, nullable=False)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    scoring_config_version: Mapped[str] = mapped_column(String(32), nullable=False)
    triggered_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )

    overall_risk_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    risk_classification: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(16), nullable=False)
    data_coverage_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    evidence_verification_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)

    available_dimensions: Mapped[List[str]] = mapped_column(JSONB, nullable=False)
    unavailable_dimensions: Mapped[List[str]] = mapped_column(JSONB, nullable=False)
    dimension_scores: Mapped[List[Dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    contributing_engines: Mapped[List[str]] = mapped_column(JSONB, nullable=False)
    missing_information: Mapped[List[str]] = mapped_column(JSONB, nullable=False)
    duplicate_signals_excluded: Mapped[List[Dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    recommended_priorities: Mapped[List[str]] = mapped_column(JSONB, nullable=False)
    methodology_summary: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False)

    is_latest: Mapped[bool] = mapped_column(
        Boolean, index=True, nullable=False, server_default=text("true")
    )
    assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    signals: Mapped[List["RiskAssessmentSignal"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan", order_by="RiskAssessmentSignal.id"
    )
    correlations: Mapped[List["RiskSignalCorrelation"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan", order_by="RiskSignalCorrelation.id"
    )


class RiskAssessmentSignal(Base):
    """Normalized signal from one of the six engines attached to a RiskAssessment."""

    __tablename__ = "risk_assessment_signals"
    __table_args__ = (
        CheckConstraint(
            "source_engine IN ('PROJECT_PULSE', 'FAIR_COST', 'GEO_TEMPORAL', 'VISION_VERIFY', 'NETWORK_GUARD', 'TERRA_VERIFY')",
            name="ck_risk_signals_source_engine",
        ),
        CheckConstraint(
            "severity IN ('INSUFFICIENT_DATA', 'INFO', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="ck_risk_signals_severity",
        ),
        CheckConstraint(
            "evidence_quality IN ('VERIFIED_EVIDENCE', 'ANALYTICAL_OBSERVATION', 'UNVERIFIED_OBSERVATION', 'INSUFFICIENT_INFORMATION')",
            name="ck_risk_signals_evidence_quality",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("risk_assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    signal_id: Mapped[str] = mapped_column(String(80), nullable=False)
    source_engine: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    dimension: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    finding_type: Mapped[str] = mapped_column(String(120), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    confidence: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 4), nullable=True)
    evidence_quality: Mapped[str] = mapped_column(String(32), nullable=False)
    observation: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_references: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False)
    data_completeness: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    requires_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_duplicate_excluded: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    duplicate_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    assessment: Mapped["RiskAssessment"] = relationship(back_populates="signals")


class RiskSignalCorrelation(Base):
    """Cross-engine correlated finding group attached to a RiskAssessment."""

    __tablename__ = "risk_signal_correlations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("risk_assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    correlation_code: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    source_engines: Mapped[List[str]] = mapped_column(JSONB, nullable=False)
    signal_ids: Mapped[List[str]] = mapped_column(JSONB, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    interpretation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    assessment: Mapped["RiskAssessment"] = relationship(back_populates="correlations")


class AuditReview(Base):
    """Controlled human investigation review record (separate from automated risk scores)."""

    __tablename__ = "audit_reviews"
    __table_args__ = (
        CheckConstraint(
            "review_status IN ('PENDING_REVIEW', 'UNDER_INVESTIGATION', 'ADDITIONAL_INFORMATION_REQUIRED', 'REVIEWED', 'CLOSED')",
            name="ck_audit_reviews_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    assessment_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("risk_assessments.id", ondelete="SET NULL"), index=True, nullable=True
    )
    reviewer_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    reviewer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    reviewer_role: Mapped[str] = mapped_column(String(32), nullable=False)

    review_status: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    investigation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    flagged_finding_ids: Mapped[List[str]] = mapped_column(JSONB, nullable=False)
    requested_documentation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
