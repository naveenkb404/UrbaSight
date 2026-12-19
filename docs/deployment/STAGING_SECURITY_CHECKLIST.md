# UrbaSight — Staging Security Checklist

**Baseline Audited:** Branch `chore/urbasight-staging-preparation` (based on verified Stage G `e792eae`).  
**Honesty Standard:** Every control below explicitly distinguishes between verified code controls and external staging infrastructure prerequisites.

---

## 1. Secrets, Environment & Configuration Hygiene

| Control | Status | Verification / Staging Action |
|---|---|---|
| `.env`, `backend/.env`, DB dumps, keys, and `backend/storage/*` excluded by `.gitignore` | **Implemented and tested** | Verified `0` sensitive paths and `0` secret hits in Git staging audit. |
| Production readiness fail-fast (`DEBUG=false`, `JWT_SECRET_KEY >= 32 chars`, no placeholder markers, explicit `CORS_ORIGINS`, no `*`) | **Implemented and tested** | Active whenever `ENVIRONMENT=production`. **Staging MUST set `ENVIRONMENT=production`** (not `"staging"`) so these checks execute on startup. |
| Unique staging `JWT_SECRET_KEY` and Fernet `MFA_ENCRYPTION_KEY` stored in secrets manager | **Requires external credentials or services** | Generate fresh keys strictly for staging; never copy local dev `.env` secrets. |
| OpenAPI/Swagger (`/docs`, `/redoc`, `/api/v1/openapi.json`) disabled | **Implemented and tested** | Disabled automatically when `ENVIRONMENT=production` and `DEBUG=false`. |

---

## 2. Transport, Cookies & Ingress Security

| Control | Status | Verification / Staging Action |
|---|---|---|
| HTTPS/TLS 1.2+/1.3 termination at staging ingress | **Requires external credentials or services** | Must be verified against live staging URL (not active on local HTTP dev). |
| HSTS (`Strict-Transport-Security`) at HTTPS ingress | **Requires external credentials or services** | Configure at Nginx/Caddy/ALB ingress. |
| `COOKIE_SECURE=true` and `COOKIE_SAMESITE=lax` | **Implemented but not tested against real infrastructure** | Enable in staging env once HTTPS ingress is live. |
| `HttpOnly` session cookie (`urbasight_session`) + persistent `user_sessions` JTI revocation | **Implemented and tested** | Verified in Pytest + live Chrome QA. |
| Double-submit CSRF cookie (`urbasight_csrf`) + `X-CSRF-Token` validation on mutations | **Implemented and tested** | Verified in Pytest + live HTTPX + live Chrome QA. |
| Trusted reverse proxy IP forwarding (`--proxy-headers --forwarded-allow-ips=<CIDR>`) | **Requires external credentials or services** | Required so rate limiter keys by real client IP, not ingress IP. |

---

## 3. Authentication, MFA & Role-Based Access Control

| Control | Status | Verification / Staging Action |
|---|---|---|
| Argon2id password hashing & single-use Argon2id MFA recovery codes | **Implemented and tested** | Verified across Stage C/D/G tests. |
| RFC 6238 TOTP MFA with Fernet-encrypted secrets and local inline SVG QR (no external QR service) | **Implemented and tested** | Verified live in Chrome + Pytest. |
| Administrator step-up MFA for high-sensitivity governance actions | **Implemented and tested** | Verified in Stage D/G backend tests. |
| Invitation-only Admin provisioning (no public admin signup; hashed single-use tokens) | **Implemented and tested** | Verified in Pytest; SMTP delivery **Requires external credentials or services** in staging. |
| Production SMTP fail-safe (`DELIVERY_UNAVAILABLE`, `dev_url=None` when unconfigured) | **Implemented and tested** | Verified in `test_stage_g_final_qa_security.py`. |
| Server-side RBAC (`admin`, `official`, `public`), Officer approval gate, and jurisdiction enforcement | **Implemented and tested** | Verified in Pytest (Anon `401`, Citizen `403`, out-of-jurisdiction Official `403`). |
| Permanent Administrator account protection | **Implemented and tested** | Permanent Admin `#1` preserved and protected against self-deactivation. |

---

## 4. Storage, HTTP Headers, Rate Limiting & AI Governance

| Control | Status | Verification / Staging Action |
|---|---|---|
| Global security headers (`X-Request-ID`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`) | **Implemented and tested** | Verified in Pytest + live Chrome network inspection. |
| Private evidence & officer document streaming (`Cache-Control: private, no-store`, `nosniff`, no raw path/filename exposure) | **Implemented and tested** | Verified in live Chrome (`GET /api/v1/evidence/278/file`) + Pytest. |
| Path-traversal protection (32-hex filename regex + `.resolve()` containment) | **Implemented and tested** | Verified in `test_stage_g_final_qa_security.py`. |
| Single-process sliding-window rate limiter (`429` + `Retry-After: 60`) | **Implemented and tested** | Adequate ONLY for `uvicorn --workers 1` staging. |
| Redis-backed distributed rate limiter for multi-worker / multi-instance deployments | **Documented but not implemented** / **Blocked by infrastructure availability** | Mandatory before scaling beyond 1 worker process. |
| Human-in-the-loop governance (VisionVerify never auto-approves; `rf-v1.0` decision-support signals only) | **Implemented and tested** | Verified live in Chrome + `test_stage_g_final_qa_security.py`. |
| Append-only `security_audit_logs` (read-only UI in `/admin/audit-logs`) | **Implemented and tested** | Verified in live Chrome + Pytest. |
