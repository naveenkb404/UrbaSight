"""ExplainAudit AI service: deterministic explanations, investigation timelines, and controlled human reviews."""

from datetime import datetime, timezone
from typing import List

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.risk_fusion_config import RISK_FUSION_DISCLAIMER
from app.models.user import User, UserRole
from app.repositories import explain_audit_repository, risk_fusion_repository
from app.schemas.explain_audit import (
    AuditReviewCreateRequest,
    AuditReviewListResponse,
    AuditReviewResponse,
    AuditReviewUpdateRequest,
    EvidenceSupportItem,
    ExplainAuditDossierResponse,
    ProjectExplanationResponse,
    ProjectRecommendationsResponse,
    ProjectTimelineResponse,
    TimelineEventItem,
    TimelineHistoryStatus,
)
from app.schemas.risk_fusion import RiskAssessmentResponse
from app.services import (
    evidence_service,
    investigation_recommendation_service,
    risk_fusion_service,
)


def _build_explanation_from_assessment(
    assessment: RiskAssessmentResponse,
) -> ProjectExplanationResponse:
    active_signals = [s for s in assessment.signals if not s.is_duplicate_excluded]
    sev_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4, "INSUFFICIENT_DATA": 5}
    sorted_signals = sorted(
        active_signals, key=lambda s: (sev_order.get(s.severity, 9), s.source_engine, s.signal_id)
    )
    highest_impact = [
        s for s in sorted_signals if s.severity in ("CRITICAL", "HIGH", "MEDIUM")
    ][:8]

    main_dims = sorted(
        [d for d in assessment.dimension_scores if d.available],
        key=lambda d: -(d.weighted_contribution or 0.0),
    )

    if assessment.risk_classification == "INSUFFICIENT_DATA":
        why_summary = (
            f"Project {assessment.project_code} is classified as INSUFFICIENT_DATA because only "
            f"{len(assessment.available_dimensions)} of 6 risk dimensions ({assessment.data_coverage_pct}% configured weight) "
            "had evaluable source records. UrbaSight does not fabricate risk scores when core data is absent."
        )
    else:
        top_dim_text = ", ".join(
            f"{d.label} ({d.raw_score}/100, eff. weight {d.effective_weight_pct}%)"
            for d in main_dims[:3]
        )
        partial_note = (
            f" Partial coverage ({assessment.data_coverage_pct}%) applies; weights were renormalized over available dimensions."
            if assessment.partial_coverage_disclosed
            else " All six risk dimensions were evaluated."
        )
        why_summary = (
            f"Project {assessment.project_code} received an overall Risk Fusion classification of "
            f"{assessment.risk_classification} (score {assessment.overall_risk_score}/100) with "
            f"{assessment.confidence_level} confidence ({assessment.confidence_score}%). "
            f"Primary contributors: {top_dim_text}.{partial_note}"
        )

    supporting_evidence = [
        EvidenceSupportItem(
            signal_id=s.signal_id,
            source_engine=s.source_engine,
            finding_type=s.finding_type,
            severity=s.severity,
            evidence_quality=s.evidence_quality,
            is_verified=s.is_verified,
            observation=s.observation,
            explanation=s.explanation,
            supporting_references=s.supporting_references,
        )
        for s in sorted_signals
    ]

    uncertain: List[str] = []
    if assessment.confidence_level != "HIGH":
        uncertain.append(
            f"Overall assessment confidence is {assessment.confidence_level} ({assessment.confidence_score}%) due to data coverage or unverified evidence."
        )
    unverified_cnt = sum(
        1 for s in active_signals if not s.is_verified and s.severity in ("MEDIUM", "HIGH", "CRITICAL")
    )
    if unverified_cnt > 0:
        uncertain.append(
            f"{unverified_cnt} elevated analytical signal(s) remain unverified observations requiring human auditor inspection."
        )
    if assessment.evidence_verification_pct is None:
        uncertain.append("No submitted field evidence has been verified by a human auditor yet.")
    elif assessment.evidence_verification_pct < 100.0:
        uncertain.append(
            f"Only {assessment.evidence_verification_pct}% of submitted project evidence has passed human verification."
        )

    return ProjectExplanationResponse(
        project_id=assessment.project_id,
        project_code=assessment.project_code,
        project_name=assessment.project_name,
        assessment_uid=assessment.assessment_uid,
        version_number=assessment.version_number,
        overall_risk_score=assessment.overall_risk_score,
        risk_classification=assessment.risk_classification,
        confidence_score=assessment.confidence_score,
        confidence_level=assessment.confidence_level,
        data_coverage_pct=assessment.data_coverage_pct,
        evidence_verification_pct=assessment.evidence_verification_pct,
        why_flagged_summary=why_summary,
        main_contributing_dimensions=assessment.dimension_scores,
        highest_impact_signals=highest_impact,
        supporting_evidence=supporting_evidence,
        uncertain_or_unverified_indicators=uncertain,
        missing_information=assessment.missing_information,
        correlated_observations=assessment.correlated_groups,
        duplicate_signals_excluded=assessment.duplicate_signals_excluded,
        contributing_engines=list(assessment.contributing_engines),
        disclaimer=RISK_FUSION_DISCLAIMER,
        generated_at=datetime.now(timezone.utc),
    )


def get_project_explanation(
    db: Session, *, project_id: int, current_user: User
) -> ProjectExplanationResponse:
    assessment = risk_fusion_service.get_or_create_project_assessment(
        db, project_id=project_id, current_user=current_user
    )
    return _build_explanation_from_assessment(assessment)


def get_project_recommendations(
    db: Session, *, project_id: int, current_user: User
) -> ProjectRecommendationsResponse:
    assessment = risk_fusion_service.get_or_create_project_assessment(
        db, project_id=project_id, current_user=current_user
    )
    recs = investigation_recommendation_service.generate_recommendations(assessment)
    return ProjectRecommendationsResponse(
        project_id=assessment.project_id,
        project_code=assessment.project_code,
        project_name=assessment.project_name,
        assessment_uid=assessment.assessment_uid,
        recommendations=recs,
        disclaimer=RISK_FUSION_DISCLAIMER,
        generated_at=datetime.now(timezone.utc),
    )


def get_project_timeline(
    db: Session, *, project_id: int, current_user: User
) -> ProjectTimelineResponse:
    project = evidence_service.ensure_project_access(
        db, project_id=project_id, current_user=current_user
    )
    if project.is_archived:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    assessments_desc = risk_fusion_repository.list_assessment_history(db, project.id, limit=50)
    assessments = list(reversed(assessments_desc))  # oldest -> newest for diffing
    ev_rows, ev_revs = explain_audit_repository.list_evidence_timeline_records(db, project.id)
    audit_reviews = explain_audit_repository.list_audit_reviews_for_project(db, project.id)

    events: List[TimelineEventItem] = []
    prev_assessment = None
    prev_signal_types: set[str] = set()

    for idx, assm in enumerate(assessments):
        curr_signal_types = {
            f"{s.source_engine}:{s.finding_type}"
            for s in assm.signals
            if not s.is_duplicate_excluded and s.severity in ("MEDIUM", "HIGH", "CRITICAL")
        }
        if prev_assessment is None:
            events.append(
                TimelineEventItem(
                    event_id=f"TL-ASSM-{assm.id}",
                    event_type="ASSESSMENT_CREATED",
                    actor_type="AUTOMATED_ANALYTICS",
                    title=f"Risk Fusion Assessment v{assm.version_number} Created ({assm.risk_classification})",
                    summary=(
                        f"Initial automated assessment computed: classification {assm.risk_classification}, "
                        f"score {assm.overall_risk_score}, coverage {assm.data_coverage_pct}%."
                    ),
                    details={
                        "assessment_uid": assm.assessment_uid,
                        "version_number": assm.version_number,
                        "risk_classification": assm.risk_classification,
                        "overall_risk_score": float(assm.overall_risk_score)
                        if assm.overall_risk_score is not None
                        else None,
                        "data_coverage_pct": float(assm.data_coverage_pct),
                    },
                    timestamp=assm.assessed_at,
                )
            )
        else:
            newly_detected = sorted(curr_signal_types - prev_signal_types)
            resolved = sorted(prev_signal_types - curr_signal_types)
            changed_class = prev_assessment.risk_classification != assm.risk_classification
            event_type = "CLASSIFICATION_CHANGED" if changed_class else "ASSESSMENT_CREATED"
            title = (
                f"Risk Classification Changed: {prev_assessment.risk_classification} → {assm.risk_classification} (v{assm.version_number})"
                if changed_class
                else f"Risk Fusion Assessment v{assm.version_number} Refreshed ({assm.risk_classification})"
            )
            events.append(
                TimelineEventItem(
                    event_id=f"TL-ASSM-{assm.id}-{idx}",
                    event_type=event_type,  # type: ignore[arg-type]
                    actor_type="AUTOMATED_ANALYTICS",
                    title=title,
                    summary=(
                        f"Coverage: {prev_assessment.data_coverage_pct}% → {assm.data_coverage_pct}%. "
                        f"New elevated indicators: {len(newly_detected)}; no-longer-present: {len(resolved)}."
                    ),
                    details={
                        "assessment_uid": assm.assessment_uid,
                        "version_number": assm.version_number,
                        "previous_classification": prev_assessment.risk_classification,
                        "new_classification": assm.risk_classification,
                        "newly_detected_indicators": newly_detected,
                        "resolved_indicators": resolved,
                        "previous_coverage_pct": float(prev_assessment.data_coverage_pct),
                        "new_coverage_pct": float(assm.data_coverage_pct),
                    },
                    timestamp=assm.assessed_at,
                )
            )
        prev_assessment = assm
        prev_signal_types = curr_signal_types

    for ev in ev_rows:
        events.append(
            TimelineEventItem(
                event_id=f"TL-EV-{ev.id}",
                event_type="EVIDENCE_SUBMITTED",
                actor_type="HUMAN_REVIEWER",
                title=f"Evidence Uploaded: {ev.evidence_uid} ({ev.evidence_type})",
                summary=f"Uploaded file '{ev.title or ev.original_filename}' (status: {ev.verification_status}).",
                details={"evidence_uid": ev.evidence_uid, "evidence_type": ev.evidence_type},
                timestamp=ev.uploaded_at,
            )
        )

    for erev in ev_revs:
        events.append(
            TimelineEventItem(
                event_id=f"TL-EVREV-{erev.id}",
                event_type="EVIDENCE_REVIEWED",
                actor_type="HUMAN_REVIEWER",
                title=f"Evidence Verification Decision: {erev.decision}",
                summary=erev.review_notes,
                details={"evidence_id": erev.evidence_id, "decision": erev.decision},
                timestamp=erev.reviewed_at,
            )
        )

    for arev in audit_reviews:
        events.append(
            TimelineEventItem(
                event_id=f"TL-AREV-{arev.id}",
                event_type="HUMAN_AUDIT_REVIEW",
                actor_type="HUMAN_REVIEWER",
                title=f"Human Investigation Review: {arev.review_status} by {arev.reviewer_name}",
                summary=arev.rationale,
                details={
                    "review_id": arev.id,
                    "reviewer_name": arev.reviewer_name,
                    "reviewer_role": arev.reviewer_role,
                    "review_status": arev.review_status,
                    "flagged_finding_ids": arev.flagged_finding_ids,
                },
                timestamp=arev.created_at,
            )
        )

    events.sort(key=lambda e: e.timestamp, reverse=True)
    history_status: TimelineHistoryStatus = (
        "AVAILABLE" if (len(assessments) >= 2 or len(events) >= 2) else "INSUFFICIENT_HISTORY"
    )

    return ProjectTimelineResponse(
        project_id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        history_status=history_status,
        assessment_versions_count=len(assessments),
        events=events,
        disclaimer=RISK_FUSION_DISCLAIMER,
        generated_at=datetime.now(timezone.utc),
    )


def list_project_reviews(
    db: Session, *, project_id: int, current_user: User
) -> AuditReviewListResponse:
    project = evidence_service.ensure_project_access(
        db, project_id=project_id, current_user=current_user
    )
    if project.is_archived:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    rows = explain_audit_repository.list_audit_reviews_for_project(db, project.id)
    items = [AuditReviewResponse.model_validate(r) for r in rows]
    return AuditReviewListResponse(
        project_id=project.id,
        project_code=project.project_code,
        total=len(items),
        latest_status=items[0].review_status if items else None,
        items=items,
    )


def create_project_review(
    db: Session,
    *,
    project_id: int,
    payload: AuditReviewCreateRequest,
    current_user: User,
) -> AuditReviewResponse:
    """Record a human audit review decision without modifying automated risk scores."""
    project = evidence_service.ensure_project_access(
        db, project_id=project_id, current_user=current_user
    )
    if project.is_archived:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    latest_assessment = risk_fusion_repository.get_latest_assessment(db, project.id)
    created = explain_audit_repository.create_audit_review(
        db,
        project_id=project.id,
        assessment_id=latest_assessment.id if latest_assessment else None,
        reviewer_user_id=current_user.id,
        reviewer_name=current_user.full_name,
        reviewer_role=current_user.role,
        review_status=payload.review_status,
        rationale=payload.rationale,
        investigation_notes=payload.investigation_notes,
        flagged_finding_ids=payload.flagged_finding_ids,
        requested_documentation=payload.requested_documentation,
    )
    return AuditReviewResponse.model_validate(created)


def update_project_review(
    db: Session,
    *,
    review_id: int,
    payload: AuditReviewUpdateRequest,
    current_user: User,
) -> AuditReviewResponse:
    review = explain_audit_repository.get_audit_review_by_id(db, review_id)
    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit review not found.")

    evidence_service.ensure_project_access(
        db, project_id=review.project_id, current_user=current_user
    )
    if current_user.role != UserRole.ADMIN.value and review.reviewer_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an Administrator or the original reviewer may modify this review record.",
        )

    updates = {"rationale": payload.rationale}
    if payload.review_status is not None:
        updates["review_status"] = payload.review_status
    if payload.investigation_notes is not None:
        updates["investigation_notes"] = payload.investigation_notes
    if payload.flagged_finding_ids is not None:
        updates["flagged_finding_ids"] = payload.flagged_finding_ids
    if payload.requested_documentation is not None:
        updates["requested_documentation"] = payload.requested_documentation

    updated = explain_audit_repository.update_audit_review(db, review, **updates)
    return AuditReviewResponse.model_validate(updated)


def get_full_dossier(
    db: Session, *, project_id: int, current_user: User
) -> ExplainAuditDossierResponse:
    assessment = risk_fusion_service.get_or_create_project_assessment(
        db, project_id=project_id, current_user=current_user
    )
    explanation = _build_explanation_from_assessment(assessment)
    recs = investigation_recommendation_service.generate_recommendations(assessment)
    timeline = get_project_timeline(db, project_id=project_id, current_user=current_user)
    reviews = list_project_reviews(db, project_id=project_id, current_user=current_user)

    return ExplainAuditDossierResponse(
        assessment=assessment,
        explanation=explanation,
        recommendations=recs,
        timeline=timeline,
        latest_review=reviews.items[0] if reviews.items else None,
        total_reviews=reviews.total,
        disclaimer=RISK_FUSION_DISCLAIMER,
        generated_at=datetime.now(timezone.utc),
    )
