# UrbaSight — Cross-Portal Integration & Unified Notifications (Stage F)

## Portal Boundaries Preserved
All four experiences share the Civic Light visual language (`#F8FAFC`, `#FFFFFF`, Civic Teal `#0D9488`, Deep Teal `#0F766E`, Soft Mint `#ECFDF5`) while keeping distinct navigation and strict server-side RBAC:

1. **Public Experience (`PublicLayout`)**: `/`, `/projects`, `/projects/:projectId`, `/map`, `/login`, `/register`, `/official/*`, `/admin/accept-invite/:token`.
2. **Citizen Workspace (`CitizenLayout`)**: `/citizen`, `/citizen/saved`, `/citizen/alerts`, `/citizen/profile`. Upgraded in Stage F with responsive mobile off-canvas drawer (`Citizen Menu`), collapsible sidebar (`<=1024px`), skip link, and `NotificationBellDrawer` (`portal="citizen"`).
3. **Administrator Workspace (`AdminLayout`)**: `/admin/overview`, `/admin/applications`, `/admin/users`, `/admin/invitations`, `/admin/audit-logs`, `/admin/sessions`, plus legacy `/admin/projects`. Upgraded with skip link and `NotificationBellDrawer` (`portal="admin"`).
4. **Government Official Workspace (`GovernmentLayout`)**: `/gov/dashboard`, `/gov/projects`, `/gov/projects/:projectId`, all 8 intelligence engine routes, `/gov/map`, `/gov/profile`, `/gov/security`. Upgraded with skip link, `NotificationBellDrawer` (`portal="gov"`), provenance badges, and data visualizations.

## Unified Notification Center (`NotificationBellDrawer`)
Implemented in `src/components/shared/NotificationBellDrawer.jsx` with strict per-portal API isolation and **zero fabricated notifications**:

| Portal | Authoritative Backend Source(s) | Auto-Read? | RBAC Enforcement |
|---|---|---|---|
| Citizen | `GET /api/v1/citizen/alerts`, `POST /api/v1/citizen/alerts/mark-read` | No (explicit user button only) | Per-user `user_id` isolation |
| Administrator | `GET /api/v1/admin/overview` (pending applications, invitations, 24h security events) | N/A (live state) | `require_role(ADMIN)` + MFA |
| Government Official | `GET /api/v1/project-pulse/summary`, `GET /api/v1/fair-cost/summary`, `GET /api/v1/risk-fusion/portfolio` | N/A (live state) | `require_role(ADMIN, OFFICIAL)` + approval + MFA + jurisdiction scope |

## Known Limitations
- No WebSocket/push broker is introduced; notifications load on demand when opening the drawer or pressing Refresh.
- Status: **Implemented, automated-tested (RBAC & citizen isolation), and browser-tested**.
