# UrbaSight — Stage A Complete Repository Audit

* **Branch:** `feature/urbasight-product-redesign` (branched from verified baseline `main` `0837e8707656fc2850570d17ebde0345b025fdcf`)
* **Scope:** Full inspection of frontend (`src/`), backend (`backend/`), styling, tests, and build pipeline prior to UI/product redesign.

---

## 1. Existing Frontend Architecture

### 1.1 Routes & Navigation
* Currently uses client-side state switching (`activeView` in `src/App.jsx`) with **no URL router** (`react-router-dom` is not installed).
* **12 active views:** `hero`, `public_portal`, `map`, `dashboard`, `intelligence`, `risk`, `geotemporal`, `faircost`, `projectpulse`, `explainaudit`, `workflow`, `admin_panel`.
* Role-gated view sets in `src/App.jsx`:
  * `PUBLIC_VIEWS`: `hero`, `public_portal`, `map`
  * `OFFICIAL_VIEWS`: `PUBLIC_VIEWS` + `dashboard`, `intelligence`, `risk`, `geotemporal`, `faircost`, `projectpulse`, `explainaudit`, `workflow`
  * `ADMIN_VIEWS`: `OFFICIAL_VIEWS` + `admin_panel`
* Top navigation (`src/components/Navbar.jsx`) switches menu items based on `userState.audience` (`public`, `official`, `admin`) synchronized from backend `/api/v1/auth/me`.

### 1.2 React Component Inventory & Redesign Disposition
| Component | Current Role | API Integration | Stage B–E Disposition |
|---|---|---|---|
| `src/App.jsx` | Root state, auth hydration, lazy view switcher | `authClient`, `projectsClient` | **Refactor** — adopt URL routing + Civic Light shell |
| `src/components/Navbar.jsx` | Top header + audience-aware nav + location pill | None (props) | **Replace** — role-specific `Header` / `Sidebar` layouts |
| `src/components/LandingHero.jsx` | Dark cinematic entry hub | None (props) | **Replace** — editorial Civic Light public landing page |
| `src/components/PublicPortalView.jsx` | Citizen project list & location tiers | `projectsList` via `App` | **Refactor** — Civic Light public discovery + citizen saved/alerts |
| `src/components/ProjectMapView.jsx` | Interactive GIS command map | `analyticsClient` (GeoTemporal + TerraVerify) | **Refactor** — light civic map shell + split public/gov overlays |
| `src/components/DashboardView.jsx` | Executive Risk Fusion portfolio overview | `riskFusionClient` | **Refactor** — light architectural KPI cards + priority table |
| `src/components/ProjectIntelligenceView.jsx` | Project dossier + 6-dimension Risk Fusion + engine cards | `evidenceClient`, `analyticsClient`, `riskFusionClient` | **Refactor** — tabbed Civic Light project dossier |
| `src/components/RiskInvestigationView.jsx` | Risk console + cross-engine correlations + `NetworkGuardPanel` | `riskFusionClient`, `analyticsClient` | **Refactor** — light investigation workspace |
| `src/components/NetworkGuardPanel.jsx` | Interactive SVG entity graph, contractors, authorities, findings | `analyticsClient` | **Reuse & Restyle** — switch colors to `US_COLORS` tokens |
| `src/components/GeoTemporalView.jsx` | PostGIS proximity, clusters, risks, trends + `TerraVerifyPanel` | `analyticsClient` | **Reuse & Restyle** — use `Tabs`, `Card`, `DataTable` primitives |
| `src/components/TerraVerifyPanel.jsx` | Location consistency, anomalies, terrain & provenance | `analyticsClient` | **Reuse & Restyle** — preserve all logic, apply Civic Light tokens |
| `src/components/FairCostView.jsx` | FairCost AI expenditure & peer variance | `analyticsClient` | **Reuse & Restyle** — preserve logic, restyle to Civic Light |
| `src/components/ProjectPulseView.jsx` | ProjectPulse AI schedule & delay intelligence | `analyticsClient` | **Reuse & Restyle** — preserve logic, restyle to Civic Light |
| `src/components/EvidenceWorkflowView.jsx` | Upload, VisionVerify inspection, blob preview, human review | `evidenceClient` | **Reuse & Restyle** — preserve upload/review flow, light UI |
| `src/components/ExplainAuditView.jsx` | ExplainAudit dossier, timeline, controlled human review | `riskFusionClient` | **Reuse & Restyle** — clean editorial audit report layout |
| `src/components/AdminPanelView.jsx` | Project creation, user list, official provisioning | `projectsClient`, `authClient` | **Refactor** — dedicated Admin Console (approvals, invites, users, projects) |
| `src/components/AuthModal.jsx` | Login & citizen registration modal | `authClient` | **Replace** — dedicated `/login`, `/register`, `/officer/apply`, MFA flows |
| `src/components/OnboardingModal.jsx` | 5-step audience & locality modal | Local state | **Refactor** — optional Citizen locality preference flow |
| `src/components/Icons.jsx` | Lightweight inline SVG icon library (zero runtime bloat) | N/A | **Reuse** — expand with `lucide-react` where needed |

### 1.3 Application State & API Clients
* **State:** Centralized in `src/App.jsx` (`authState`, `userState`, `projectsList`, `selectedProject`, `activeView`). Token persisted in `sessionStorage` (`urbasight_access_token`).
* **5 Modular API Clients (100% Reusable):**
  1. `src/api/authClient.js` (`/api/v1/auth/*`)
  2. `src/api/projectsClient.js` (`/api/v1/projects/*` + `mapApiProjectToUi`)
  3. `src/api/analyticsClient.js` (`/api/v1/project-pulse/*`, `/fair-cost/*`, `/geotemporal/*`, `/network-guard/*`, `/terra-verify/*`)
  4. `src/api/evidenceClient.js` (`/api/v1/evidence/*`, `/vision-verify/*`, authenticated blob previews)
  5. `src/api/riskFusionClient.js` (`/api/v1/risk-fusion/*`, `/explain-audit/*`)

### 1.4 CSS & Build Architecture
* `src/index.css`: 2,150-line dark glassmorphic stylesheet (`#050b14` space background, neon cyan/teal accents).
* `src/App.css`: 184 lines of unused Vite boilerplate (not imported in `src/main.jsx`; candidate for removal in Stage B).
* `src/design-system/` (added in Stage A): Strictly scoped `--us-*` tokens and `.us-*` Civic Light primitives coexisting safely with `src/index.css`.
* Build & Lint: React `19.2.8`, Vite `8.3.0`, `lucide-react` `1.48.0`, `oxlint` `1.81.0`. Code-split build produces `282.29 kB` entry JS (`87.49 kB` gzip) with zero lint warnings/errors.

---

## 2. Existing Backend Architecture (Preserved Unchanged in Stage A)

* **Framework & DB:** FastAPI + SQLAlchemy 2.0 + Psycopg 3 + Alembic (`0001`–`0007`, head `0007_risk_fusion_explain_audit`) on PostgreSQL 17.6 + PostGIS 3.7.0 (`urbasight_db`, port `5432`).
* **Security & RBAC:** Argon2id password hashing, HS256 JWT (`PyJWT`), DB-authoritative `get_current_user` / `require_active_user` / `require_role`, HTTP security headers, auth rate limiter, and production fail-fast config validation.
* **8 Preserved Intelligence Engines & Scoring:**
  1. ProjectPulse AI (`project_pulse_service.py`)
  2. FairCost AI (`fair_cost_service.py`)
  3. GeoTemporal AI (`geotemporal_service.py`, PostGIS `ST_DWithin`/`ST_Distance`)
  4. VisionVerify AI (`vision_verify_service.py`, `image_analysis_service.py`, `LocalEvidenceStorage`)
  5. NetworkGuard AI (`network_guard_service.py`)
  6. TerraVerify AI (`terra_verify_service.py`, `terrain_provider.py`)
  7. Risk Fusion Engine (`risk_fusion_service.py`, `risk_fusion_config.py` `rf-v1.0` — preserved unchanged)
  8. ExplainAudit AI (`explain_audit_service.py`, `investigation_recommendation_service.py`)
* **Test Baseline:** 48/48 automated Pytest tests passing against live PostgreSQL 17.6 + PostGIS 3.7.0.
