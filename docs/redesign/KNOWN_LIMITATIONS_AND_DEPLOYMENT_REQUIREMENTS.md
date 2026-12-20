# UrbaSight — Known Limitations & Deployment Requirements (Stage G)

This document records verified technical limitations observed during Stage G QA and concrete operational requirements for staging and production deployments.

---

## 1. Known Technical Limitations

1. **Single-Process In-Memory Rate Limiter:**
   - `backend/app/main.py` enforces sliding-window rate limits in process memory (`RATE_LIMIT_ENABLED`, `AUTH_RATE_LIMIT_PER_MINUTE`). Verified to return `429 Too Many Requests` + `Retry-After: 60` in single-process execution, but counters do not synchronize across multiple Uvicorn worker processes or container replicas without Redis.
2. **SMTP Unconfigured Locally:**
   - Local Windows environment has no SMTP server configured (`SMTP_CONFIGURED: False`). In `ENVIRONMENT=development`, invitation workflows operate with local development messaging; in `ENVIRONMENT=production`, `email_service.py` refuses to leak URLs (`dev_url=None`, status `DELIVERY_UNAVAILABLE`) until SMTP is configured.
3. **Local Filesystem Evidence & Officer Document Storage:**
   - Uploaded evidence photos (`backend/storage/evidence/`) and officer verification identity documents (`backend/storage/officer_documents/`) are stored on local disk with strict 32-hex filename validation and `.resolve()` path-traversal protection. Multi-node deployments require shared durable encrypted storage.
4. **Deterministic VisionVerify & TerraVerify Signals (No Live External Satellite/VLM APIs):**
   - VisionVerify AI performs deterministic image integrity, EXIF metadata, resolution/quality, and SHA-256 verification checks without external cloud vision calls.
   - TerraVerify AI performs deterministic PostGIS spatial/coordinate consistency and registered terrain-source evaluation without external commercial satellite/DEM subscriptions.
5. **Starlette TestClient Deprecation Warning:**
   - Pytest reports `1` upstream dependency deprecation warning from Starlette (`Using httpx with starlette.testclient is deprecated; install httpx2 instead`). No functional test failures (`64 passed`).
6. **Local Browser Automation MCP Upload Restriction (Test Harness Only):**
   - During Stage G automated Chrome QA, the local Chrome DevTools MCP server rejected all local disk file paths in `upload_file` (`not within any of the configured workspace roots`). This is a test-harness restriction, not an application defect; the live FastAPI upload endpoint (`POST /api/v1/evidence/projects/{id}/upload`) and browser file input both function normally and were verified via live HTTPX + Pytest + Chrome E2E.

---

## 2. Mandatory Staging & Production Deployment Requirements

### A. Secrets & Cryptographic Configuration
- Generate unique, high-entropy `JWT_SECRET_KEY` (minimum 32 random bytes) per environment.
- Generate a unique valid Fernet `MFA_ENCRYPTION_KEY` per environment and back it up securely (loss invalidates stored TOTP secrets).
- Never commit `.env` files, database passwords, TLS private keys, or uploaded evidence/identity binaries.

### B. Transport, Cookies & CORS
- Terminate TLS 1.2+/1.3 at ingress (Nginx, Caddy, Cloud Load Balancer) and enable HSTS.
- Set `ENVIRONMENT=production`, `DEBUG=false`, `COOKIE_SECURE=true`, and appropriate `COOKIE_SAMESITE`.
- Restrict `CORS_ORIGINS` strictly to deployed frontend origin(s).

### C. Database & Migrations
- Provision PostgreSQL 17+ with PostGIS 3.7+ extension enabled (`CREATE EXTENSION IF NOT EXISTS postgis;`).
- Run `alembic upgrade head` (current head: `0010_admin_invitations_step_up`) during release deployment before traffic cutover.
- Bootstrap the initial administrator via CLI (`python -m app.cli bootstrap-admin`) and immediately enroll TOTP MFA + store offline recovery codes securely.
- Configure automated encrypted PostgreSQL backups and point-in-time recovery (PITR).

### D. Distributed Rate Limiting & Email Delivery
- Provision managed Redis and wire `RateLimitMiddleware` to a shared Redis backend before scaling beyond 1 worker process.
- Configure authenticated TLS SMTP (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`) for Administrator invitation delivery.

### E. Storage, Logging & Observability
- Mount encrypted durable storage or migrate `EvidenceStorage` / officer document storage to encrypted object storage with private ACLs and lifecycle retention rules.
- Forward structured backend logs (preserving `X-Request-ID` correlation IDs) and monitor `/health` and `/health/db` endpoints.
- Archive and protect append-only `security_audit_logs` records according to organizational compliance policy.
