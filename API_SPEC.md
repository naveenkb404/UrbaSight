# UrbaSight — API Specification (Phases 2–6)

Base URL (local development): `http://127.0.0.1:8000`
API Prefix: `/api/v1`

---

## 1. Health Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/` | Public | Application metadata (`application`, `status`, `version`) |
| `GET` | `/health` | Public | Application liveness status |
| `GET` | `/health/db` | Public | Live PostgreSQL `SELECT 1` connectivity check (`200` healthy / `503` unavailable) |

---

## 2. Authentication & RBAC (`/api/v1/auth`, `/api/v1/access`)

| Method | Path | Auth / Role | Description |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Public | Register a `public` Citizen account (`role` enforced server-side; extra fields rejected `422`) |
| `POST` | `/api/v1/auth/login` | Public | Authenticate via email + Argon2id password; returns bearer JWT |
| `POST` | `/api/v1/auth/logout` | Active User | Stateless JWT logout acknowledgement |
| `GET` | `/api/v1/auth/me` | Active User | Current authenticated user profile and DB-verified role |
| `POST` | `/api/v1/auth/official-accounts` | `admin` | Provision a Government Official (`official`) account |
| `GET` | `/api/v1/auth/users` | `admin` | List registered accounts |
| `PATCH` | `/api/v1/auth/users/{user_id}/status` | `admin` | Activate/deactivate or verify an account |

---

## 3. Project Management (`/api/v1/projects`)

| Method | Path | Auth / Role | Notes |
|---|---|---|---|
| `GET` | `/api/v1/projects/public` | Public | Active projects only; returns `PublicProjectListResponse` (omits `created_by_user_id`, `is_archived`, `archived_at`, `contractor_name`) |
| `GET` | `/api/v1/projects/public/{project_id}` | Public | Single active project (`PublicProjectResponse`, `404` if archived/missing) |
| `GET` | `/api/v1/projects` | Active User | Search, filter, sort, paginate. `admin`/`official` receive `ProjectListResponse` (optional `include_archived=true`); `public` Citizens receive `PublicProjectListResponse` (active only, internal fields stripped) |
| `GET` | `/api/v1/projects/{project_id}` | Active User | `admin`/`official` receive `ProjectResponse`; `public` Citizens receive `PublicProjectResponse` (`404` on archived) |
| `POST` | `/api/v1/projects` | `admin`, `official` | Create project (`201`, duplicate `project_code` → `409`) |
| `PATCH` | `/api/v1/projects/{project_id}` | `admin`, `official` | Partial update (`official` limited to own/unassigned active projects; archived → `400`) |
| `DELETE` | `/api/v1/projects/{project_id}` | `admin` | Safe soft-archive (`is_archived=true`, `archived_at` set) |

---

## 4. ProjectPulse AI (`/api/v1/project-pulse`)

| Method | Path | Auth / Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/project-pulse/summary` | `admin`, `official` | Portfolio timeline/progress summary (`search`, `state`, `district`, `category`, `as_of_date`) |
| `GET` | `/api/v1/project-pulse/projects/{project_id}` | `admin`, `official` | Detailed deterministic progress & schedule risk analysis |
| `GET` | `/api/v1/project-pulse/public/projects/{project_id}` | Public | Public-safe progress summary (active projects only; omits internal audit references & recommendations) |

### Example `GET /api/v1/project-pulse/projects/{project_id}` Response
```json
{
  "project_id": 1,
  "project_code": "P-1024",
  "project_name": "MPLADS School Block A",
  "project_category": "Education",
  "project_status": "In Progress",
  "district": "Coimbatore",
  "state": "Tamil Nadu",
  "reported_progress": "40.00",
  "expected_progress": "100.00",
  "progress_gap": "-60.00",
  "start_date": "2025-01-01",
  "expected_completion_date": "2026-06-01",
  "days_remaining": -200,
  "days_since_last_update": 0,
  "budget_utilization_pct": "125.00",
  "timeline_condition": "OVERDUE",
  "health_indicator": "CRITICAL",
  "health_score": 10,
  "risk_severity": "CRITICAL",
  "risk_indicators": [
    {
      "code": "DEADLINE_EXCEEDED",
      "title": "Expected Completion Deadline Exceeded",
      "severity": "CRITICAL",
      "metric": "+200 days overdue",
      "detail": "Project is 200 day(s) past expected completion date (2026-06-01) at 40.00% progress."
    }
  ],
  "explanation": "...",
  "recommended_actions": ["..."],
  "data_references": {"project_id": 1, "project_code": "P-1024"},
  "analysis_disclaimer": "ProjectPulse indicators are deterministic monitoring signals intended for human review and verification, not proof of wrongdoing."
}
```

---

## 5. FairCost AI (`/api/v1/fair-cost`)

| Method | Path | Auth / Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/fair-cost/summary` | `admin`, `official` | Portfolio budget utilization & overrun summary (`search`, `state`, `district`, `category`) |
| `GET` | `/api/v1/fair-cost/projects/{project_id}` | `admin`, `official` | Detailed expenditure utilization, variance, peer category benchmark, and audit recommendations |
| `GET` | `/api/v1/fair-cost/public/projects/{project_id}` | Public | Public-safe expenditure summary (active projects only) |

### Example `GET /api/v1/fair-cost/projects/{project_id}` Response
```json
{
  "project_id": 1,
  "project_code": "P-1024",
  "project_name": "MPLADS School Block A",
  "project_category": "Education",
  "project_status": "In Progress",
  "district": "Coimbatore",
  "state": "Tamil Nadu",
  "sanctioned_amount": "50.00",
  "expenditure_amount": "62.50",
  "remaining_budget": "-12.50",
  "expenditure_utilization_pct": "125.00",
  "budget_variance": "12.50",
  "budget_variance_pct": "25.00",
  "reported_progress": "40.00",
  "category_benchmark": {
    "category": "Education",
    "peer_comparison_status": "AVAILABLE",
    "peer_count": 2,
    "category_mean_sanctioned": "49.00",
    "category_median_sanctioned": "49.00",
    "category_mean_utilization_pct": "87.50",
    "allocation_variance_vs_median_pct": "2.04"
  },
  "risk_classification": "HIGH_COST_ANOMALY",
  "risk_indicators": [
    {
      "code": "COST_OVERRUN",
      "title": "Expenditure Exceeds Sanctioned Budget",
      "severity": "CRITICAL",
      "metric": "+25.00% (+₹12.50L)",
      "detail": "Recorded expenditure (₹62.50 Lakhs) exceeds sanctioned budget (₹50.00 Lakhs) by ₹12.50 Lakhs (+25.00%)."
    }
  ],
  "explanation": "...",
  "recommended_actions": ["..."],
  "supporting_data_references": {"project_id": 1, "peer_count": 2},
  "analysis_disclaimer": "FairCost indicators are deterministic financial and statistical signals intended for human audit examination, not proof of fraud or wrongdoing."
}
```

---

## 6. GeoTemporal AI (`/api/v1/geotemporal`)

| Method | Path | Auth / Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/geotemporal/public/distribution` | Public | Active project counts by state/district/city and WGS84 coordinate coverage (no internal findings) |
| `GET` | `/api/v1/geotemporal/summary` | `admin`, `official` | Combined distribution, cluster, risk-region, and temporal overview |
| `GET` | `/api/v1/geotemporal/distribution` | `admin`, `official` | Detailed geographic distribution and coordinate completeness findings |
| `GET` | `/api/v1/geotemporal/clusters` | `admin`, `official` | PostGIS WGS84 geodesic DBSCAN clustering (`eps_meters`, `min_points`) and isolated projects |
| `GET` | `/api/v1/geotemporal/spatial-risks` | `admin`, `official` | District-level aggregation of ProjectPulse AI + FairCost AI risk signals |
| `GET` | `/api/v1/geotemporal/temporal-trends` | `admin`, `official` | Monthly or quarterly (`granularity=monthly\|quarterly`) lifecycle and delay trends |
| `GET` | `/api/v1/geotemporal/regional-comparison` | `admin`, `official` | Cross-district progress, utilization, delay, and overrun comparison (correlation ≠ causation) |
| `GET` | `/api/v1/geotemporal/projects/{project_id}` | `admin`, `official` | Project-level PostGIS `ST_DWithin`/`ST_Distance` proximity neighbors, temporal gap, and district benchmarks |

---

## 7. Evidence Management (`/api/v1/evidence`)

All endpoints require authenticated `admin` or `official` roles (`401` anonymous, `403` Public Citizen). Officials may only access evidence on projects they created or unassigned projects. Internal storage paths and server filenames are never exposed.

| Method | Path | Auth / Role | Description |
|---|---|---|---|
| `POST` | `/api/v1/evidence/projects/{project_id}/upload` | `admin`, `official` | Multipart file upload (`file`, `evidence_type`, optional `title`, `notes`). Validates magic bytes, MIME consistency, dimensions (`32..12000px`), and size (`<=10MB`). Returns `201 Created` with `EvidenceItemResponse`. |
| `GET` | `/api/v1/evidence/projects/{project_id}` | `admin`, `official` | Paginated list of active evidence items for a project (`page`, `page_size`). |
| `GET` | `/api/v1/evidence/{evidence_id}` | `admin`, `official` | Single active evidence metadata record (`EvidenceItemResponse`). |
| `GET` | `/api/v1/evidence/{evidence_id}/file` | `admin`, `official` | Checksum-verified binary file download (`X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`). |
| `DELETE` | `/api/v1/evidence/{evidence_id}` | `admin` or submitter | Soft-archive evidence item (`is_archived=true`, preserves audit trail). |
| `POST` | `/api/v1/evidence/{evidence_id}/review` | `admin`, `official` | Record explicit human decision (`decision`: `VERIFIED \| REJECTED \| NEEDS_FOLLOW_UP`, `review_notes`: 5–2000 chars). Returns `201 Created`. |
| `GET` | `/api/v1/evidence/{evidence_id}/review-history` | `admin`, `official` | Ordered list of human verification decisions for an evidence item. |

---

## 8. VisionVerify AI (`/api/v1/vision-verify`)

All endpoints require authenticated `admin` or `official` roles (`401` anonymous, `403` Public Citizen). Automated analysis never auto-verifies evidence.

| Method | Path | Auth / Role | Description |
|---|---|---|---|
| `POST` | `/api/v1/vision-verify/evidence/{evidence_id}/analyze` | `admin`, `official` | Run deterministic VisionVerify pipeline: quality (`GOOD`, `ACCEPTABLE`, `LOW_QUALITY`, `UNUSABLE`, `NOT_APPLICABLE`), unverified EXIF extraction, modular classifier baseline (`INSUFFICIENT_CONFIDENCE` / `UNKNOWN`), SHA-256 exact duplicate + 64-bit dHash similarity checks, traceable findings. |
| `GET` | `/api/v1/vision-verify/evidence/{evidence_id}/analysis` | `admin`, `official` | Retrieve latest persisted `EvidenceAnalysisResponse` and findings (`404` if not yet analyzed). |
| `GET` | `/api/v1/vision-verify/projects/{project_id}/summary` | `admin`, `official` | Project-level evidence counts, quality/duplicate flags, and before/after dHash visual change comparison (`ProjectVisionSummaryResponse`). |
| `GET` | `/api/v1/vision-verify/projects/{project_id}/progress-comparison` | `admin`, `official` | Compare ProjectPulse reported progress against visual evidence (`CONSISTENT_WITH_REPORTED_PROGRESS`, `POTENTIAL_INCONSISTENCY`, `INSUFFICIENT_EVIDENCE`, `REQUIRES_HUMAN_REVIEW`). |

---

## 9. NetworkGuard AI (`/api/v1/network-guard`)

All endpoints require authenticated `admin` or `official` roles (`401` anonymous, `403` Public Citizen). Officials are scoped to projects they created or unassigned projects. Findings are deterministic indicators, never proof of collusion or fraud.

| Method | Path | Auth / Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/network-guard/summary` | `admin`, `official` | Portfolio network counts, entity completeness, top contractors/authorities, recent findings, and documented thresholds |
| `GET` | `/api/v1/network-guard/network` | `admin`, `official` | Full relationship graph (`PROJECT`, `CONTRACTOR`, `IMPLEMENTING_AUTHORITY`, `DISTRICT` nodes and typed edges) |
| `GET` | `/api/v1/network-guard/contractors` | `admin`, `official` | Paginated contractor concentration, multi-district footprint, delay, and cost-signal counts (`search`, `min_projects`, `page`, `page_size`) |
| `GET` | `/api/v1/network-guard/contractors/{contractor_id}` | `admin`, `official` | Single contractor project breakdown, authority associations, and traceable findings |
| `GET` | `/api/v1/network-guard/authorities` | `admin`, `official` | Paginated implementing authority distribution, budget, completion, and top contractor associations |
| `GET` | `/api/v1/network-guard/relationships` | `admin`, `official` | Paginated typed relationships (`EXECUTES`, `IMPLEMENTS`, `LOCATED_IN`, `SHARES_CONTRACTOR`, `SHARES_AUTHORITY`, `GEOGRAPHICALLY_NEAR`) |
| `GET` | `/api/v1/network-guard/findings` | `admin`, `official` | Paginated NetworkGuard findings filterable by `severity` and `finding_type` |
| `GET` | `/api/v1/network-guard/projects/{project_id}` | `admin`, `official` | Project-level shared contractor, shared authority, and nearby PostGIS relationship neighborhood |

---

## 10. TerraVerify AI (`/api/v1/terra-verify`)

Privileged endpoints require authenticated `admin` or `official` roles (`401` anonymous, `403` Public Citizen). Preliminary terrain indicators never constitute engineering certification.

| Method | Path | Auth / Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/terra-verify/public/location-summary` | Public | Aggregate active-project WGS84 coverage and dataset availability status (no contractor names or internal findings) |
| `GET` | `/api/v1/terra-verify/summary` | `admin`, `official` | Portfolio coordinate coverage, near-duplicate & concentration counts, terrain/boundary availability, and recent findings |
| `GET` | `/api/v1/terra-verify/projects/{project_id}` | `admin`, `official` | Project-level location consistency, nearby PostGIS matches, terrain assessment, findings, and dataset provenance |
| `GET` | `/api/v1/terra-verify/location-consistency` | `admin`, `official` | Paginated coordinate validity, plausibility, and boundary check results (`status_filter`, `page`, `page_size`) |
| `GET` | `/api/v1/terra-verify/geographic-anomalies` | `admin`, `official` | Paginated spatial/location anomaly findings (excluding `INSUFFICIENT_GEOGRAPHICAL_DATA` notices) |
| `GET` | `/api/v1/terra-verify/terrain-analysis` | `admin`, `official` | Paginated elevation/slope metrics and category-specific preliminary suitability indicators |
| `GET` | `/api/v1/terra-verify/findings` | `admin`, `official` | Paginated list of all TerraVerify findings including insufficient-data notices |
| `GET` | `/api/v1/terra-verify/data-sources` | `admin`, `official` | Active terrain/boundary provider provenance, PostgreSQL `terrain_data_sources` registry, and PostGIS engine version |

---

## 11. Risk Fusion Engine (`/api/v1/risk-fusion`)

All endpoints require authenticated `admin` or `official` roles (`401` anonymous, `403` Public Citizen). Officials are scoped to own/unassigned projects. Scores and classifications prioritize human audit review and never assert fraud or guilt.

| Method | Path | Auth / Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/risk-fusion/summary` | `admin`, `official` | Portfolio risk classification distribution, assessed vs `INSUFFICIENT_DATA` counts, average confidence/coverage, 6-dimension averages, and priority queue |
| `GET` | `/api/v1/risk-fusion/portfolio` | `admin`, `official` | Paginated portfolio risk list filterable by `classification` (`page`, `page_size`) |
| `GET` | `/api/v1/risk-fusion/projects/{project_id}` | `admin`, `official` | Latest persisted `RiskAssessmentResponse` for a project (computes and persists v1 if none exists) |
| `POST` | `/api/v1/risk-fusion/projects/{project_id}/refresh` | `admin`, `official` | Re-run all six engines and persist a new immutable versioned snapshot (`v(n+1)`) |
| `GET` | `/api/v1/risk-fusion/projects/{project_id}/history` | `admin`, `official` | Versioned historical Risk Fusion snapshots for a project |
| `GET` | `/api/v1/risk-fusion/dimensions` | `admin`, `official` | Documented six-dimension configuration (`rf-v1.0`), weights, classification thresholds, and confidence thresholds |
| `GET` | `/api/v1/risk-fusion/correlations` | `admin`, `official` | Paginated cross-engine correlated finding groups across authorized projects |

---

## 12. ExplainAudit AI (`/api/v1/explain-audit`)

All endpoints require authenticated `admin` or `official` roles (`401` anonymous, `403` Public Citizen). Human audit reviews are stored independently of automated risk assessments.

| Method | Path | Auth / Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/explain-audit/projects/{project_id}` | `admin`, `official` | Complete ExplainAudit dossier (latest assessment, structured explanation, recommendations, timeline, latest human review) |
| `GET` | `/api/v1/explain-audit/projects/{project_id}/explanation` | `admin`, `official` | Structured explanation (`why_flagged_summary`, dimension weights/contributions, supporting evidence, missing/uncertain items) |
| `GET` | `/api/v1/explain-audit/projects/{project_id}/recommendations` | `admin`, `official` | Deterministic prioritized investigation recommendations tied to actual `source_engines` and `linked_signal_ids` |
| `GET` | `/api/v1/explain-audit/projects/{project_id}/timeline` | `admin`, `official` | Chronological investigation timeline separating `AUTOMATED_ANALYTICS` from `HUMAN_REVIEWER` events (`AVAILABLE` or `INSUFFICIENT_HISTORY`) |
| `GET` | `/api/v1/explain-audit/projects/{project_id}/reviews` | `admin`, `official` | List human investigation reviews for a project |
| `POST` | `/api/v1/explain-audit/projects/{project_id}/reviews` | `admin`, `official` | Create controlled human review (`review_status`, mandatory `rationale >= 10` chars, optional notes/flagged findings/requested docs) (`201 Created`) |
| `PATCH` | `/api/v1/explain-audit/reviews/{review_id}` | `admin` or original reviewer | Update human review status/rationale/notes while preserving audit metadata |
