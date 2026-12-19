from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ProjectEvidence(Base):
    """Persistent evidence metadata linked to a Project and submitting User."""

    __tablename__ = "project_evidence"
    __table_args__ = (
        CheckConstraint("file_size_bytes > 0", name="ck_project_evidence_size_positive"),
        CheckConstraint(
            "capture_latitude IS NULL OR (capture_latitude >= -90 AND capture_latitude <= 90)",
            name="ck_project_evidence_lat_range",
        ),
        CheckConstraint(
            "capture_longitude IS NULL OR (capture_longitude >= -180 AND capture_longitude <= 180)",
            name="ck_project_evidence_lng_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    evidence_uid: Mapped[str] = mapped_column(String(36), unique=True, index=True, nullable=False)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    submitted_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )

    evidence_type: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    perceptual_hash: Mapped[Optional[str]] = mapped_column(String(32), index=True, nullable=True)

    capture_timestamp: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    capture_latitude: Mapped[Optional[Decimal]] = mapped_column(Numeric(9, 6), nullable=True)
    capture_longitude: Mapped[Optional[Decimal]] = mapped_column(Numeric(9, 6), nullable=True)

    processing_status: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False, server_default=text("'UPLOADED'")
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False, server_default=text("'PENDING_REVIEW'")
    )

    is_archived: Mapped[bool] = mapped_column(
        Boolean, index=True, nullable=False, server_default=text("false")
    )
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    analyses: Mapped[List["EvidenceAnalysis"]] = relationship(
        back_populates="evidence", cascade="all, delete-orphan"
    )
    findings: Mapped[List["EvidenceFinding"]] = relationship(
        back_populates="evidence", cascade="all, delete-orphan"
    )
    reviews: Mapped[List["EvidenceReview"]] = relationship(
        back_populates="evidence", cascade="all, delete-orphan"
    )


class EvidenceAnalysis(Base):
    """Automated VisionVerify analysis run linked to a ProjectEvidence record."""

    __tablename__ = "evidence_analyses"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    evidence_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("project_evidence.id", ondelete="CASCADE"), index=True, nullable=False
    )
    pipeline_status: Mapped[str] = mapped_column(String(32), nullable=False)

    image_quality: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    quality_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    quality_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    image_width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    image_height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    blur_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True)
    brightness_mean: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)
    contrast_std: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)

    exif_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    predicted_category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    classification_confidence: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(5, 4), nullable=True
    )
    model_info: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    classification_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    comparison_summary: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    pipeline_stages: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    analyzed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    evidence: Mapped["ProjectEvidence"] = relationship(back_populates="analyses")
    findings: Mapped[List["EvidenceFinding"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )


class EvidenceFinding(Base):
    """Traceable finding produced by VisionVerify analysis."""

    __tablename__ = "evidence_findings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    evidence_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("project_evidence.id", ondelete="CASCADE"), index=True, nullable=False
    )
    analysis_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("evidence_analyses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    finding_code: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_metrics: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    evidence: Mapped["ProjectEvidence"] = relationship(back_populates="findings")
    analysis: Mapped["EvidenceAnalysis"] = relationship(back_populates="findings")


class EvidenceReview(Base):
    """Explicit human auditor verification decision record."""

    __tablename__ = "evidence_reviews"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    evidence_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("project_evidence.id", ondelete="CASCADE"), index=True, nullable=False
    )
    reviewer_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    review_notes: Mapped[str] = mapped_column(Text, nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    evidence: Mapped["ProjectEvidence"] = relationship(back_populates="reviews")
