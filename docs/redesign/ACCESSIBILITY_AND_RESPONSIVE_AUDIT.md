# UrbaSight — Accessibility & Responsive Audit (Stage F)

## Accessibility Improvements Implemented
- **Keyboard Skip Links (`#main-content`)**: Added `.us-skip-link` and `<main id="main-content" tabIndex={-1}>` across all four layouts (`PublicLayout`, `CitizenLayout`, `AdminLayout`, `GovernmentLayout`).
- **Focus Indicators**: Enforced `:focus-visible` `2px solid #0D9488` outlines across interactive controls in `.us-theme-light`.
- **Reduced Motion**: Added `@media (prefers-reduced-motion: reduce)` rule in `src/design-system/public.css`.
- **Accessible Charts & Maps**: All new visualizations (`FinancialComparisonBar`, `ProgressVarianceBar`, `RiskDimensionChart`, `TemporalActivityChart`) include `role="img"` / `role="progressbar"` with descriptive `aria-label` textual equivalents, zero-based axes, explicit units (`₹ Lakhs`, `%`, `projects`), and accessible companion tables.
- **Status Labels Beyond Color**: All risk, timeline, cost, review, and provenance badges pair visual color with explicit text labels.
- **Responsive Citizen Navigation**: Added collapsible sidebar (`<=1024px`) and off-canvas `Citizen Menu` drawer to `CitizenLayout.jsx`.

## Multi-Viewport Live Chrome Verification Matrix
Tested via Chrome DevTools emulation (`deviceScaleFactor=1`):

| Device Category | Viewport | Routes Tested in Chrome | Status |
|---|---|---|---|
| Small mobile | `320 × 720` | `/`, `/gov/projects/974`, `/citizen` | **PASS** on `/` and `/gov/projects/974`; `/citizen` clipped slightly on initial test — fixed unwrapped alert rows, `minmax(0, 1fr)` single-column tracks, `clamp()` heading, and `max-width: 100vw` (`CitizenDashboardPage.jsx` + `public.css`; post-fix re-capture deferred to Stage G) |
| Standard mobile | `390 × 844` | `/`, `/citizen`, `/gov/dashboard`, `/gov/projects/*`, `/admin/overview` | **PASS** (0 horizontal clipping, mobile drawers verified) |
| Large mobile | `430 × 932` | `/` | **PASS** |
| Tablet | `768 × 1024` | `/`, `/gov/projects/974` | **PASS** |
| Laptop | `1366 × 768` | `/` | **PASS** |
| Desktop | `1440 × 900` | `/`, `/projects`, `/projects/974`, `/citizen`, `/gov/dashboard`, `/gov/projects/974`, `/gov/risk`, `/gov/audit/974`, `/gov/geotemporal` | **PASS** (0 unexpected console errors) |
| Large desktop | `1920 × 1080` | `/gov/projects/974` | **PASS** |

## Honest Note on Unverified Combinations
- Admin routes (`/admin/overview`, `/admin/applications`) were verified at `1440×900` and `390×844` in Stage D; they were not re-screenshotted across all 7 Stage F viewports.
- Direct JS `scrollWidth` readout inside Chrome remained blocked by local MCP `evaluate_script` policy; responsive layout was verified via rendered viewport/full-page screenshots.
