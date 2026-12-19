"""VisionVerify AI orchestration: image processing pipeline, visual comparison, and progress consistency."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.storage import get_evidence_storage
from app.models.user import User
from app.repositories import evidence_repository
from app.schemas.vision_verify import (
    EvidenceAnalysisResponse,
    EvidenceItemResponse,
    ProgressComparisonResponse,
    ProgressConsistencyStatus,
    ProjectVisionSummaryResponse,
)
from app.services import evidence_service, image_analysis_service, project_pulse_service

PROGRESS_DISCLAIMER = (
    "A photograph cannot independently establish an exact construction completion percentage. "
    "Automated VisionVerify comparisons support human review and are not proof of misrepresentation."
)


def _stage(name: str, stage_status: str, note: str = "") -> Dict[str, Any]:
    return {"stage": name, "status": stage_status, "note": note}


def analyze_evidence(
    db: Session,
    *,
    evidence_id: int,
    current_user: User,
) -> EvidenceAnalysisResponse:
    """Execute the traceable VisionVerify processing pipeline on a stored evidence item."""
    evidence = evidence_service.get_authorized_evidence(
        db, evidence_id=evidence_id, current_user=current_user
    )
    evidence_repository.update_evidence(db, evidence, processing_status="PROCESSING")

    stages: List[Dict[str, Any]] = [
        _stage("upload_received", "COMPLETED", f"Uploaded {evidence.uploaded_at.isoformat()}"),
        _stage("file_validation", "COMPLETED", f"Verified {evidence.mime_type} ({evidence.file_size_bytes} bytes)"),
        _stage("secure_storage", "COMPLETED", "Isolated storage verified via SHA-256"),
    ]

    storage = get_evidence_storage()
    try:
        content = storage.read_bytes(evidence.stored_filename)
        if image_analysis_service.compute_sha256(content) != evidence.sha256_checksum:
            raise ValueError("Stored file checksum does not match registered SHA-256.")

        # Non-image supporting document handling
        if evidence.mime_type not in image_analysis_service.IMAGE_MIME_TYPES:
            checksum_dups = evidence_repository.find_checksum_matches(
                db, sha256_checksum=evidence.sha256_checksum, exclude_evidence_id=evidence.id
            )
            findings_payloads: List[Dict[str, Any]] = []
            if checksum_dups:
                findings_payloads.append(
                    {
                        "finding_code": "EXACT_DUPLICATE_DOCUMENT",
                        "severity": "MEDIUM",
                        "title": "Identical Document File Detected",
                        "explanation": (
                            f"Uploaded document matches SHA-256 checksum of {len(checksum_dups)} "
                            "other active evidence record(s). Review whether repeated submission was intended."
                        ),
                        "supporting_metrics": {"matching_evidence_ids": [d.id for d in checksum_dups]},
                    }
                )
            stages.extend(
                [
                    _stage("metadata_extraction", "SKIPPED", "PDF document; EXIF not applicable"),
                    _stage("quality_assessment", "SKIPPED", "PDF document; pixel quality not applicable"),
                    _stage("visual_analysis", "SKIPPED", "Document asset requires human document review"),
                    _stage("evidence_comparison", "COMPLETED", f"Checked SHA-256 duplicates ({len(checksum_dups)} match(es))"),
                    _stage("findings_generation", "COMPLETED", f"{len(findings_payloads)} finding(s) generated"),
                    _stage("human_review", evidence.verification_status, "Explicit human review required"),
                    _stage("final_verification", evidence.verification_status, "Pending human decision"),
                ]
            )
            analysis = evidence_repository.create_analysis_with_findings(
                db,
                analysis_fields={
                    "evidence_id": evidence.id,
                    "pipeline_status": "COMPLETED",
                    "image_quality": "NOT_APPLICABLE",
                    "quality_explanation": "Supporting PDF document; image pixel quality checks do not apply.",
                    "predicted_category": "NOT_APPLICABLE",
                    "model_info": "Document-Checksum-Validator-v1",
                    "classification_explanation": "PDF documents are validated by signature and checksum for human review.",
                    "comparison_summary": {
                        "exact_duplicate_count": len(checksum_dups),
                        "exact_duplicate_ids": [d.id for d in checksum_dups],
                        "similar_image_matches": [],
                    },
                    "pipeline_stages": stages,
                },
                findings_payloads=findings_payloads,
            )
            evidence_repository.update_evidence(db, evidence, processing_status="ANALYZED")
            return EvidenceAnalysisResponse.model_validate(analysis)

        # Photographic image analysis
        img_out = image_analysis_service.analyze_image_bytes(content)

        # Persist extracted unverified EXIF metadata & perceptual hash on evidence record
        evidence_repository.update_evidence(
            db,
            evidence,
            perceptual_hash=img_out.perceptual_hash,
            capture_timestamp=img_out.capture_timestamp,
            capture_latitude=img_out.capture_latitude,
            capture_longitude=img_out.capture_longitude,
        )

        stages.append(
            _stage(
                "metadata_extraction",
                "COMPLETED",
                "Unverified EXIF extracted" if img_out.exif_metadata.get("has_exif") else "No EXIF metadata present",
            )
        )
        stages.append(
            _stage("quality_assessment", "COMPLETED", f"{img_out.quality_level} ({img_out.quality_score}/100)")
        )
        stages.append(
            _stage("visual_analysis", "COMPLETED", f"{img_out.classification.predicted_category}")
        )

        # Compare against other evidence records (checksum duplicates + perceptual similarity)
        exact_dups = evidence_repository.find_checksum_matches(
            db, sha256_checksum=evidence.sha256_checksum, exclude_evidence_id=evidence.id
        )
        project_peers = evidence_repository.list_project_images_with_hash(
            db, project_id=evidence.project_id, exclude_evidence_id=evidence.id
        )
        similar_matches: List[Dict[str, Any]] = []
        for peer in project_peers:
            if not peer.perceptual_hash:
                continue
            hamming, sim_pct = image_analysis_service.perceptual_similarity_pct(
                img_out.perceptual_hash, peer.perceptual_hash
            )
            if sim_pct >= 88.0:
                similar_matches.append(
                    {
                        "evidence_id": peer.id,
                        "evidence_uid": peer.evidence_uid,
                        "evidence_type": peer.evidence_type,
                        "hamming_distance": hamming,
                        "similarity_pct": sim_pct,
                    }
                )

        comparison_summary = {
            "exact_duplicate_count": len(exact_dups),
            "exact_duplicate_ids": [d.id for d in exact_dups],
            "similar_image_count": len(similar_matches),
            "similar_image_matches": similar_matches,
            "comparison_note": (
                "Visual similarity accounts for dHash structure only; similar camera angles, "
                "lighting, or repeated documentation of the same corridor are not proof of fraud."
            ),
        }
        stages.append(
            _stage(
                "evidence_comparison",
                "COMPLETED",
                f"{len(exact_dups)} exact checksum match(es), {len(similar_matches)} high-similarity peer(s)",
            )
        )

        # Generate traceable findings
        findings_payloads = []
        if img_out.quality_level in ("LOW_QUALITY", "UNUSABLE"):
            findings_payloads.append(
                {
                    "finding_code": f"IMAGE_QUALITY_{img_out.quality_level}",
                    "severity": "HIGH" if img_out.quality_level == "UNUSABLE" else "MEDIUM",
                    "title": f"Image Quality Flagged as {img_out.quality_level}",
                    "explanation": img_out.quality_explanation,
                    "supporting_metrics": {
                        "width": img_out.width,
                        "height": img_out.height,
                        "blur_score": str(img_out.blur_score),
                        "brightness_mean": str(img_out.brightness_mean),
                        "contrast_std": str(img_out.contrast_std),
                    },
                }
            )

        if not img_out.exif_metadata.get("has_exif"):
            findings_payloads.append(
                {
                    "finding_code": "EXIF_METADATA_ABSENT",
                    "severity": "INFO",
                    "title": "No EXIF Capture Metadata Present",
                    "explanation": (
                        "Image contains no EXIF capture timestamp or GPS tags. Upload timestamp "
                        "is tracked separately and is not treated as photograph capture time."
                    ),
                    "supporting_metrics": {"has_exif": False},
                }
            )

        if exact_dups:
            findings_payloads.append(
                {
                    "finding_code": "EXACT_DUPLICATE_IMAGE",
                    "severity": "HIGH",
                    "title": "Identical Photograph Checksum Found",
                    "explanation": (
                        f"File SHA-256 matches {len(exact_dups)} other active evidence record(s). "
                        "Human verification is required to confirm whether this was an accidental re-upload."
                    ),
                    "supporting_metrics": {"matching_evidence_ids": [d.id for d in exact_dups]},
                }
            )
        elif similar_matches:
            findings_payloads.append(
                {
                    "finding_code": "HIGH_VISUAL_SIMILARITY",
                    "severity": "MEDIUM",
                    "title": "High Visual Similarity With Existing Project Photo",
                    "explanation": (
                        f"Perceptual dHash similarity >= 88% detected against {len(similar_matches)} "
                        "other project image(s). Camera angle and lighting should be reviewed by a human auditor."
                    ),
                    "supporting_metrics": {"similar_matches": similar_matches},
                }
            )

        if img_out.classification.predicted_category in ("UNKNOWN", "INSUFFICIENT_CONFIDENCE"):
            findings_payloads.append(
                {
                    "finding_code": "CLASSIFICATION_NEEDS_HUMAN_REVIEW",
                    "severity": "INFO",
                    "title": f"Visual Classification: {img_out.classification.predicted_category}",
                    "explanation": img_out.classification.explanation,
                    "supporting_metrics": {
                        "confidence": str(img_out.classification.confidence),
                        "model_info": img_out.classification.model_info,
                    },
                }
            )

        stages.append(_stage("findings_generation", "COMPLETED", f"{len(findings_payloads)} finding(s)"))
        stages.append(_stage("human_review", evidence.verification_status, "Explicit human verification required"))
        stages.append(_stage("final_verification", evidence.verification_status, "Automated analysis does not auto-verify"))

        analysis = evidence_repository.create_analysis_with_findings(
            db,
            analysis_fields={
                "evidence_id": evidence.id,
                "pipeline_status": "COMPLETED",
                "image_quality": img_out.quality_level,
                "quality_score": img_out.quality_score,
                "quality_explanation": img_out.quality_explanation,
                "image_width": img_out.width,
                "image_height": img_out.height,
                "blur_score": img_out.blur_score,
                "brightness_mean": img_out.brightness_mean,
                "contrast_std": img_out.contrast_std,
                "exif_metadata": img_out.exif_metadata,
                "predicted_category": img_out.classification.predicted_category,
                "classification_confidence": img_out.classification.confidence,
                "model_info": img_out.classification.model_info,
                "classification_explanation": img_out.classification.explanation,
                "comparison_summary": comparison_summary,
                "pipeline_stages": stages,
            },
            findings_payloads=findings_payloads,
        )
        # Automated analysis completes processing but NEVER sets verification_status to VERIFIED
        evidence_repository.update_evidence(db, evidence, processing_status="ANALYZED")
        return EvidenceAnalysisResponse.model_validate(analysis)

    except Exception as exc:
        stages.append(_stage("pipeline_error", "FAILED", "Processing failed; safe retry supported"))
        evidence_repository.create_analysis_with_findings(
            db,
            analysis_fields={
                "evidence_id": evidence.id,
                "pipeline_status": "FAILED",
                "pipeline_stages": stages,
                "error_message": str(exc)[:500],
            },
            findings_payloads=[],
        )
        evidence_repository.update_evidence(db, evidence, processing_status="FAILED")
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Evidence analysis failed safely; inspect file integrity or retry.",
        )


def get_evidence_analysis(
    db: Session,
    *,
    evidence_id: int,
    current_user: User,
) -> EvidenceAnalysisResponse:
    evidence_service.get_authorized_evidence(db, evidence_id=evidence_id, current_user=current_user)
    analysis = evidence_repository.get_latest_analysis(db, evidence_id)
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No VisionVerify analysis exists yet for this evidence item.",
        )
    return EvidenceAnalysisResponse.model_validate(analysis)


def get_project_vision_summary(
    db: Session,
    *,
    project_id: int,
    current_user: User,
) -> ProjectVisionSummaryResponse:
    project = evidence_service.ensure_project_access(
        db, project_id=project_id, current_user=current_user
    )
    items, _total = evidence_repository.list_for_project(
        db, project_id=project_id, include_archived=False, page=1, page_size=200
    )

    dup_or_sim = 0
    low_qual = 0
    for item in items:
        latest = evidence_repository.get_latest_analysis(db, item.id)
        if latest is None:
            continue
        if latest.image_quality in ("LOW_QUALITY", "UNUSABLE"):
            low_qual += 1
        comp = latest.comparison_summary or {}
        if (comp.get("exact_duplicate_count", 0) > 0) or (comp.get("similar_image_count", 0) > 0):
            dup_or_sim += 1

    before_items = [i for i in items if i.evidence_type == "before_photo" and i.perceptual_hash]
    after_items = [i for i in items if i.evidence_type in ("after_photo", "completion_photo") and i.perceptual_hash]
    before_after_comp: Optional[Dict[str, Any]] = None
    if before_items and after_items:
        b_item = before_items[0]
        a_item = after_items[-1]
        hamming, sim_pct = image_analysis_service.perceptual_similarity_pct(
            b_item.perceptual_hash or "0" * 16, a_item.perceptual_hash or "0" * 16
        )
        visual_change_pct = round(100.0 - sim_pct, 2)
        before_after_comp = {
            "before_evidence_id": b_item.id,
            "before_evidence_uid": b_item.evidence_uid,
            "after_evidence_id": a_item.id,
            "after_evidence_uid": a_item.evidence_uid,
            "perceptual_similarity_pct": sim_pct,
            "visual_change_indicator_pct": visual_change_pct,
            "hamming_distance": hamming,
            "interpretation": (
                "Minimal visual change detected between before and after frames; verify camera framing and site activity."
                if visual_change_pct < 12.0
                else "Substantial visual difference detected between before and after photographs; confirm changes match project scope."
            ),
            "caveat": "Lighting, weather, and camera angle differences affect pixel-level visual change indicators.",
        }

    return ProjectVisionSummaryResponse(
        project_id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        total_evidence=len(items),
        analyzed_count=sum(1 for i in items if i.processing_status == "ANALYZED"),
        pending_review_count=sum(1 for i in items if i.verification_status == "PENDING_REVIEW"),
        verified_count=sum(1 for i in items if i.verification_status == "VERIFIED"),
        rejected_count=sum(1 for i in items if i.verification_status == "REJECTED"),
        needs_follow_up_count=sum(1 for i in items if i.verification_status == "NEEDS_FOLLOW_UP"),
        duplicate_or_similar_count=dup_or_sim,
        low_quality_or_unusable_count=low_qual,
        before_after_available=before_after_comp is not None,
        before_after_comparison=before_after_comp,
        evidence_items=[EvidenceItemResponse.model_validate(i) for i in items],
        evaluated_at=datetime.now(timezone.utc),
    )


def get_progress_comparison(
    db: Session,
    *,
    project_id: int,
    current_user: User,
) -> ProgressComparisonResponse:
    """Compare reported ProjectPulse progress against available submitted visual evidence."""
    project = evidence_service.ensure_project_access(
        db, project_id=project_id, current_user=current_user
    )
    pulse = project_pulse_service.analyze_project(project)
    items, _total = evidence_repository.list_for_project(
        db, project_id=project_id, include_archived=False, page=1, page_size=200
    )

    analyzed_images = []
    usable_images = []
    duplicate_flags = 0
    rejected_count = 0
    verified_count = 0
    evidence_refs = []

    for item in items:
        latest = evidence_repository.get_latest_analysis(db, item.id)
        if item.verification_status == "VERIFIED":
            verified_count += 1
        if item.verification_status == "REJECTED":
            rejected_count += 1
        if latest and item.mime_type in image_analysis_service.IMAGE_MIME_TYPES and latest.pipeline_status == "COMPLETED":
            analyzed_images.append((item, latest))
            if latest.image_quality in ("GOOD", "ACCEPTABLE"):
                usable_images.append((item, latest))
            comp = latest.comparison_summary or {}
            if comp.get("exact_duplicate_count", 0) > 0:
                duplicate_flags += 1
        evidence_refs.append(
            {
                "evidence_id": item.id,
                "evidence_uid": item.evidence_uid,
                "evidence_type": item.evidence_type,
                "processing_status": item.processing_status,
                "verification_status": item.verification_status,
                "uploaded_at": item.uploaded_at.isoformat(),
                "capture_timestamp": item.capture_timestamp.isoformat() if item.capture_timestamp else None,
            }
        )

    reported = Decimal(project.reported_progress or 0)
    findings: List[Dict[str, Any]] = []
    recommendations: List[str] = []

    if len(items) == 0 or len(analyzed_images) == 0:
        if reported >= Decimal("50.00"):
            consistency: ProgressConsistencyStatus = "POTENTIAL_INCONSISTENCY"
            findings.append(
                {
                    "code": "HIGH_REPORTED_PROGRESS_WITHOUT_VISUAL_EVIDENCE",
                    "severity": "HIGH",
                    "detail": (
                        f"Project reports {reported}% completion while zero analyzed photographic "
                        "evidence items are on record."
                    ),
                }
            )
            recommendations.append(
                "Request georeferenced site progress photographs before approving further milestone payments."
            )
        else:
            consistency = "INSUFFICIENT_EVIDENCE"
            findings.append(
                {
                    "code": "NO_ANALYZED_VISUAL_EVIDENCE",
                    "severity": "INFO",
                    "detail": "No analyzed photographic evidence is available yet to compare against reported progress.",
                }
            )
            recommendations.append(
                "Upload and analyze initial site photographs to establish a visual baseline."
            )
    elif len(usable_images) == 0 or rejected_count == len(items):
        consistency = "POTENTIAL_INCONSISTENCY"
        findings.append(
            {
                "code": "NO_USABLE_OR_ACCEPTED_EVIDENCE",
                "severity": "HIGH",
                "detail": (
                    "Submitted visual evidence was classified as LOW_QUALITY/UNUSABLE or rejected "
                    "during human review."
                ),
            }
        )
        recommendations.append("Request clear, high-resolution replacement site photographs.")
    elif duplicate_flags > 0 and reported >= Decimal("60.00"):
        consistency = "POTENTIAL_INCONSISTENCY"
        findings.append(
            {
                "code": "REPEATED_EVIDENCE_AT_HIGH_PROGRESS",
                "severity": "MEDIUM",
                "detail": (
                    f"{duplicate_flags} exact duplicate image submission(s) detected while project "
                    f"reports {reported}% progress."
                ),
            }
        )
        recommendations.append(
            "Verify fresh stage-wise site photographs against physical measurement books."
        )
    elif verified_count > 0 and len(usable_images) > 0:
        consistency = "CONSISTENT_WITH_REPORTED_PROGRESS"
        findings.append(
            {
                "code": "HUMAN_VERIFIED_VISUAL_EVIDENCE_PRESENT",
                "severity": "LOW",
                "detail": (
                    f"{verified_count} human-verified evidence item(s) and {len(usable_images)} "
                    f"usable image(s) support ongoing review at {reported}% reported progress."
                ),
            }
        )
        recommendations.append("Continue stage-wise photo documentation through project completion.")
    else:
        consistency = "REQUIRES_HUMAN_REVIEW"
        findings.append(
            {
                "code": "EVIDENCE_AWAITING_HUMAN_VERIFICATION",
                "severity": "MEDIUM",
                "detail": (
                    f"{len(usable_images)} usable analyzed image(s) exist, but none have completed "
                    "explicit human auditor sign-off."
                ),
            }
        )
        recommendations.append(
            "Complete human auditor review on pending evidence items to confirm visual alignment with reported milestones."
        )

    explanation = (
        f"Project {project.project_code} reports {reported}% progress (ProjectPulse: "
        f"{pulse.timeline_condition}) with {len(items)} active evidence item(s), "
        f"{len(analyzed_images)} analyzed image(s), and {verified_count} human-verified record(s). "
        f"Overall assessment: {consistency}."
    )

    return ProgressComparisonResponse(
        project_id=project.id,
        project_code=project.project_code,
        project_name=project.project_name,
        reported_progress=reported,
        pulse_timeline_condition=pulse.timeline_condition,
        total_active_evidence=len(items),
        verified_evidence_count=verified_count,
        analyzed_image_count=len(analyzed_images),
        consistency_status=consistency,
        reliability_note=(
            "Reliability depends on explicit human auditor review, image quality, and coverage "
            "across project stages."
        ),
        findings=findings,
        explanation=explanation,
        recommended_actions=recommendations,
        evidence_references=evidence_refs,
        analysis_disclaimer=PROGRESS_DISCLAIMER,
        evaluated_at=datetime.now(timezone.utc),
    )
