# UrbaSight — Target Authentication & Identity Architecture Design (Stage A)

> **Stage A Scope Notice:** This document specifies the technical design for Stages B–C without modifying the working Phase 3 authentication system during Stage A. All existing Argon2id hashing, PyJWT verification, RBAC dependencies, and CLI bootstrap/reset commands remain intact and unweakened.

---

## 1. Security Principle: Frontend Navigation Guards vs. Backend Authorization

| Layer | Responsibility | Trust Level |
|---|---|---|
| **Frontend Route Guards** | Redirect unauthenticated users to `/login`, route `public` citizens to `/citizen`, `official` to `/gov/dashboard`, `admin` to `/admin/overview`, and hide unauthorized navigation items. | **Untrusted (UX only)** |
| **Backend FastAPI Dependencies** | Independently verify cryptographic token/session signature, check server-side session revocation table, enforce MFA completion (`mfa_verified=true` for privileged roles), resolve live `users.role` and `users.is_active` from PostgreSQL, and enforce project ownership rules. | **Authoritative Security Boundary** |

---

## 2. Role & Identity Flows

### 2.1 Citizen Registration & Login
* Self-registration via `POST /api/v1/auth/register` strictly assigns `role = "public"` server-side (extra role fields rejected with `422`).
* Optional citizen profile enhancements (locality preferences, saved projects, alerts) bind strictly to `current_user.id`.
* Email verification flow (`is_verified`) supported via signed single-use token without blocking anonymous browsing.

### 2.2 Government Official Document Submission & Approval Workflow
Replaces ad-hoc manual provisioning with an auditable application pipeline (while retaining Admin direct provisioning as an optional fallback):
1. **Application Submission (`POST /api/v1/auth/officer-applications`):** Applicant submits full name, official government email, department, designation, jurisdiction (state/district), employee ID, and uploads official verification documents (ID card / authorization letter) validated through the existing magic-byte + size + SHA-256 + isolated storage layer (`LocalEvidenceStorage` / `EvidenceStorageBackend`, stored in isolated `verification_docs/` outside public directories).
2. **Status Tracking (`GET /api/v1/auth/officer-applications/status`):** Applicant checks status (`SUBMITTED`, `UNDER_REVIEW`, `ADDITIONAL_DOCS_REQUESTED`, `APPROVED`, `REJECTED`) using an opaque tracking reference + email verification (never exposing internal reviewer notes or other applicants' data).
3. **Administrator Approval (`GET /api/v1/admin/officer-applications`, `POST /api/v1/admin/officer-applications/{id}/review`):**
   * Admin inspects submitted verification documents via authenticated checksum-verified download (`X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`).
   * **Approve:** Atomically activates or provisions `User(role='official', is_active=True, is_verified=True)`, sets `mfa_enrollment_required=True`, sends activation/set-password token, and writes an immutable `security_audit_logs` record.
   * **Reject / Request More Docs:** Records mandatory reviewer rationale (`>= 10` chars) and prevents login elevation.

### 2.3 TOTP-Based Multi-Factor Authentication (MFA)
* **Standard:** RFC 6238 TOTP (SHA-1, 6 digits, 30-second window, ±1 step clock skew tolerance) using standard `pyotp` (to be introduced in Stage C).
* **Policy:** Mandatory for `admin` and `official` accounts; optional opt-in for `public` citizens.
* **Secret Protection:** TOTP shared secrets encrypted at rest using application-level symmetric encryption (`MFA_ENCRYPTION_KEY` env var) before storage; never returned after enrollment confirmation.
* **Recovery Codes:** 8 single-use backup codes generated at enrollment, stored only as Argon2id hashes (`mfa_recovery_codes`).
* **Two-Step Login Flow:**
  1. `POST /api/v1/auth/login` verifies Argon2id password. If MFA is enabled/required, returns short-lived (5-minute) `mfa_challenge_token` (`type="mfa_challenge"`, cannot access any protected API).
  2. `POST /api/v1/auth/mfa/verify` validates 6-digit TOTP code (rate-limited to 5 failed attempts per 15 minutes), marks replay-protection timestamp (`last_used_totp_step`), and issues the full authenticated session.

### 2.4 Administrator Invitations & Secure Provisioning
* **No public administrator registration endpoint** (preserved from Phase 3).
* **Bootstrap CLI (`bootstrap-admin`):** Retained exclusively for initial Day-0 system setup.
* **Invitation Flow:**
  1. Existing active `admin` (with verified MFA) calls `POST /api/v1/admin/invitations` with invitee email, full name, and expiration (`<= 48 hours`).
  2. Server generates a 256-bit cryptographically random token, stores **only** `SHA-256(token)` in `admin_invitations`, and returns/dispatches the one-time invite link.
  3. Invitee calls `POST /api/v1/auth/admin-invitations/accept` with token, strong password, and mandatory TOTP enrollment confirmation. Token is atomically marked `used_at` (single-use) and `security_audit_logs` records inviter + invitee.
  4. Admins may revoke unused invitations anytime via `DELETE /api/v1/admin/invitations/{id}`.

### 2.5 Session Management & Revocation
* Upgrades stateless JWT logout into server-revocable sessions:
  * Every login creates a row in `user_sessions` (`session_id` UUID embedded as JWT `jti` claim, `user_id`, `ip_address`, `user_agent`, `created_at`, `expires_at`, `revoked_at`, `revocation_reason`).
  * `get_current_user` checks `user_sessions.revoked_at IS NULL` (fast indexed lookup on `jti`).
  * `POST /api/v1/auth/logout` revokes current session immediately; `POST /api/v1/auth/logout-all` and Admin deactivation (`PATCH /api/v1/auth/users/{id}/status`) revoke **all** active sessions for that user immediately.
  * Production transport target: migrate frontend token transport from `sessionStorage` to `HttpOnly`, `Secure`, `SameSite=Strict` cookies with CSRF double-submit header.

### 2.6 Security Audit Logging
* Append-only `security_audit_logs` table recording every security-sensitive event: login success/failure, MFA enrollment/challenge success/failure, session revocation, officer application submission/review, admin invitation creation/acceptance/revocation, account activation/deactivation, and role/permission denials — never logging plaintext passwords, tokens, or TOTP secrets.

---

## 3. Proposed Database Models & Migrations (Planned for Stage C)

| Table (Future Migration `0008+`) | Purpose | Key Columns & Constraints |
|---|---|---|
| `user_sessions` | Revocable server-side sessions | `id` (PK), `jti` (UUID, UNIQUE, INDEXED), `user_id` (FK `users.id` CASCADE), `mfa_verified` (BOOL), `ip_hash`, `user_agent`, `expires_at`, `revoked_at`, `created_at` |
| `user_mfa_devices` | Encrypted TOTP secrets & replay guard | `id` (PK), `user_id` (FK `users.id` CASCADE, UNIQUE), `encrypted_secret`, `is_enabled`, `last_used_step`, `enrolled_at` |
| `user_mfa_recovery_codes` | Hashed single-use backup codes | `id` (PK), `user_id` (FK `users.id` CASCADE), `code_hash`, `used_at`, `created_at` |
| `officer_applications` | Official onboarding & approval queue | `id` (PK), `application_uid` (UNIQUE), `full_name`, `email` (INDEXED), `department`, `designation`, `state`, `district`, `employee_id`, `document_stored_filename`, `document_sha256`, `status` (CHECK), `reviewer_user_id` (FK `users.id`), `reviewer_rationale`, `reviewed_at`, `created_at` |
| `admin_invitations` | Single-use hashed admin invite tokens | `id` (PK), `invitee_email` (INDEXED), `invitee_full_name`, `token_sha256` (UNIQUE), `invited_by_user_id` (FK `users.id`), `expires_at`, `accepted_at`, `revoked_at`, `created_at` |
| `security_audit_logs` | Immutable authentication & RBAC trail | `id` (PK), `event_type` (INDEXED), `actor_user_id` (FK `users.id` SET NULL), `target_user_id`, `outcome` (`SUCCESS`/`FAILURE`/`DENIED`), `ip_address`, `metadata` (JSONB), `created_at` (INDEXED) |
| `citizen_saved_projects` | Citizen watchlist (Stage B/C) | `id` (PK), `user_id` (FK `users.id` CASCADE), `project_id` (FK `projects.id` CASCADE), UNIQUE(`user_id`, `project_id`), `created_at` |

---

## 4. Planned API Endpoints (Stage C)

* **Auth & Sessions:** `POST /api/v1/auth/login` (MFA-aware), `POST /api/v1/auth/logout` (DB-revoked), `POST /api/v1/auth/logout-all`, `GET /api/v1/auth/sessions`, `DELETE /api/v1/auth/sessions/{jti}`
* **MFA:** `POST /api/v1/auth/mfa/enroll`, `POST /api/v1/auth/mfa/confirm`, `POST /api/v1/auth/mfa/verify`, `POST /api/v1/auth/mfa/recovery-codes/regenerate`
* **Officer Onboarding:** `POST /api/v1/auth/officer-applications`, `GET /api/v1/auth/officer-applications/status`, `GET /api/v1/admin/officer-applications`, `GET /api/v1/admin/officer-applications/{id}/document`, `POST /api/v1/admin/officer-applications/{id}/review`
* **Admin Invitations:** `POST /api/v1/admin/invitations`, `GET /api/v1/admin/invitations`, `DELETE /api/v1/admin/invitations/{id}`, `POST /api/v1/auth/admin-invitations/accept`
* **Security Audit Logs:** `GET /api/v1/admin/audit-logs` (paginated, filterable by `event_type`, `actor_user_id`, date range)
