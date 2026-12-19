# UrbaSight — Security Architecture & Audit Summary

## 1. Authentication & Password Security
* **Password Hashing:** Argon2id (`argon2-cffi`) via `backend/app/core/security.py`. Passwords and hashes are never logged or returned in API responses.
* **JWT Verification:** HS256 signed access tokens (`PyJWT`) validated on signature, `exp` expiration, `type == "access"`, and live PostgreSQL user lookup (`is_active == True`, DB-authoritative `role`). Deactivated users are rejected immediately even with previously valid tokens.
* **Privileged Bootstrap:** No public admin or official registration exists. Administrators are created solely via controlled CLI (`python -m app.cli bootstrap-admin`) and Government Officials are provisioned exclusively by authenticated Administrators (`POST /api/v1/auth/official-accounts`).

### Frontend Token Storage Note (`sessionStorage`)
* The React frontend currently stores bearer tokens in browser `sessionStorage` to support cross-origin local development (`localhost:5173` → `127.0.0.1:8000`).
* **Security Implication:** `sessionStorage` is cleared on tab close (safer than `localStorage`), but remains readable by JavaScript if an XSS vulnerability were ever introduced.
* **Production Hardening Recommendation:** Serve frontend and API under the same site over HTTPS and migrate session transport to `HttpOnly`, `Secure`, `SameSite=Strict` cookies with CSRF protection.

---

## 2. Server-Side RBAC Matrix (Verified by Automated Tests)

| User Type | Public Endpoints (`/projects/public`, `/geotemporal/public/*`, `/terra-verify/public/*`) | Internal Project Metadata | Evidence Management & VisionVerify | NetworkGuard, TerraVerify, Risk Fusion & ExplainAudit | Admin User Management (`/auth/users`, `/auth/official-accounts`) |
|---|---|---|---|---|---|
| **Anonymous** | Allowed | Denied (`401`) | Denied (`401`) | Denied (`401`) | Denied (`401`) |
| **Public Citizen (`public`)** | Allowed | Stripped (`PublicProjectResponse`) / Denied (`403`) | Denied (`403`) | Denied (`403`) | Denied (`403`) |
| **Government Official (`official`)** | Allowed | Own / unassigned scope (`403` cross-official) | Authorized project scope | Authorized project scope | Denied (`403`) |
| **Administrator (`admin`)** | Allowed | Full access | Full access | Full access | Full access |

---

## 3. API & Evidence Upload Protections
* **HTTP Security Headers Middleware (`main.py`):** Sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy`.
* **Auth Rate Limiting (`main.py`):** Sliding-window per-IP rate limiter on `POST /api/v1/auth/login` and `POST /api/v1/auth/register` returning `429 Too Many Requests` + `Retry-After` (configurable via `AUTH_RATE_LIMIT_PER_MINUTE`).
* **Production Fail-Fast Validation (`config.py`):** When `ENVIRONMENT=production`, startup aborts if `DEBUG=true`, `DATABASE_URL` is missing, `JWT_SECRET_KEY` is missing/<32 chars/placeholder, or `CORS_ORIGINS` contains `*`. Interactive `/docs` and `/redoc` are automatically disabled in production.
* **Evidence Upload Security (`evidence_service.py`, `image_analysis_service.py`, `storage.py`):** Magic-byte inspection (`JPEG`, `PNG`, `WEBP`, `PDF`), declared MIME consistency, Pillow dimension validation (`32..12000px`), `10 MB` limit, filename sanitization, server-generated hex filenames, path-traversal blocking, isolated storage outside web root, SHA-256 verification on download (`Cache-Control: private, no-store`).
* **SQL Injection Resistance:** All queries use SQLAlchemy 2.0 ORM expressions or bound parameterized `text(...)` queries (`:param`).
* **Secret Hygiene:** `backend/.env` and `backend/storage/` are Git-ignored and verified untracked in Git.
