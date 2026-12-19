# UrbaSight — System Architecture (Phases 1–9)

## 1. High-Level Overview

UrbaSight is a layered full-stack platform separating public transparency views from role-protected administrative, analytical, and audit explainability workflows:

```text
React 19 + Vite Frontend (src/)
   ├── Auth & RBAC UI (AuthModal, Navbar, App route guards)
   ├── Project Management UI (AdminPanelView, PublicPortalView)
   ├── Six Analytical Engine UIs (ProjectPulse, FairCost, GeoTemporal, VisionVerify, NetworkGuard, TerraVerify)
   └── Phase 9 Risk Fusion & ExplainAudit UI (DashboardView, ProjectIntelligenceView, RiskInvestigationView, ExplainAuditView)
           │  HTTPS/HTTP JSON + Multipart + Bearer JWT
           ▼
FastAPI Backend (backend/app/)
   ├── API Layer (api/v1/endpoints/: health, auth, access, projects, 6 engines, risk_fusion, explain_audit)
   ├── Core Config, Security, RBAC & Storage (config, database, security, deps, storage, risk_fusion_config)
   ├── Service Layer (6 engines + risk_signal_normalizer, risk_fusion_service, explain_audit_service, investigation_recommendation_service)
   ├── Repository Layer (user, project, evidence, geotemporal, network_guard, terra_verify, risk_fusion, explain_audit)
   └── ORM Models & Migrations (alembic/: 0001–0007)
           │  SQLAlchemy 2.0 + Psycopg 3                 │ Isolated File Storage
           ▼                                             ▼
PostgreSQL 17.6 + PostGIS 3.7.0 (urbasight_db)    backend/storage/evidence/
```

---

## 2. Role & Data Isolation Architecture

* **Backend-Enforced RBAC:** Every protected request resolves the user from PostgreSQL (`get_current_user` → `require_active_user` → `require_role`) and checks `user.role` and `user.is_active` against the database.
* **Citizen / Public Field Scoping:**
  * Authenticated Public Citizens calling `/api/v1/projects` or `/api/v1/projects/{id}` receive `PublicProjectResponse` (internal fields such as `created_by_user_id`, `is_archived`, `archived_at`, and `contractor_name` are stripped, and archived projects are excluded).
  * Privileged analytical endpoints (`/api/v1/project-pulse/summary`, `/api/v1/project-pulse/projects/{id}`, `/api/v1/fair-cost/summary`, `/api/v1/fair-cost/projects/{id}`) require `admin` or `official`.
  * Public analytical endpoints (`/public/projects/{id}`) expose only public transparency metrics for active projects.

---

## 3. Phase 5 Deterministic-First Analytical Methodology

Both **ProjectPulse AI** and **FairCost AI** operate deterministically on persisted PostgreSQL records with no mandatory external LLM calls:

1. **Data Collection:** Read target `Project` (and active same-category peer `Project` records for FairCost) from PostgreSQL.
2. **Validation:** Detect missing timeline dates (`start_date`, `expected_completion_date`) or zero sanctioned budgets (`sanctioned_amount == 0`). Never fabricate missing dates, expected progress, or synthetic regional benchmarks (`INSUFFICIENT_DATA` / `INSUFFICIENT_PEERS`).
3. **Deterministic Calculations:** Exact `Decimal` (`ROUND_HALF_UP`) budget utilization, remaining budget, variance, linear schedule elapsed ratio, and days remaining.
4. **Anomaly Detection:** Rule-based, traceable indicators (`DEADLINE_EXCEEDED`, `PROGRESS_BEHIND_SCHEDULE`, `PROGRESS_STALLED_INACTIVE`, `PROGRESS_SPEND_DIVERGENCE`, `COST_OVERRUN`, `HIGH_UTILIZATION_LOW_PROGRESS`, `UNUSUAL_CATEGORY_ALLOCATION`, etc.).
5. **Risk Classification:** Deterministic mapping to objective severity/classification levels (never asserting fraud).
6. **Explanation & Recommendations:** Human-readable narrative citing exact metrics, paired with actionable audit follow-ups and explicit non-accusatory disclaimers.

---

## 4. Phase 6 GeoTemporal & PostGIS Architecture

* **PostGIS Column & Trigger (`0004_add_postgis_location_geom`):** `projects.location_geom` (`geography(Point, 4326)`) is automatically synchronized from `(longitude, latitude)` on every `INSERT`/`UPDATE` via `trg_projects_sync_location_geom` and indexed with GiST (`ix_projects_location_geom`). Rows with `NULL` coordinates retain `location_geom = NULL` safely.
* **Geodesic Spatial Analytics:** Parameterized PostGIS `ST_DWithin` and `ST_Distance` queries compute exact WGS84 spheroid distances in meters for project proximity and geodesic DBSCAN clustering.
* **Combined Risk & Temporal Layers:** Aggregates ProjectPulse AI and FairCost AI outputs by district and builds monthly/quarterly lifecycle trends without fabricating historical progress snapshots or treating correlation as causation.

---

## 5. Phase 7 VisionVerify AI & Evidence Processing Architecture

* **Isolated Storage Abstraction (`core/storage.py`):** `LocalEvidenceStorage` enforces strict hex-UUID filenames (`^[a-f0-9]{32}\.(jpg|png|webp|pdf)$`), resolves paths safely inside `backend/storage/evidence/` (outside frontend static directories), and is designed behind an `EvidenceStorageBackend` Protocol for future object storage migration.
* **Deterministic 10-Stage VisionVerify Pipeline (`vision_verify_service.py` & `image_analysis_service.py`):**
  1. Upload & magic-byte validation (`JPEG`, `PNG`, `WEBP`, `PDF`) + SHA-256 checksum.
  2. Pillow dimension, blur (Laplacian edge variance), brightness, and contrast scoring (`GOOD`, `ACCEPTABLE`, `LOW_QUALITY`, `UNUSABLE`).
  3. Unverified EXIF metadata extraction (camera make/model, raw capture timestamp, GPS coordinates — explicitly separated from server `uploaded_at` and labeled unverified).
  4. Modular `VisionClassifierProvider` interface with `DeterministicBaselineClassifier` returning `INSUFFICIENT_CONFIDENCE` / `UNKNOWN` rather than fabricated labels.
  5. Exact SHA-256 duplicate lookup + 64-bit dHash perceptual similarity & before/after change analysis.
  6. Traceable `EvidenceFinding` generation and ProjectPulse progress-consistency comparison.
  7. Mandatory human auditor review (`EvidenceReview`) — automated pipelines never mark evidence `VERIFIED`.

---

## 6. Phase 8 Independent NetworkGuard AI & TerraVerify AI Architecture

* **Strict Engine Independence:** NetworkGuard AI and TerraVerify AI remain completely independent analytical modules (no cross-engine unified risk fusion score).
* **NetworkGuard AI (`network_guard_service.py`):** Derives entity nodes (`PROJECT`, `CONTRACTOR`, `IMPLEMENTING_AUTHORITY`, `DISTRICT`) and relationships (`EXECUTES`, `IMPLEMENTS`, `LOCATED_IN`, `SHARES_CONTRACTOR`, `SHARES_AUTHORITY`, PostGIS `GEOGRAPHICALLY_NEAR`) live from PostgreSQL `projects` (accelerated by `ix_projects_contractor_name` and `ix_projects_implementing_authority`). Computes concentration, repeated pairs, multi-district reach, delay networks, and financial anomaly clusters with full methodology transparency and non-accusatory disclaimers.
* **TerraVerify AI (`terra_verify_service.py` & `terrain_provider.py`):** Reuses PostGIS WGS84 `location_geom` for duplicate/near-duplicate and concentration detection while isolating optional external DEM and authoritative boundary datasets behind `TerrainDataProvider`. Defaults safely to `NullFallbackTerrainProvider` (`INSUFFICIENT_TERRAIN_DATA` / `INSUFFICIENT_BOUNDARY_DATA`) and wraps provider calls with deterministic error fallback (`PROVIDER_ERROR`).

---

## 7. Phase 9 Risk Fusion Engine & ExplainAudit AI Architecture

* **Unified Signal Normalization & Deduplication (`risk_signal_normalizer.py`):** Consumes all six independent engines without duplicating their internal logic, classifies evidence quality (`VERIFIED_EVIDENCE`, `ANALYTICAL_OBSERVATION`, `UNVERIFIED_OBSERVATION`, `INSUFFICIENT_INFORMATION`), excludes overlapping observations from double-counting, and builds traceable cross-engine correlation groups.
* **Configurable Six-Dimension Fusion (`risk_fusion_config.py` + `risk_fusion_service.py`):** Separates Risk Score (`0..100` or `null`), Confidence Score (`0..100`), Data Coverage (`%`), and Evidence Verification (`%`). Persists immutable versioned snapshots (`risk_assessments`, `risk_assessment_signals`, `risk_signal_correlations`) in PostgreSQL.
* **ExplainAudit AI (`explain_audit_service.py` + `investigation_recommendation_service.py`):** Generates deterministic structured explanations, finding-linked investigation recommendations, chronological timelines separating automated analytics from human reviews, and controlled human review records (`audit_reviews`) that never silently mutate automated scores.

---

## 8. Database Schema Status

* **Alembic Head:** `0007_risk_fusion_explain_audit` (see [`DATABASE_SCHEMA.md`](DATABASE_SCHEMA.md)).
* **Tables:** `users`, `projects`, `project_evidence`, `evidence_analyses`, `evidence_findings`, `evidence_reviews`, `terrain_data_sources`, `risk_assessments`, `risk_assessment_signals`, `risk_signal_correlations`, `audit_reviews`, `alembic_version`, `spatial_ref_sys` (PostGIS 3.7.0 enabled).
