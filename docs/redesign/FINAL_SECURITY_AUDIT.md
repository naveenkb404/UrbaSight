# UrbaSight — Final Security Audit (Stage G)

**Audit Scope:** Full-stack UrbaSight platform on branch `feature/urbasight-product-redesign` (Stages A–G), preserving the Phase 1–10 SIH baseline (`0837e8707656fc2850570d17ebde0345b025fdcf`) on `main`.  
**Database Environment:** PostgreSQL 17.6 (`urbasight_db`, port `5432`) with PostGIS `3.7.0`, Alembic head `0010_admin_invitations_step_up`. PostgreSQL 19 (port `5433`) verified running and untouched.  
**Audit Method:** Direct code inspection, automated pytest security regression verification (`backend/tests/test_stage_g_final_qa_security.py` and full backend suite), live FastAPI + Chrome DevTools network/header verification.

---

## 1. Authentication, Session & Cookie Hardening

| Control | Implementation | Verification Status |
|---|---|---|
| Password Hashing | Argon2id (`argon2-cffi` via `app/core/security.py`) | **Verified (Code + Pytest)** |
| Session Cookies | `HttpOnly` cookie (`urbasight_session`) backed by persistent `user_sessions` table with JTI validation | **Verified (Live Chrome + Pytest)** |
| CSRF Protection | Double-submit CSRF cookie (`urbasight_csrf`) + `X-CSRF-Token` validation on cookie-authenticated mutations | **Verified (Live HTTPX + Chrome + Pytest)** |
| Session Revocation | Immediate JTI invalidation in `user_sessions`; revoked/deactivated sessions rejected on subsequent calls | **Verified (Pytest + Stage C/D/G Live)** |
| Multi-Factor Authentication | RFC 6238 TOTP (`pyotp`), Fernet-encrypted secrets (`app/core/mfa_crypto.py`), Argon2id single-use recovery codes, local inline SVG QR generation (no third-party QR API) | **Verified (Live Chrome + Pytest)** |
| Administrator Step-Up | High-sensitivity admin actions require recent MFA step-up verification | **Verified (Stage D + Pytest)** |
| Admin Registration Boundary | No public administrator self-registration route; invitation-only provisioning with hashed single-use tokens | **Verified (Code + Pytest)** |

---

## 2. Authorization & Role-Based Access Control (RBAC)

- **Three Backend Roles:** `admin`, `official`, `public`, enforced exclusively via FastAPI dependency guards (never trusting frontend route guards).
- **Officer Verification Gate:** Pending, rejected, or suspended officer accounts are blocked from `/api/v1/gov/*` and intelligence/evidence endpoints (`403 Forbidden`). Self-approval of officer applications is blocked server-side.
- **Jurisdiction Enforcement:** Approved government officials are restricted to their assigned `jurisdiction_state` / `jurisdiction_district`. Verified in `test_stage_g_evidence_workflow_e2e_human_review_and_authorization`: an out-of-jurisdiction Jaipur official received `403 Forbidden` when requesting Pune evidence file `/api/v1/evidence/{id}/file`.
- **Public / Citizen Boundary:** Anonymous users receive `401 Unauthorized` and Public Citizens receive `403 Forbidden` on private evidence files and government/admin APIs. Public endpoints expose only public project fields (no internal administrative notes, archived records, or raw risk internals).
- **Permanent Administrator Preservation:** Permanent Administrator (`id=1`, `admin@urbasight.gov.in`, `role=admin`, `is_active=True`, `is_verified=True`) verified intact and protected from self-deactivation/deletion.

---

## 3. HTTP Security Headers & Error Handling

Verified in `backend/app/main.py` and confirmed via both `test_stage_g_security_headers_storage_traversal_smtp_and_rf_v1_invariance` and live Chrome network inspection (`GET /api/v1/evidence/278/file`):

- `X-Request-ID`: Unique correlation identifier returned on every response.
- `X-Content-Type-Options: nosniff`: Enforced globally and on private evidence binary responses.
- `X-Frame-Options: DENY`: Enforced globally to prevent clickjacking.
- `Referrer-Policy: strict-origin-when-cross-origin`: Enforced globally.
- `Permissions-Policy`: Restricts sensitive browser features.
- `Cache-Control: private, no-store`: Enforced on private evidence file streams (`/api/v1/evidence/{id}/file`).
- **Unhandled 500 Handler:** Returns sanitized generic JSON error payload without Python stack traces or secrets.

---

## 4. Storage Security & Path Traversal Defense

Inspected `backend/app/core/storage.py` and verified via automated tests:

- Stored evidence filenames are normalized to random 32-character hexadecimal identifiers validated against strict regex before disk resolution.
- Resolved paths are verified to stay strictly within the configured storage root via `.resolve()`.
- Path traversal attempts (`../secret.txt`, `..\\..\\windows\\win.ini`, nested slashes) raise `ValueError` and never read or delete outside `backend/storage/evidence/` or `backend/storage/officer_documents/`.
- Internal `stored_filename` and disk paths are excluded from API JSON responses.
- Both `backend/storage/evidence/` and `backend/storage/officer_documents/` are excluded by `.gitignore`.

---

## 5. Rate Limiting Audit

Inspected `backend/app/main.py` (`RateLimitMiddleware`) and verified via `test_stage_g_rate_limiter_enforces_429_with_retry_after`:

- In-memory sliding-window rate limiter enforces HTTP `429 Too Many Requests` with `Retry-After: 60` on repeated authentication attempts (`POST /api/v1/auth/login`) when `RATE_LIMIT_ENABLED=True`.
- **Environment Finding (Redis):** Redis is **not installed or running** in the local Windows environment (`REDIS_INSTALLED: False`).
- **Architectural Classification:** The current in-memory limiter is **sufficient for single-process local development and controlled single-worker demonstrations**, but **NOT suitable for multi-worker (`uvicorn --workers > 1`) or multi-instance production deployments**, where rate-limit counters must be shared via Redis. Documented as a Production Deployment Blocker in `PRODUCTION_READINESS_ASSESSMENT.md` and `KNOWN_LIMITATIONS_AND_DEPLOYMENT_REQUIREMENTS.md`.

---

## 6. SMTP & Invitation Delivery Security

Inspected `backend/app/services/email_service.py` and verified via `test_stage_g_security_headers_storage_traversal_smtp_and_rf_v1_invariance`:

- Local Windows environment has `SMTP_CONFIGURED: False`.
- When `ENVIRONMENT=production` and SMTP is unconfigured, `send_admin_invitation_email()` returns `DELIVERY_UNAVAILABLE` and **`dev_url=None`** — ensuring plaintext invitation links/tokens are **never leaked** in production API responses or logs.
- Invitation tokens are stored strictly as cryptographic hashes in `admin_invitations`.

---

## 7. Intelligence & Human-in-the-Loop Security Invariants

- **Risk Fusion `rf-v1.0` Invariance:** Verified exact preservation (`SCORING_CONFIG_VERSION == "rf-v1.0"`, 6 dimensions summing to `100.0%`, unchanged classification thresholds).
- **No Automated Fraud Accusation / No Auto-Approval:** VisionVerify AI analysis updates `processing_status` to `ANALYZED` while keeping `verification_status == "PENDING_REVIEW"`. Only an authorized human reviewer can transition an evidence item to `VERIFIED`, `REJECTED`, or `FOLLOW_UP_REQUIRED`, with mandatory audit history recording.
- **Append-Only Security Audit Logs:** Administrative, authentication, MFA, invitation, and review events are logged to `security_audit_logs` and displayed read-only in `/admin/audit-logs`.

---

## 8. Secret & Repository Hygiene Check

- `.env` and `backend/.env` are excluded from Git tracking.
- No passwords, JWT signing keys, Fernet MFA encryption keys, recovery codes, invitation tokens, or uploaded evidence binaries exist in tracked files or documentation.
- All disposable Stage G QA fixtures (`stageg.qa.%` users, project `STGG-QA-01`, uploaded test PNG `#278`, and temporary workspace image `.qa_stageg_site.png`) were deleted and verified absent prior to commit.
