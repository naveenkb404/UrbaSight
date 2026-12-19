# UrbaSight — Stage F Security & Authorization Regression Report

## Role & Access Matrix Verified
Automated backend test suites (`test_auth_and_rbac.py`, `test_projects_api.py`, `test_citizen_workspace.py`, `test_stage_c_officer_auth.py`, `test_stage_d_admin_workspace.py`, `test_stage_e_gov_workspace_auth.py`, `test_stage_f_integration_security.py`) — **61 passed, 0 failed**:

| User Class | Protected Projects & 8 Engines | Admin Workspace / Invitations / Audit Logs | Citizen Alerts & Watchlist |
|---|---|---|---|
| Anonymous | `401` (public endpoints return public schema only) | `401` | `401` |
| Public Citizen | `403` on all 8 engines; public fields only on `/projects` | `403` | `200` (strictly own `user_id` only; never auto-marked read) |
| Pending / Under-Review / Additional-Info / Rejected / Suspended Officer | `403` | `403` | Own account only |
| Deactivated Account | `403` | `403` | `403` |
| Approved Officer without MFA | `403` | `403` | — |
| Approved Officer (In Jurisdiction + MFA) | `200` across Projects + all 8 engines | `403` | Own account |
| Approved Officer (Out of Jurisdiction + MFA) | `403` + `UNAUTHORIZED_PRIVILEGED_ACCESS` audit entry | `403` | — |
| Permanent Admin (`id=1`) & Invited Admin (MFA + Step-Up) | `200` | `200` (`403` + `X-Step-Up-Required: true` when step-up expired) | — |

## Additional Stage F Security Checks
- **Audit Log Immutability:** `POST`, `PUT`, `PATCH`, `DELETE /api/v1/admin/audit-logs` rejected (`405 Method Not Allowed`).
- **Private Officer Document Isolation:** Unauthenticated (`401`), Citizen (`403`), and Official (`403`) access to `/api/v1/admin/officer-applications/{id}/documents/{doc_id}` blocked.
- **Session & Token Transport:** HttpOnly session cookies + double-submit CSRF preserved; zero JWT/session tokens in browser storage; `401` mid-session expiry clears client state cleanly via `urbasight:session-expired` without redirect loops.
- **No Raw Server Internals Leaked:** `httpClient.js` masks raw `5xx` tracebacks behind user-safe messages.

## Carried-Forward Production Limitations
1. **In-Memory Rate Limiter:** Per-process sliding window in `backend/app/main.py`; Redis-backed distributed rate limiting remains a production deployment requirement (deferred).
2. **Live SMTP Transmission:** Not verified against an external mail server.
3. **External Terrain/Boundary Providers:** Unconfigured in local environment and honestly disclosed as `Unavailable`.
