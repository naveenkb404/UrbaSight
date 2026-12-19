# UrbaSight — Intelligence Provenance Architecture (Stage F)

## Objective
Ensure every analytical finding, score, explanation, recommendation, and human decision displayed across UrbaSight clearly discloses **where it originated**, **what version/timestamp produced it**, **what supporting data backs it**, and **whether it is an automated signal or an authoritative human decision**.

## Epistemic Classification Model
Implemented in `src/components/intelligence/IntelligenceProvenance.jsx` (`FindingSourceBadge`):

| Category Key | Displayed Label | Usage |
|---|---|---|
| `RECORDED_FACT` | Recorded Fact | Sanctioned budget, expenditure, uploaded file checksums, project dates |
| `AUTOMATED_SIGNAL` | Automated Statistical Signal | ProjectPulse delays, FairCost ratios, GeoTemporal clusters, NetworkGuard links, TerraVerify checks, Risk Fusion (`rf-v1.0`) scores |
| `AI_EXPLANATION` | Deterministic Explanation | ExplainAudit structured `why_flagged_summary` (`DETERMINISTIC_TEMPLATE_V1`) |
| `INVESTIGATION_RECOMMENDATION` | Investigation Recommendation | Prioritized follow-up steps generated from findings |
| `HUMAN_REVIEWED` | Human-Reviewed Finding | Authoritative officer evidence verification (`VERIFIED`/`REJECTED`/`NEEDS_FOLLOW_UP`) and `AuditReview` decisions |
| `ADMIN_DECISION` | Confirmed Administrative Decision | Administrator officer verification approvals/suspensions and account governance |

## Reusable Provenance Components
- **`FindingSourceBadge`** — Epistemic classification badge with optional engine suffix.
- **`AssessmentMetadata`** — Renders `Source Engine`, `Assessment Ref` (e.g., `RFA-795-V1-...`), `Version` (e.g., `rf-v1.0 · v1`), `Evaluated` timestamp, and `Project Ref`. Displays `Not Available` or `Not Yet Assessed` whenever the backend omits a field; never invents metadata.
- **`EvidenceReferenceList`** — Renders real backend `data_references` / `supporting_data_references` key-value provenance tags.
- **`HumanReviewStatus`** — Separates human officer audit review status from automated risk scores.
- **`ConfidenceIndicator`** — Accessible progress bar (`role="progressbar"`) + numeric confidence score + engine data coverage disclosure.
- **`DataAvailabilityNotice`** — Explicitly differentiates `Insufficient Data`, `Partial Dimension Coverage`, and `External Provider Unavailable` from `Low Risk` or `Failed Check`.

## Preservation Guarantee
- Risk Fusion `rf-v1.0` scoring weights, thresholds, 6 dimensions, correlation logic, and confidence formulas in `backend/app/core/risk_fusion_config.py` and `risk_fusion_service.py` remain **100% unmodified**.
- Status: **Implemented and automated-tested / browser-tested**.
