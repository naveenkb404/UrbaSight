# UrbaSight — Frontend Cleanup Audit

**Branch:** `chore/urbasight-staging-preparation` (branched from `feature/urbasight-product-redesign` @ `e792eae1edaa180929134b6d25572c5d81275693`)  
**Audit Method:** Full static import/export/dynamic-import/CSS/asset reference graph from `index.html` → `src/main.jsx` → `src/App.jsx` → `src/routes/AppRouter.jsx`, plus repository-wide string search across `src/`, `public/`, `index.html`, `vite.config.js`, `Dockerfile.frontend`, `nginx.conf`, `.oxlintrc.json`, and `package.json`.  
**Total Frontend Files Audited:** **115 files** (`108` files under `src/`, `2` files under `public/`, plus `index.html`, `vite.config.js`, `.oxlintrc.json`, `package.json`, `Dockerfile.frontend`/`nginx.conf`).

---

## 1. Summary of Classification Outcomes

| Classification | Count | Action Taken |
|---|---|---|
| Confirmed obsolete (code / CSS) | 5 | **Deleted** |
| Unused asset (Vite starter relics) | 5 | **Deleted** |
| Unused npm dependency | 1 (`lucide-react`) | **Uninstalled cleanly** |
| Active compatibility component (preserved per policy) | 15 | **Preserved** |
| Shared design-system token module | 1 (`src/design-system/tokens.js`) | **Preserved** |
| Active redesigned UI, layouts, pages, API clients, context, routing, CSS | 87 | **Preserved** |

---

## 2. Confirmed Obsolete Files & Unused Assets (Deleted — 10 Files, 110,159 Bytes)

| File Path | Size | Current Purpose | Reason Considered Obsolete | Reference Analysis | Evidence Supporting Deletion | Final Action | Risk Assessment |
|---|---:|---|---|---|---|---|---|
| `src/App.css` | 2,891 B | Original Vite starter demo CSS (`.counter`, `#next-steps`, `#docs`, `.ticks`) | Replaced by `src/index.css` and `src/design-system/*.css` | `0` CSS `@import` or JS/JSX references anywhere in repo | `src/main.jsx` imports only `index.css` + `design-system/{tokens,components,public}.css` | **Deleted** | **None** |
| `src/assets/hero.png` | 13,057 B | Vite 8 scaffold template hero graphic | Never used by UrbaSight | `0` references in `src/`, `index.html`, CSS, or Docker/Nginx | Static graph + repo-wide search returned `[]` | **Deleted** | **None** |
| `src/assets/react.svg` | 4,126 B | Vite + React starter template logo | Never used by UrbaSight | `0` references anywhere in repo | Static graph + repo-wide search returned `[]` | **Deleted** | **None** |
| `src/assets/vite.svg` | 8,709 B | Vite starter template logo | Never used by UrbaSight | `0` references anywhere in repo | Static graph + repo-wide search returned `[]` | **Deleted** | **None** |
| `public/favicon.svg` | 6,368 B | Vite default purple lightning-bolt favicon | `index.html` defines UrbaSight's custom inline SVG `data:image/svg+xml` favicon | `0` references in `index.html`, `src/`, `nginx.conf`, or `Dockerfile.frontend` (which does not copy `public/`) | Repo-wide search returned `[]` | **Deleted** | **None** |
| `public/icons.svg` | 4,300 B | Vite starter social sprite (`bluesky-icon`, `discord-icon`, `github-icon`, `x-icon`) | Never used by UrbaSight | `0` references anywhere in repo | Repo-wide search returned `[]` | **Deleted** | **None** |
| `src/components/AuthModal.jsx` | 7,833 B | Legacy Phase 3–4 modal authentication dialog | Replaced in Stages B–C by dedicated Civic Light auth routes (`/login`, `/register`, `/official/login`, `/official/mfa/*`) | `0` incoming imports across `src/` and `AppRouter.jsx` | Only self-reference in its own file; unreachable from `src/main.jsx` | **Deleted** | **Low** (fully superseded) |
| `src/components/LandingHero.jsx` | 12,405 B | Legacy Phase 1 dark-theme landing hero | Replaced in Stage B by `src/pages/public/LandingPage.jsx` | `0` incoming imports across `src/` and `AppRouter.jsx` | Unreachable from `src/main.jsx`; `AppRouter.jsx` mounts `LandingPage` on `/` | **Deleted** | **Low** (fully superseded) |
| `src/components/OnboardingModal.jsx` | 34,822 B | Legacy Phase 1 audience/location onboarding wizard modal | Replaced in Stages B–C by anonymous discovery, Citizen Locality Preferences (`/citizen/profile`), and Officer Application (`/official/apply`) | `0` incoming imports across `src/` and `AppRouter.jsx` | Unreachable from `src/main.jsx` | **Deleted** | **Low** (fully superseded) |
| `src/components/PublicPortalView.jsx` | 15,648 B | Legacy Phase 1–4 dark-theme public portal | Replaced in Stage B by `ProjectsDiscoveryPage.jsx`, `PublicProjectDetailPage.jsx`, and `PublicMapPage.jsx` | `0` incoming imports across `src/` and `AppRouter.jsx` | Unreachable from `src/main.jsx`; `/projects` & `/projects/:projectId` use Stage B Civic Light pages | **Deleted** | **Low** (fully superseded) |

---

## 3. Dependency Audit (`package.json`)

| Package | Section | Reference Analysis | Final Action | Risk |
|---|---|---|---|---|
| `lucide-react` (`^1.48.0`) | `dependencies` | `0` imports across all `.js`/`.jsx`/`.css`/`.html`/config files (UrbaSight uses zero-dependency custom SVG icon set `src/components/Icons.jsx`, imported by 71 files) | **Uninstalled** (`npm uninstall lucide-react`) | **None** (verified via `oxlint` + `vite build`) |
| `react` (`^19.2.8`) | `dependencies` | Core UI runtime (imported across all components/pages) | **Preserved** | — |
| `react-dom` (`^19.2.8`) | `dependencies` | React DOM root renderer (`src/main.jsx`) | **Preserved** | — |
| `react-router-dom` (`^7.18.8`) | `dependencies` | Application router, guards, layouts, navigation | **Preserved** | — |
| `vite`, `@vitejs/plugin-react`, `oxlint` | `devDependencies` | Active build and lint toolchain | **Preserved** | — |
| `@types/react`, `@types/react-dom` | `devDependencies` | Editor JSX typing support (no runtime bundle impact) | **Preserved** | — |

---

## 4. Active Compatibility Components & Preserved Legacy Modules (NOT Deleted)

| File(s) | Classification | Reference Analysis | Rationale for Preservation |
|---|---|---|---|
| `src/layouts/GovernmentCompatShell.jsx` | **Active compatibility component** | Lazy-loaded by `src/routes/AppRouter.jsx` line 234 for `/admin/projects` (`activeView="admin_panel"`), linked from `AdminLayout.jsx` (`Projects Registry`) | Actively serves Admin Project Registry compatibility route; explicitly protected by cleanup rules. |
| `src/components/AdminPanelView.jsx`, `src/components/Navbar.jsx` | **Active compatibility component** | Imported directly by `GovernmentCompatShell.jsx` and rendered on `/admin/projects` | Required for `/admin/projects` runtime functionality. |
| `src/components/DashboardView.jsx`, `EvidenceWorkflowView.jsx`, `ExplainAuditView.jsx`, `FairCostView.jsx`, `GeoTemporalView.jsx`, `ProjectIntelligenceView.jsx`, `ProjectMapView.jsx`, `ProjectPulseView.jsx`, `RiskInvestigationView.jsx`, `NetworkGuardPanel.jsx`, `TerraVerifyPanel.jsx`, `src/data/mockData.js` | **Active compatibility component** (lazy-imported by `GovernmentCompatShell.jsx`) | Referenced by `GovernmentCompatShell.jsx` switch statement (`renderInnerView`) | Preserved intentionally to avoid unnecessary refactoring of the compatibility shell and to honor Section 2.4 preservation rules. Note: Because these are lazy-loaded, they add **0 bytes** to the initial Civic Light entry bundle (`dist/assets/index-*.js`). |
| `src/index.css` | **Active stylesheet** | Imported by `src/main.jsx` line 3 | Provides global `* { box-sizing: border-box }` reset plus styling for the `/admin/projects` compatibility shell. |
| `src/design-system/tokens.js` | **Shared design-system token module** | Programmatic JS mirror of `src/design-system/tokens.css` (Stage A) | Preserved per Section 2.4 ("Do not remove: Shared design-system components"). |

---

## 5. Active Redesigned Frontend Modules (All Preserved & Verified Reachable)

- **Entry & Routing (4):** `src/main.jsx`, `src/App.jsx`, `src/routes/AppRouter.jsx`, `src/routes/RouteGuards.jsx`
- **Context & Utilities (3):** `src/context/AuthContext.jsx`, `src/context/useAuth.js`, `src/utils/formatters.js`
- **API Clients (9):** `src/api/{admin,analytics,auth,citizen,evidence,http,officer,projects,riskFusion}Client.js`
- **Design System Styles & Primitives (14):** `src/design-system/{tokens,components,public}.css`, `src/components/Icons.jsx`, `src/components/ui/{Badge,Button,Card,Feedback,FormControls,Layout,Overlay,Table,Tabs,index}.js(x)`
- **Shared & Portal Components (10):** `src/components/admin/{ConfirmActionDialog,DocumentPreviewDrawer,StepUpModal}.jsx`, `src/components/government/{GovernmentPrimitives.jsx,govHelpers.js}`, `src/components/intelligence/{DataVisualizations,IntelligenceProvenance}.jsx`, `src/components/public/PublicProjectCard.jsx`, `src/components/shared/NotificationBellDrawer.jsx`
- **Redesigned Layouts (4):** `src/layouts/{Public,Citizen,Admin,Government}Layout.jsx`
- **Redesigned Pages (40):**
  - Public (6): `LandingPage`, `ProjectsDiscoveryPage`, `PublicProjectDetailPage`, `PublicMapPage`, `LoginPage`, `RegisterPage`
  - Officer Verification & MFA (5): `OfficerApplyPage`, `OfficerLoginPage`, `OfficerStatusPage`, `OfficerMfaSetupPage`, `OfficerMfaVerifyPage`
  - Citizen Workspace (4): `CitizenDashboardPage`, `CitizenSavedPage`, `CitizenAlertsPage`, `CitizenProfilePage`
  - Administrator Workspace (10): `AdminOverviewPage`, `AdminApplicationsPage`, `AdminApplicationDetailPage`, `AdminUsersPage`, `AdminUserDetailPage`, `AdminInvitationsPage`, `AdminInvitationCreatePage`, `AcceptAdminInvitePage`, `AdminAuditLogsPage`, `AdminSessionsPage`
  - Government Operations & 8 Intelligence Engines (14): `GovDashboardPage`, `GovProjectsPage`, `GovProjectDetailPage`, `GovProjectPulsePage`, `GovFairCostPage`, `GovGeoTemporalPage`, `GovEvidencePage`, `GovNetworkGuardPage`, `GovTerraVerifyPage`, `GovRiskFusionPage`, `GovExplainAuditPage`, `GovMapPage`, `GovProfilePage`, `GovSecurityPage`
  - Fallback (1): `NotFoundPage`
