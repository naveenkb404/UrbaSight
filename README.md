# UrbaSight — Public Project Intelligence Platform

UrbaSight is a React + Vite frontend application for multi-audience public infrastructure monitoring, risk intelligence, and audit governance.

## Current Phase

**Phase 10 — Integration, Testing, Deployment & SIH Demo Readiness (COMPLETE — v1.0.0)**

All 10 phases of the UrbaSight roadmap are implemented and verified:

* **Frontend (`frontend/`):** React 19 + Vite 8 + React Router with route-level `React.lazy` code splitting and zero-dependency SVG icons (`oxlint` 0 warnings/0 errors) integrated with all `/api/v1/*` APIs.
* **Backend (`backend/`):** FastAPI + SQLAlchemy 2.0 + Psycopg 3 + PostgreSQL 17.6 + PostGIS 3.7.0 + Alembic (`0007_risk_fusion_explain_audit`) unifying **ProjectPulse AI**, **FairCost AI**, **GeoTemporal AI**, **VisionVerify AI**, **NetworkGuard AI**, **TerraVerify AI**, **Risk Fusion Engine**, and **ExplainAudit AI** behind server-enforced RBAC, security headers, auth rate limiting, and production fail-fast configuration validation.
* **Operational & SIH Guides:**
  * [`SIH_DEMO_GUIDE.md`](SIH_DEMO_GUIDE.md) — 12 synthetic demo scenarios, `seed-demo`/`clean-demo` CLI, and 14-step presentation script
  * [`DEPLOYMENT.md`](DEPLOYMENT.md) — Provider-neutral Docker/Compose architecture, environment reference, and readiness table
  * [`BACKUP_AND_RECOVERY.md`](BACKUP_AND_RECOVERY.md) — PostgreSQL 17 + PostGIS `pg_dump`/`pg_restore` guide
  * [`SECURITY.md`](SECURITY.md) — Auth, RBAC matrix, upload security, and token storage guidance
  * [`API_SPEC.md`](API_SPEC.md), [`SYSTEM_ARCHITECTURE.md`](SYSTEM_ARCHITECTURE.md), [`DATABASE_SCHEMA.md`](DATABASE_SCHEMA.md), and [`backend/README.md`](backend/README.md)

## Audience Modes

1. **Government Official (`official`):** Full intelligence and audit suite including Overview, Executive Dashboard, Project Dossiers, Risk Investigation, GeoTemporal AI, FairCost AI, ProjectPulse AI, ExplainAudit Ledger, Geospatial Command Map, and Evidence & Inspection Workflow.
2. **Administrator (`admin`):** Admin Project Control Panel (`AdminPanelView`) for registering new municipal projects (synchronized across the application state), plus Project Dossiers, Project Map, and Executive Intel.
3. **Public Citizen (`public`):** Public Transparency Portal (`PublicPortalView`) with geographic tier filtering (`Near You`, `City`, `District`, `State`), search, and Public Map View.

## Tech Stack

* **Framework:** React 19 (`react`, `react-dom`)
* **Build Tool:** Vite 8
* **Icons:** `lucide-react`
* **Linter:** `oxlint`

## Project Structure

```text
src/
├── App.jsx                          # Root layout, audience state, shared projectsList, view router
├── main.jsx                         # React entry point
├── index.css / App.css              # Design system & layout styles
├── api/
│   ├── authClient.js                # Auth & user session requests
│   ├── projectsClient.js            # Persistent project CRUD requests
│   ├── analyticsClient.js           # ProjectPulse, FairCost, GeoTemporal, NetworkGuard & TerraVerify API client
│   ├── evidenceClient.js            # Evidence upload, authenticated blob preview, VisionVerify & review client
│   └── riskFusionClient.js          # Risk Fusion Engine & ExplainAudit AI API client
├── data/
│   └── mockData.js                  # Mock projects, locations, metrics, and workflow steps
└── components/
    ├── Navbar.jsx                   # Role-aware top navigation & location selector
    ├── OnboardingModal.jsx          # Multi-step audience & location onboarding wizard
    ├── LandingHero.jsx              # Overview & audience entry hub
    ├── DashboardView.jsx            # Executive portfolio dashboard
    ├── AdminPanelView.jsx           # Admin project registration & management
    ├── PublicPortalView.jsx         # Citizen-facing project transparency portal
    ├── ProjectIntelligenceView.jsx  # Detailed project dossier view
    ├── RiskInvestigationView.jsx    # Risk investigation console & NetworkGuard AI panel
    ├── NetworkGuardPanel.jsx        # Interactive SVG relationship graph, contractor/authority & anomaly analytics
    ├── TerraVerifyPanel.jsx         # PostGIS location consistency, spatial anomalies & terrain provenance panel
    ├── GeoTemporalView.jsx          # Spatial proximity, clustering, temporal trends & TerraVerify tab
    ├── FairCostView.jsx             # Parametric cost benchmark analysis
    ├── ProjectPulseView.jsx         # S-curve schedule & delay forecasting
    ├── ExplainAuditView.jsx         # Explainable AI audit certificate ledger
    ├── ProjectMapView.jsx           # Geospatial project command map
    ├── EvidenceWorkflowView.jsx     # Evidence & field inspection workflow
    └── Icons.jsx                    # Re-exported lucide-react icons
```

## Getting Started

```bash
cd frontend
npm install
npm run dev
```

## Available Scripts (from `frontend/`)

* `npm run dev` — Start the Vite development server (`http://localhost:5173`)
* `npm run build` — Build production bundle to `frontend/dist/`
* `npm run lint` — Run `oxlint` across `frontend/src/`
* `npm run preview` — Preview the production build locally
