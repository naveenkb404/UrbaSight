# UrbaSight — Staging Infrastructure Requirements & Implementation Plans

**Scope:** Honest technical specification of staging infrastructure requirements, current implementation status, and required upgrades for multi-worker/production scale.

---

## 1. Redis-Backed Distributed Rate Limiting

- **Current Implementation (`Implemented and tested` for single process):**
  - `backend/app/main.py` (`security_and_rate_limit_middleware`) implements an in-memory per-process sliding window (`defaultdict(deque)`) protecting authentication (`AUTH_RATE_LIMIT_PER_MINUTE`), MFA (`MFA_RATE_LIMIT_PER_MINUTE`), and admin mutation endpoints, returning HTTP `429 Too Many Requests` + `Retry-After: 60`.
  - **Local Status (`Blocked by infrastructure availability`):** Redis is not installed or running on the local Windows workstation.
- **Staging Constraint:**
  - Single-instance staging **MUST run `uvicorn --workers 1`** until Redis rate limiting is implemented, and **MUST run with `--proxy-headers --forwarded-allow-ips=<TRUSTED_PROXY_CIDR>`** so `request.client.host` reflects the real client IP rather than the reverse proxy IP.
- **Staging/Production Redis Implementation Plan (`Documented but not implemented`):**
  1. Add optional settings to `backend/app/core/config.py`: `RATE_LIMIT_BACKEND: Literal["memory", "redis"] = "memory"`, `REDIS_URL: Optional[str] = None`, `RATE_LIMIT_FAIL_CLOSED: bool = True` (for `ENVIRONMENT=production`).
  2. Extract a `RateLimiterStore` interface (`backend/app/core/rate_limiter.py`) with two implementations:
     - `InMemorySlidingWindowLimiter` (exact current behavior preserved for local dev).
     - `RedisSlidingWindowLimiter` using atomic Redis sorted sets (`ZREMRANGEBYSCORE`, `ZCARD`, `ZADD`, `EXPIRE`) or Lua script keyed by `urbasight:rl:{scope}:{client_ip}:{path}` across all Uvicorn workers and replicas.
  3. **Safe failure behavior:** Never silently disable rate limiting in production if Redis is unreachable — when `RATE_LIMIT_FAIL_CLOSED=true`, log a structured error with `X-Request-ID` and return HTTP `503 Service Unavailable` (or fall back to stricter per-worker local cap + alert if explicitly configured for degraded mode).
  4. **Verification:** Add unit tests using a fake/mock Redis client (plus staging integration smoke test against real Redis) before enabling `uvicorn --workers > 1`.

---

## 2. SMTP Email Delivery

- **Current Implementation (`Implemented and tested` fail-safe; `Requires external credentials or services` for live delivery):**
  - `backend/app/services/email_service.py` supports authenticated STARTTLS SMTP (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS=true`).
  - Verified in `test_stage_g_final_qa_security.py`: when `ENVIRONMENT=production` and SMTP is unconfigured, `send_admin_invitation_email()` returns `DELIVERY_UNAVAILABLE` and **`dev_url=None`** (no plaintext invitation token leak).
  - In `ENVIRONMENT=development`, unconfigured SMTP returns a local one-time dev link so local workflows remain testable without external email credentials.
- **Staging Requirements (`Requires external credentials or services`):**
  - Provision a staging transactional SMTP account (e.g., dedicated staging relay/sandbox with SPF/DKIM/DMARC configured for `SMTP_FROM_EMAIL`).
  - Enforce TLS (`SMTP_USE_TLS=true`, port `587`).
  - Handle transient SMTP timeouts gracefully without exposing raw SMTP credentials or stack traces to API callers.

---

## 3. HTTPS Termination, Reverse Proxy & Secure Cookies

- **Current Implementation (`Implemented but not tested against real infrastructure`):**
  - Backend supports `COOKIE_SECURE=true`, `COOKIE_SAMESITE=lax`, `HttpOnly` session cookies (`urbasight_session`), double-submit CSRF (`urbasight_csrf` + `X-CSRF-Token`), explicit `CORS_ORIGINS`, and HTTP security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `X-Request-ID`).
  - Frontend container `nginx.conf` serves the SPA with `try_files $uri $uri/ /index.html` and security headers on port 80 (HTTP internal).
- **Staging Requirements (`Requires external credentials or services`):**
  - Terminate TLS 1.2+/1.3 at a trusted staging ingress/reverse proxy (Nginx, Caddy, or Cloud Load Balancer).
  - Emit `Strict-Transport-Security: max-age=31536000; includeSubDomains` at the HTTPS ingress layer.
  - Route `/` (SPA static assets) and `/api/*` + `/health*` (FastAPI backend) under the **same HTTPS origin** (e.g., `https://staging.urbasight.example`) to keep `COOKIE_SAMESITE=lax` effective and avoid cross-site cookie restrictions.
  - Pass `X-Forwarded-For` and `X-Forwarded-Proto` strictly from trusted proxy CIDRs and start Uvicorn with `--proxy-headers --forwarded-allow-ips=<TRUSTED_PROXY_CIDR>`.

---

## 4. Private File & Object Storage Architecture

- **Current Implementation (`Implemented and tested` for local filesystem):**
  - `backend/app/core/storage.py` stores project evidence in `EVIDENCE_STORAGE_DIR` and officer verification identity documents in `OFFICER_DOC_STORAGE_DIR` using random 32-hex filenames validated against strict regex and `.resolve()` path-traversal containment.
  - Private files are served exclusively through authorized FastAPI streaming endpoints (`/api/v1/evidence/{id}/file` and `/api/v1/admin/officer-applications/{id}/documents/{doc_id}`) with `Cache-Control: private, no-store` and `X-Content-Type-Options: nosniff`, rendered client-side via authenticated `blob:` URLs. Stored filenames and filesystem paths are never exposed in API JSON.
- **Container Gap Identified (`Documented but not implemented`):**
  - `docker-compose.yml` currently mounts a persistent volume for `EVIDENCE_STORAGE_DIR` (`urbasight_evidence`) but does **not** yet declare a persistent volume or env vars for `OFFICER_DOC_STORAGE_DIR`, `MFA_ENCRYPTION_KEY`, `COOKIE_SECURE`, `FRONTEND_BASE_URL`, or `SMTP_*`. Update deployment manifests before containerized staging rollout.
- **Production Object Storage Architecture (`Documented but not implemented` / `Requires external credentials or services`):**
  - Replace local disk adapter behind `EvidenceStorage` / `OfficerDocumentStorage` with a private S3-compatible/GCS encrypted bucket adapter (SSE-KMS/SSE-S3, public access blocked, separate prefixes/buckets for `evidence/` vs `officer-documents/`).
  - Keep FastAPI RBAC/jurisdiction authorization in the retrieval path (stream through API or issue ultra-short-lived authorized downloads strictly after server-side RBAC + jurisdiction + session validation).
  - Enforce retention, legal-hold, and cryptographic deletion schedules aligned with government audit policies, plus cross-region encrypted bucket backups.

---

## 5. External GIS / DEM / Satellite Providers (Optional Enhancement)

- **Current Implementation (`Implemented and tested`):** GeoTemporal AI and TerraVerify AI operate deterministically on PostgreSQL 17.6 + PostGIS 3.7.0 geometry and registered `TerrainDataSource` metadata without external paid APIs.
- **Staging/Production Enhancement (`Documented but not implemented` / `Requires external credentials or services`):** Optional integration with authoritative government DEM/boundary tiles if field terrain telemetry is required beyond deterministic PostGIS checks.
