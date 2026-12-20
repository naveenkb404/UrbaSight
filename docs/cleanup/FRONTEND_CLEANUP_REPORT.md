# UrbaSight — Frontend Cleanup Report

**Branch:** `chore/urbasight-staging-preparation`  
**Starting Baseline:** `feature/urbasight-product-redesign` @ `e792eae1edaa180929134b6d25572c5d81275693`  
**Audit Reference:** [`FRONTEND_CLEANUP_AUDIT.md`](./FRONTEND_CLEANUP_AUDIT.md)

---

## 1. Execution Summary

- **Files Audited:** `115` frontend files (`108` under `src/`, `2` under `public/`, `5` root build/lint/container config files).
- **Confirmed Obsolete Files Deleted:** **`10` files** (`110,159 bytes` removed) — `5` unused Vite starter template assets/CSS files, `4` superseded legacy UI components (`AuthModal.jsx`, `LandingHero.jsx`, `OnboardingModal.jsx`, `PublicPortalView.jsx`), and `1` unused starter stylesheet (`src/App.css`).
- **Unused Dependencies Removed:** **`1` package** (`lucide-react` removed from `package.json` and `package-lock.json`; UrbaSight uses its own zero-dependency `src/components/Icons.jsx`).
- **Active Compatibility & Intelligence Modules Preserved:** `100%` preserved — `/admin/projects` (`GovernmentCompatShell` + `AdminPanelView`), all `4` Civic Light workspaces, all `8` intelligence engines, authentication/MFA, notifications, provenance, and data visualizations remain intact.

---

## 2. Frontend Architecture Quality Review

### Component & State Hygiene
- **Zero lint warnings or errors:** `oxlint` passed on all `97` remaining JS/JSX files across `104` rules (`react/rules-of-hooks`, `react/only-export-components`, unused imports/vars, unreachable code).
- **Clear separation of concerns:** API calls are encapsulated in `src/api/*Client.js` over a single centralized `src/api/httpClient.js` (handling `credentials: 'include'`, CSRF `X-CSRF-Token` header injection, and `VITE_API_BASE_URL`). Auth/session/watchlist state is centralized in `src/context/AuthContext.jsx`.
- **Maintainability observation (documented, not refactored out of scope):** `GovernmentCompatShell.jsx` lazy-imports 9 superseded dark-mode views alongside the actively used `AdminPanelView.jsx`. Because they are lazy-loaded, they add `0 B` to the main entry bundle; they are intentionally preserved for compatibility and can be retired in a future dedicated deprecation release once `/admin/projects` is migrated to a native Civic Light registry page.

### Routing Integrity
All intended routes in `src/routes/AppRouter.jsx` remain intact and lazy-loaded with `Suspense`:
- **Public (6):** `/`, `/projects`, `/projects/:projectId`, `/map`, `/login`, `/register`
- **Officer Verification & MFA (5):** `/official/apply`, `/official/login`, `/official/status`, `/official/mfa/setup`, `/official/mfa/verify`
- **Admin Invitation Acceptance (1):** `/admin/accept-invite/:token`
- **Citizen Workspace (4):** `/citizen`, `/citizen/saved`, `/citizen/alerts`, `/citizen/profile`
- **Administrator Workspace (10 + 1 compat):** `/admin` (redirect), `/admin/overview`, `/admin/applications`, `/admin/applications/:applicationId`, `/admin/users`, `/admin/users/:userId`, `/admin/invitations`, `/admin/invitations/create`, `/admin/audit-logs`, `/admin/sessions`, `/admin/projects`
- **Government Operations & Intelligence (17):** `/gov` (redirect), `/gov/dashboard`, `/gov/projects`, `/gov/projects/:projectId`, `/gov/projectpulse`, `/gov/faircost`, `/gov/geotemporal`, `/gov/evidence`, `/gov/networkguard`, `/gov/terraverify`, `/gov/risk`, `/gov/audit`, `/gov/audit/:projectId`, `/gov/map`, `/gov/investigations` (redirect), `/gov/reviews` (redirect), `/gov/profile`, `/gov/security`
- **Fallback (1):** `*` → `NotFoundPage`

### Styling & Performance
- **Stylesheets:** `src/design-system/{tokens,components,public}.css` cleanly scope Civic Light tokens to `.us-theme-light`, preserving focus-visible outlines, skip links, `prefers-reduced-motion`, and `320px–1920px` responsive rules.
- **Bundle Size & Code Splitting:** `vite build` transforms `120` modules in `314ms` with full route-level code splitting (`index-*.js` entry bundle `337.95 kB` / `100.51 kB` gzip; consolidated CSS `60.48 kB` / `11.51 kB` gzip). No oversized unused runtime libraries remain after removing `lucide-react`.

---

## 3. Post-Cleanup Build & Lint Verification

- **`npm run lint` (`oxlint`):** `Found 0 warnings and 0 errors` (`97` files, `104` rules, `157ms`).
- **`npm run build` (`vite build`):** `✓ 120 modules transformed`, `✓ built in 314ms`.
- **Browser QA & Backend Regression:** Verified post-cleanup across all 7 viewports (`320×720`–`1920×1080`) and full backend pytest suite (`64 passed, 0 failed`).
