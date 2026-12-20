# UrbaSight — Stage C Authentication & Authorization Audit

**Audit Date:** 2026-12-19  
**Branch:** `feature/urbasight-product-redesign`  
**Baseline Commit:** `63e995355f2b0c529107b340d042ffd66d92e291`  
**Database Head Prior to Stage C:** `0008_citizen_workspace` (PostgreSQL 17.6 + PostGIS 3.7.0)

---

## 1. Existing Authentication Architecture

### Backend
- **Endpoints (`backend/app/api/v1/endpoints/auth.py`):**
  - `POST /api/v1/auth/register` — Public citizen self-registration (forces `role='public'`, `is_active=True`, `is_verified=False`, rejects extra fields via `ConfigDict(extra="forbid")`).
  - `POST /api/v1/auth/login` — Email/password login returning `TokenResponse` (`access_token`, `token_type="bearer"`, `expires_in`, `user`).
  - `POST /api/v1/auth/logout` — Previously stateless acknowledgement only (did not revoke the JWT server-side).
  - `GET /api/v1/auth/me` — Returns `UserResponse` resolved from PostgreSQL via `require_active_user`.
  - `POST /api/v1/auth/official-accounts` — Admin-only direct provisioning of Government Official accounts.
  - `GET /api/v1/auth/users` & `PATCH /api/v1/auth/users/{user_id}/status` — Admin-only user listing and activation/deactivation.
- **Password Hashing (`backend/app/core/security.py`):** Argon2id via `argon2-cffi` (`PasswordHasher()`).
- **Authorization Dependencies (`backend/app/core/deps.py`):**
  - `get_current_user` validates `Authorization: Bearer <jwt>`, looks up `users.id`, and rejects deactivated accounts (`403`).
  - `require_active_user` and `require_role(*allowed_roles)` enforce server-verified PostgreSQL roles (`admin`, `official`, `public`) rather than trusting JWT role claims alone.

### Frontend
- **State (`src/context/AuthContext.jsx`, `src/context/useAuth.js`):** Restored bearer tokens from `window.sessionStorage` (`urbasight_access_token`) and validated via `GET /api/v1/auth/me`.
- **Route Guards (`src/routes/RouteGuards.jsx`):** `RequireAuth` and `RequireRole` provide UX redirection only (not security boundaries).

---

## 2. Current JWT Lifecycle (Pre-Stage C)

1. `create_access_token(subject, role)` signs HS256 JWTs with `sub`, `role`, `type="access"`, `iat`, `exp` (`ACCESS_TOKEN_EXPIRE_MINUTES=60`).
2. No `jti` session identifier was embedded and no `user_sessions` table existed.
3. Logout relied entirely on client-side token disposal (`sessionStorage.removeItem`). Previously issued tokens remained valid until `exp` unless the entire user account was deactivated (`is_active=False`).
4. No refresh-token or HttpOnly cookie transport existed; JavaScript could read the bearer token directly from `sessionStorage`.

---

## 3. Existing Roles, Permissions & Project Scoping

- **Canonical Roles (`backend/app/models/user.py`):** `admin`, `official`, `public` enforced by PostgreSQL `CHECK (role IN ('admin', 'official', 'public'))`.
- **Protected Government Endpoints:** `/api/v1/access/*`, `/api/v1/projects` (write/privileged read), `/api/v1/project-pulse/*`, `/api/v1/fair-cost/*`, `/api/v1/geotemporal/*`, `/api/v1/evidence/*`, `/api/v1/vision-verify/*`, `/api/v1/network-guard/*`, `/api/v1/terra-verify/*`, `/api/v1/risk-fusion/*`, `/api/v1/explain-audit/*`.
- **Project Ownership:** `project_service.update_project` and `evidence_service.ensure_project_access` restrict officials to projects where `created_by_user_id IS NULL OR created_by_user_id == current_user.id`, but did not previously enforce jurisdictional boundaries or officer verification/MFA approval gates.

---

## 4. Existing Admin Provisioning Mechanism

- Permanent Day-0 Administrator (`id=1`, `admin@urbasight.gov.in`) provisioned via CLI (`python -m app.cli bootstrap-admin`) and recoverable via `python -m app.cli reset-admin-password`.
- No public administrator registration endpoint exists. Stage C preserves this model without introducing administrator invitations (deferred to Stage D).

---

## 5. Existing File-Storage Architecture

- `backend/app/core/storage.py` (`LocalEvidenceStorage`) stores project evidence under `backend/storage/evidence` (excluded from Git via `.gitignore` `backend/storage/`) with strict UUID filename regex validation and `Path.resolve()` path-traversal guards.
- No separate private storage namespace existed for sensitive government officer verification documents.

---

## 6. Identified Weaknesses Prior to Stage C

1. **No server-side session revocation:** `POST /api/v1/auth/logout` did not invalidate JWTs; stolen tokens stayed valid until expiry.
2. **Browser-readable token storage:** Storing JWTs in `sessionStorage` exposed tokens to any XSS payload.
3. **No officer verification pipeline:** Officials could only be created directly by an admin; no document submission, review state machine, or immutable review history existed.
4. **No MFA for government officers:** Password authentication alone granted access to sensitive intelligence engines.
5. **No append-only security audit trail:** Logins, failures, revocations, document reads, and privilege denials were not persisted in PostgreSQL.
6. **Limited rate-limiting coverage:** In-memory sliding-window middleware only covered `/api/v1/auth/login` and `/api/v1/auth/register`.

---

## 7. Proposed Stage C Changes

1. **Officer Verification Workflow:** Dedicated `officer_applications`, `officer_verification_documents`, and `officer_application_reviews` tables with a strict state machine (`PENDING_APPROVAL`, `UNDER_REVIEW`, `ADDITIONAL_INFORMATION_REQUIRED`, `APPROVED`, `REJECTED`, `SUSPENDED`) and isolated private storage under `backend/storage/officer_documents/`.
2. **Multi-Condition Officer Access Control:** `require_role` and project/jurisdiction guards enforce authenticated identity + active account + `role='official'` + `officer_status='APPROVED'` + completed MFA (`UserMFA.is_enabled` and `session.mfa_verified=True`) + project ownership / assigned jurisdiction (`jurisdiction_state` & `jurisdiction_district`).
3. **RFC 6238 TOTP MFA (`pyotp` + `cryptography.fernet.Fernet`):** Encrypted TOTP secrets at rest using configurable `MFA_ENCRYPTION_KEY`, local SVG QR generation (`qrcode`), replay protection (`last_used_totp_step`), single-use Argon2id-hashed recovery codes (`mfa_recovery_codes`), and restricted pre-MFA challenge/setup tokens.
4. **Server-Managed Revocable Sessions + HttpOnly Cookie Transport:** `user_sessions` table keyed by JWT `jti`, HttpOnly session cookie (`urbasight_session`) + double-submit CSRF cookie/header (`urbasight_csrf` / `X-CSRF-Token`) via Vite same-origin `/api` proxy in development, while retaining `Authorization: Bearer` support for API/CLI clients.
5. **Append-Only Security Audit Logging:** `security_audit_logs` table recording all authentication, MFA, session, application, document access, and unauthorized access events without logging secrets or document payloads.
6. **Expanded Rate Limiting:** Sliding-window rate limiting extended to login, official login, officer application submission, MFA verify/confirm/recovery, and admin review endpoints (with clear documentation of single-process in-memory scope).

---

## 8. Migration Plan

- Next valid Alembic revision: `0009_officer_verification_and_auth` (`down_revision = "0008_citizen_workspace"`).
- Adds additive nullable/defaulted columns to `users` (`officer_status`, `mfa_required`, `jurisdiction_state`, `jurisdiction_district`, `sessions_invalidated_before`) and creates 7 new tables: `officer_applications`, `officer_verification_documents`, `officer_application_reviews`, `user_sessions`, `user_mfa`, `mfa_recovery_codes`, `security_audit_logs`.
- Reversibility tested on an isolated temporary PostgreSQL database before applying `alembic upgrade head` to `urbasight_db`.

---

## 9. Backward-Compatibility Plan

- All existing Stage B public & citizen endpoints (`/api/v1/projects/public*`, `/api/v1/citizen/*`, `/api/v1/auth/register`, `/api/v1/auth/login`) preserve their JSON contracts and HTTP status codes.
- Existing `Authorization: Bearer <token>` requests continue to work alongside `HttpOnly` cookie sessions.
- Existing pre-Stage-C administrator (`id=1`) and legacy directly-provisioned verified officials (`officer_status IS NULL`, `mfa_required = False`) remain operational without disrupting Phase 1–10 regression tests, while all Stage C officer applicants and approved officers strictly enforce `officer_status == 'APPROVED'` and mandatory TOTP MFA.
