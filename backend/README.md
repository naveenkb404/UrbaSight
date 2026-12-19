# UrbaSight — Backend (Phases 2–10 — Release v1.0.0)

FastAPI + SQLAlchemy 2.0 + PostgreSQL 17.6 + PostGIS 3.7.0 + Alembic backend featuring Argon2id + JWT RBAC, Project Management APIs, all six independent analytical engines (**ProjectPulse AI**, **FairCost AI**, **GeoTemporal AI**, **VisionVerify AI**, **NetworkGuard AI**, **TerraVerify AI**), the **Risk Fusion Engine**, **ExplainAudit AI**, synthetic SIH demo seeding, and production-hardened configuration.

## Architecture Overview

```text
backend/
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── endpoints/
│   │       │   └── health.py    # /health and /health/db endpoints
│   │       └── router.py        # Versioned /api/v1 router
│   ├── core/
│   │   ├── config.py            # Environment-based Pydantic Settings & CORS
│   │   └── database.py          # SQLAlchemy 2.0 engine, Base, get_db(), check_db_connection()
│   ├── models/
│   │   └── project.py           # Foundational Project ORM model
│   ├── schemas/
│   │   └── health.py            # Pydantic response schemas
│   ├── services/                # Reserved for Phase 3+ business logic
│   ├── repositories/            # Reserved for Phase 3+ data access
│   └── main.py                  # FastAPI app factory, CORS, root & health routes
├── alembic/
│   ├── versions/
│   │   └── 0001_initial_projects_table.py
│   ├── env.py                   # Alembic environment wired to settings.DATABASE_URL
│   └── script.py.mako
├── tests/
│   ├── conftest.py
│   ├── test_health_and_app.py
│   └── test_database_and_alembic.py
├── .env.example
├── .gitignore
├── alembic.ini
└── requirements.txt
```

## Requirements

* **Python:** 3.11+ (verified on Python 3.14.3)
* **PostgreSQL:** 17+
* **PostGIS:** Required for future GeoTemporal AI spatial queries

## Dependency Installation

From the repository root:

```powershell
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
```

## PostgreSQL & PostGIS Setup

1. Ensure PostgreSQL is running (e.g., `postgresql-x64-17` on port `5432`).
2. Install **PostGIS** for your PostgreSQL version using **Application Stack Builder** (select your PostgreSQL instance -> *Spatial Extensions* -> *PostGIS*).
3. Create the application database and enable PostGIS:

```sql
CREATE DATABASE urbasight_db;
\c urbasight_db
CREATE EXTENSION IF NOT EXISTS postgis;
SELECT PostGIS_Full_Version();
```

## Environment Configuration

Copy `backend/.env.example` to `backend/.env` and set your PostgreSQL credentials:

```powershell
Copy-Item backend\.env.example backend\.env
```

Update `DATABASE_URL` in `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/urbasight_db
```

> **Note:** Never commit `backend/.env`. It is excluded via `.gitignore`.

## Database Migrations (Alembic)

Run from inside `backend/`:

```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
```

## Running the Backend

Run from inside `backend/`:

```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

* **Root Info:** `http://127.0.0.1:8000/`
* **Health Check:** `http://127.0.0.1:8000/health` (and `/api/v1/health`)
* **Database Health Check:** `http://127.0.0.1:8000/health/db` (and `/api/v1/health/db`)
* **Swagger UI (OpenAPI):** `http://127.0.0.1:8000/docs`
* **ReDoc:** `http://127.0.0.1:8000/redoc`

## Running Tests

From the repository root:

```powershell
backend\.venv\Scripts\pytest.exe backend\tests -v
```

## Phase 3 Authentication & RBAC

### Roles & Permission Matrix

| Functionality | Administrator (`admin`) | Government Official (`official`) | Public Citizen (`public`) |
|---|---|---|---|
| Admin Panel & User Management | Yes | No | No |
| Official Account Provisioning | Yes | No | No |
| Government Dashboard | Yes | Yes | No |
| Risk Investigation | Yes | Yes | No |
| Public Portal & Public Map | Yes | Yes | Yes |

### Registration & Bootstrap Strategy

* **Public Citizen (`public`):** Self-registers via `POST /api/v1/auth/register`. Role is strictly assigned server-side; requests attempting to pass `role` are rejected (`422`).
* **Government Official (`official`):** Cannot self-register. Must be provisioned by an authenticated Administrator via `POST /api/v1/auth/official-accounts`.
* **Administrator (`admin`):** Cannot self-register. Provision the initial Administrator via the controlled CLI command:

```powershell
cd backend
$env:ADMIN_BOOTSTRAP_PASSWORD="YourStrongAdminPassword123"
.\.venv\Scripts\python.exe -m app.cli bootstrap-admin --email admin@urbasight.gov.in --full-name "System Administrator"
```

### Auth Endpoints (`/api/v1/auth`)

* `POST /api/v1/auth/register` — Public citizen registration
* `POST /api/v1/auth/login` — Email/password login returning JWT bearer token
* `POST /api/v1/auth/logout` — Stateless JWT logout acknowledgement (client discards token)
* `GET /api/v1/auth/me` — Current authenticated user profile & server-verified role
* `POST /api/v1/auth/official-accounts` — Provision Government Official account (Admin only)
* `GET /api/v1/auth/users` — List user accounts (Admin only)
* `PATCH /api/v1/auth/users/{user_id}/status` — Activate/deactivate user account (Admin only)

### Security & Production Notes

* Passwords are hashed with **Argon2** (`argon2-cffi`) and never logged or returned.
* JWTs are signed using `JWT_SECRET_KEY` and `JWT_ALGORITHM` (`HS256` default) with `ACCESS_TOKEN_EXPIRE_MINUTES` expiration.
* The React frontend currently stores bearer tokens in `sessionStorage` for cross-origin local development (`localhost:5173` -> `127.0.0.1:8000`). For production deployment, migrate to `HttpOnly`, `Secure`, `SameSite` cookies, enforce HTTPS, add rate limiting on `/auth/login`, and implement token revocation/refresh rotation if long-lived sessions are required.

## Phase 4 Project Management APIs (`/api/v1/projects`)

### Endpoints

| Method & Path | Access | Description |
|---|---|---|
| `GET /api/v1/projects/public` | Public (Read-Only) | Paginated list of active public projects (`search`, `state`, `district`, `city`, `category`, `status`, `min_budget`, `max_budget`, `sort_by`, `sort_order`, `page`, `page_size`) |
| `GET /api/v1/projects/public/{project_id}` | Public (Read-Only) | Single active public project (`PublicProjectResponse`; omits internal metadata) |
| `GET /api/v1/projects` | Active Auth User | Paginated project list; `include_archived=true` permitted only for `admin` and `official` |
| `GET /api/v1/projects/{project_id}` | Active Auth User | Single project detail; archived records hidden from `public` citizens (`404`) |
| `POST /api/v1/projects` | `admin`, `official` | Create project (`201 Created`, duplicate `project_code` → `409 Conflict`) |
| `PATCH /api/v1/projects/{project_id}` | `admin`, `official` | Partial update on active projects (`official` restricted to own/unassigned records; `admin` unrestricted) |
| `DELETE /api/v1/projects/{project_id}` | `admin` only | Safe soft-archive (`is_archived=true`, `archived_at` timestamp; preserves audit history) |

### Schema & Migration (`0003_extend_projects_phase4`)

Migration `0003_extend_projects_phase4` extends `projects` with:
* `contractor_name` (`VARCHAR(255)`, nullable)
* `implementing_authority` (`VARCHAR(255)`, nullable)
* `is_archived` (`BOOLEAN`, default `false`, indexed)
* `archived_at` (`TIMESTAMPTZ`, nullable)
* `created_by_user_id` (`INTEGER`, FK → `users.id` `ON DELETE SET NULL`, indexed)
* WGS84 coordinate range constraints (`latitude ∈ [-90, 90]`, `longitude ∈ [-180, 180]`) for PostGIS compatibility.

Apply migrations from `backend/`:
```powershell
.\.venv\Scripts\alembic.exe upgrade head
```

## Phase 5 Analytical Engines

Both engines follow a deterministic-first pipeline (`Data Collection → Validation → Deterministic Calculations → Anomaly Detection → Risk Classification → Traceable Explanation → Recommendations`) with zero mandatory external LLM dependencies.

### ProjectPulse AI (`/api/v1/project-pulse`)
* `GET /api/v1/project-pulse/summary` (`admin`, `official`) — Portfolio progress & timeline overview across active projects.
* `GET /api/v1/project-pulse/projects/{project_id}` (`admin`, `official`) — Project-level schedule variance, deadline status, inactivity/stall detection, spend-vs-progress divergence, health score, and recommendations.
* `GET /api/v1/project-pulse/public/projects/{project_id}` (Public) — Public-safe progress summary (active projects only; omits internal audit references).
* Missing schedule dates produce `INSUFFICIENT_DATA` with `expected_progress: null` rather than fabricated estimates.

### FairCost AI (`/api/v1/fair-cost`)
* `GET /api/v1/fair-cost/summary` (`admin`, `official`) — Portfolio sanctioned vs expenditure totals, utilization, overrun counts, and project analyses.
* `GET /api/v1/fair-cost/projects/{project_id}` (`admin`, `official`) — Remaining budget, utilization %, budget variance, category peer benchmarking (`INSUFFICIENT_PEERS` when `< 2` active peers exist), risk classification, and audit recommendations.
* `GET /api/v1/fair-cost/public/projects/{project_id}` (Public) — Public-safe expenditure summary (active projects only).
* Cost anomalies are explicitly classified as audit signals (`MODERATE_VARIANCE`, `ELEVATED_RISK`, `HIGH_COST_ANOMALY`), never as proof of fraud.

## Phase 6 GeoTemporal AI (`/api/v1/geotemporal`)

Powered by PostgreSQL 17 + PostGIS 3.7.0 (`location_geom geography(Point, 4326)`, GiST index `ix_projects_location_geom`, and sync trigger `trg_projects_sync_location_geom` added in migration `0004_add_postgis_location_geom`).

* `GET /api/v1/geotemporal/public/distribution` (Public) — Active project distribution by state, district, and city (no internal findings).
* `GET /api/v1/geotemporal/summary` (`admin`, `official`) — Executive spatial + temporal overview.
* `GET /api/v1/geotemporal/distribution` (`admin`, `official`) — Distribution, coordinate completeness, and concentration findings.
* `GET /api/v1/geotemporal/clusters` (`admin`, `official`) — PostGIS `ST_DWithin`/`ST_Distance` WGS84 geodesic DBSCAN clustering & intra-cluster disparity detection.
* `GET /api/v1/geotemporal/spatial-risks` (`admin`, `official`) — District risk concentration aggregating ProjectPulse AI + FairCost AI.
* `GET /api/v1/geotemporal/temporal-trends` (`admin`, `official`) — Monthly/quarterly creation, start, completion, and delay trends.
* `GET /api/v1/geotemporal/regional-comparison` (`admin`, `official`) — Cross-district progress/utilization/delay correlation (explicitly distinguishing correlation from causation).
* `GET /api/v1/geotemporal/projects/{project_id}` (`admin`, `official`) — Project-level PostGIS proximity search, temporal overlap, and district context.

## Phase 7 VisionVerify AI & Evidence Management (`/api/v1/evidence`, `/api/v1/vision-verify`)

### Storage & Upload Security
* Uploaded files are validated by **magic-byte signature**, declared MIME type consistency, file-size limit (`MAX_EVIDENCE_UPLOAD_BYTES = 10 MB`), and Pillow image dimension bounds (`32×32` to `12000×12000` px).
* Supported formats: `image/jpeg`, `image/png`, `image/webp`, and `application/pdf`.
* Files are SHA-256 checksummed, assigned server-generated hex filenames (`^[a-f0-9]{32}\.(jpg|png|webp|pdf)$`), and saved in isolated server storage (`backend/storage/evidence`, excluded from Git and outside public frontend directories). Filesystem paths and internal storage names are never returned by API responses.
* File downloads (`GET /api/v1/evidence/{evidence_id}/file`) enforce RBAC, verify SHA-256 integrity, and return `X-Content-Type-Options: nosniff` + `Cache-Control: private, no-store`.

### Evidence & VisionVerify Endpoints
All Phase 7 endpoints require `admin` or `official` roles (Public Citizens receive `403`, anonymous requests receive `401`). Officials are restricted to projects they created or unassigned projects, and may only archive evidence they submitted.

* `POST /api/v1/evidence/projects/{project_id}/upload` — Validate and store evidence file (`201 Created`).
* `GET /api/v1/evidence/projects/{project_id}` — List active project evidence items (paginated).
* `GET /api/v1/evidence/{evidence_id}` — Evidence metadata detail.
* `GET /api/v1/evidence/{evidence_id}/file` — Secure authenticated file retrieval.
* `DELETE /api/v1/evidence/{evidence_id}` — Soft-archive evidence item (`admin` or submitting `official`).
* `POST /api/v1/evidence/{evidence_id}/review` — Record explicit human verification decision (`VERIFIED`, `REJECTED`, `NEEDS_FOLLOW_UP`) with mandatory rationale.
* `GET /api/v1/evidence/{evidence_id}/review-history` — Chronological human review audit trail.
* `POST /api/v1/vision-verify/evidence/{evidence_id}/analyze` — Execute deterministic VisionVerify pipeline (quality scoring, unverified EXIF extraction, modular classifier baseline, SHA-256 exact-duplicate & 64-bit dHash perceptual similarity checks, traceable findings).
* `GET /api/v1/vision-verify/evidence/{evidence_id}/analysis` — Retrieve latest VisionVerify analysis & findings.
* `GET /api/v1/vision-verify/projects/{project_id}/summary` — Project evidence overview and before/after dHash comparison.
* `GET /api/v1/vision-verify/projects/{project_id}/progress-comparison` — Integrate ProjectPulse AI timeline status with visual evidence (`CONSISTENT_WITH_REPORTED_PROGRESS`, `POTENTIAL_INCONSISTENCY`, `INSUFFICIENT_EVIDENCE`, `REQUIRES_HUMAN_REVIEW`).

### Analytical Safeguards
* Automated processing **never** sets `verification_status` to `VERIFIED`; explicit human review is mandatory.
* EXIF timestamps and GPS coordinates are labeled as unverified device metadata and stored separately from server `uploaded_at`.
* The modular `DeterministicBaselineClassifier` returns `INSUFFICIENT_CONFIDENCE` / `UNKNOWN` rather than fabricating classifications without a trained CV model.
* Visual similarity and duplicate indicators are audit triggers, never proof of fraud or misconduct.

## Phase 8 NetworkGuard AI & TerraVerify AI

Both engines operate independently (no cross-engine unified risk fusion in Phase 8), follow a deterministic-first methodology, and enforce server-side RBAC (`admin` full portfolio access; `official` scoped to own/unassigned projects; `public` citizens and anonymous callers denied `403`/`401` on all privileged endpoints).

### NetworkGuard AI (`/api/v1/network-guard`)
* **Derived Entity Network (PostgreSQL-backed):** Constructs `PROJECT`, `CONTRACTOR`, `IMPLEMENTING_AUTHORITY`, and `DISTRICT` nodes with `EXECUTES`, `IMPLEMENTS`, `LOCATED_IN`, `SHARES_CONTRACTOR`, `SHARES_AUTHORITY`, and PostGIS `GEOGRAPHICALLY_NEAR` relationships without a separate graph database.
* **Documented Anomaly Thresholds:**
  * `HIGH_CONTRACTOR_PROJECT_CONCENTRATION`: `>= 3` projects AND (`>= 40%` share with `>= 2` contractors OR statistical z-score `>= 1.5` across `>= 3` contractors).
  * `REPEATED_CONTRACTOR_AUTHORITY_ASSOCIATION`: `>= 3` shared projects representing `>= 50%` of either entity's projects.
  * `MULTI_DISTRICT_CONTRACTOR_CONCENTRATION`: `>= 3` distinct districts.
  * `FINANCIAL_ANOMALY_CLUSTER`: `>= 2` projects with FairCost `ELEVATED_RISK` / `HIGH_COST_ANOMALY`.
  * `DELAYED_PROJECT_NETWORK`: `>= 2` projects with ProjectPulse `DELAYED` / `SIGNIFICANTLY_DELAYED` / `OVERDUE` / `STALLED`.
  * `UNUSUAL_PROJECT_RELATIONSHIP_PATTERN`: two projects within `1000m` (PostGIS `ST_DWithin`) sharing both contractor and implementing authority.
* **Safeguards:** Explicitly tracks missing contractor/authority records (`INSUFFICIENT_NETWORK_DATA` / `PARTIAL_DATA`) without fabricating links. High participation or repeated relationships are never presented as proof of collusion or fraud.

### TerraVerify AI (`/api/v1/terra-verify`)
* **PostGIS Geographical Verification:** Checks WGS84 coordinate validity, Null Island `(0,0)` / broad regional envelope plausibility, near-duplicate locations (`<= 50m`), local concentration (`>= 3` projects within `250m`), and co-located district/state metadata conflicts.
* **Optional Modular Terrain & Boundary Provider (`terrain_provider.py`):** Defaults to `NullFallbackTerrainProvider` returning `INSUFFICIENT_TERRAIN_DATA` and `INSUFFICIENT_BOUNDARY_DATA` cleanly (never fabricating elevation, slope, or district boundary polygons). Runtime provider exceptions fall back safely (`PROVIDER_ERROR`).
* **Data Provenance Registry (`terrain_data_sources` table, migration `0006_phase8_indexes_sources`):** Persists external dataset provenance alongside active provider metadata.
* **Public Separation:** Only `GET /api/v1/terra-verify/public/location-summary` is public, exposing aggregate coordinate completeness and dataset availability with zero contractor names or internal investigation findings.

## Phase 9 Risk Fusion Engine & ExplainAudit AI

### Risk Fusion Engine (`/api/v1/risk-fusion`)
* **Signal Normalization (`risk_signal_normalizer.py`):** Consumes live outputs from all six engines (`PROJECT_PULSE`, `FAIR_COST`, `GEO_TEMPORAL`, `VISION_VERIFY`, `NETWORK_GUARD`, `TERRA_VERIFY`), preserves original identifiers and explanations, distinguishes `VERIFIED_EVIDENCE` / `ANALYTICAL_OBSERVATION` / `UNVERIFIED_OBSERVATION` / `INSUFFICIENT_INFORMATION`, and keeps missing engine confidence as `null` rather than inventing scores.
* **Duplicate Exclusion & Cross-Engine Correlation:** Automatically excludes overlapping signals derived from identical underlying project fields (e.g., `PROGRESS_SPEND_DIVERGENCE` vs `HIGH_UTILIZATION_LOW_PROGRESS`, GeoTemporal proximity vs TerraVerify near-duplicate location) from double-counting while detecting genuine cross-engine correlations (`FINANCIAL_PROGRESS_CORRELATION`, `EVIDENCE_PROGRESS_CORRELATION`, `NETWORK_FINANCIAL_CORRELATION`, `GEOGRAPHICAL_NETWORK_CORRELATION`).
* **Six-Dimension Configurable Scoring (`risk_fusion_config.py`, `rf-v1.0`):**
  * `PROJECT_EXECUTION` (20%), `FINANCIAL` (25%), `GEOGRAPHICAL` (10%), `EVIDENCE_VERIFICATION` (15%), `NETWORK_RELATIONSHIPS` (15%), `DATA_RELIABILITY` (15%).
  * Thresholds: `INSUFFICIENT_DATA` (`coverage < 35%` or `< 2` available dimensions), `LOW` (`0–29.99`), `MODERATE` (`30–54.99`), `HIGH` (`55–74.99`), `CRITICAL` (`75–100`).
  * Missing dimensions are never scored as zero risk; partial-coverage renormalization is explicitly disclosed. Confidence (`LOW < 45`, `MODERATE 45–74.99`, `HIGH >= 75`) is calculated separately from risk severity.
* **Immutable Versioned Persistence (Migration `0007_risk_fusion_explain_audit`):** Stores snapshots in `risk_assessments`, `risk_assessment_signals`, and `risk_signal_correlations`. `POST /refresh` increments `version_number` and preserves all prior snapshots for historical diffing.

### ExplainAudit AI (`/api/v1/explain-audit`)
* **Deterministic Structured Explanations (`DETERMINISTIC_TEMPLATE_V1`):** Explains why a project received its classification, main dimension contributions, supporting evidence references, uncertain/unverified indicators, and genuinely missing information — with zero mandatory external LLM dependency.
* **Signal-Linked Recommendations (`investigation_recommendation_service.py`):** Every prioritized audit recommendation cites exact `source_engines` and `linked_signal_ids`.
* **Investigation Timeline & Human Review Workflow (`audit_reviews`):** Separates `AUTOMATED_ANALYTICS` events (assessment creation, classification changes, newly detected/resolved indicators) from `HUMAN_REVIEWER` decisions (`PENDING_REVIEW`, `UNDER_INVESTIGATION`, `ADDITIONAL_INFORMATION_REQUIRED`, `REVIEWED`, `CLOSED`). Requires mandatory rationale (`>= 10` chars), records reviewer identity/role/timestamp, enforces RBAC, and **never** modifies automated risk scores.

## Phase 10 Production Hardening & SIH Demo CLI

* **Security Middleware (`app/main.py`) & Production Validation (`app/core/config.py`):** Adds standard HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`), sliding-window auth rate limiting (`POST /api/v1/auth/login` & `/register`), automatic `/docs` disable in production, and fail-fast checks rejecting weak/placeholder `JWT_SECRET_KEY`, `DEBUG=true`, missing `DATABASE_URL`, or wildcard `*` `CORS_ORIGINS` when `ENVIRONMENT=production`.
* **Idempotent SIH Demo Seeder (`app/demo_seed.py`):**
  * `python -m app.cli seed-demo --confirm-demo` — Seeds 12 clearly labeled synthetic `SIH-DEMO-*` scenarios (refuses execution when `ENVIRONMENT=production`).
  * `python -m app.cli clean-demo --confirm-demo` — Removes only `SIH-DEMO-*` records and synthetic demo PNG files, preserving real projects and the permanent Administrator account.
* **Operational Guides:** See [`../SIH_DEMO_GUIDE.md`](../SIH_DEMO_GUIDE.md), [`../DEPLOYMENT.md`](../DEPLOYMENT.md), [`../BACKUP_AND_RECOVERY.md`](../BACKUP_AND_RECOVERY.md), and [`../SECURITY.md`](../SECURITY.md).
