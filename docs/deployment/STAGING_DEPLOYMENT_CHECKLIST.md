# UrbaSight — Staging Deployment Checklist

**Purpose:** Step-by-step release checklist for standing up a **controlled single-instance staging environment** for the UrbaSight redesigned release candidate (`chore/urbasight-staging-preparation`).  
**Scope Notice:** This document prepares for controlled staging deployment only. No external deployment has been performed.

## Status Classification Legend
- **Implemented and tested:** Verified in code and automated/live local QA.
- **Implemented but not tested against real infrastructure:** Code exists, pending validation against real staging infrastructure.
- **Documented but not implemented:** Architecture/runbook specified; requires code implementation before multi-worker/production scale.
- **Requires external credentials or services:** Depends on staging secrets, TLS certs, SMTP, DNS, or managed cloud resources.
- **Blocked by infrastructure availability:** Cannot be tested locally due to absent Redis/SMTP/TLS/object-storage services.

---

## 1. Pre-Deployment Verification

| # | Check | Status | Action Required for Staging |
|---|---|---|---|
| 1.1 | Frontend lint (`oxlint`: `0` warnings, `0` errors) and production build (`vite build`) pass | **Implemented and tested** | Run `npm ci && npm run lint && npm run build` in CI/staging builder with staging `VITE_API_BASE_URL`. |
| 1.2 | Backend automated suite (`pytest tests -q`: `64 passed, 0 failed`) passes | **Implemented and tested** | Run backend pytest against an isolated CI/staging test DB before deploy. |
| 1.3 | Permanent release baseline `main` (`0837e87`) and redesign candidate (`e792eae`) untouched | **Implemented and tested** | Deploy staging from verified tagged staging branch artifact. |
| 1.4 | No `.env`, credentials, DB dumps, or private storage files in repository | **Implemented and tested** | Verify `git status` and secret scanner before container build. |

---

## 2. Infrastructure & Secrets Provisioning

| # | Check | Status | Action Required for Staging |
|---|---|---|---|
| 2.1 | Provision dedicated PostgreSQL 17.6+ with PostGIS 3.7+ (`urbasight_staging_db`) | **Requires external credentials or services** | Create least-privilege staging DB user; enable `CREATE EXTENSION IF NOT EXISTS postgis;`. Never share local dev or production DB. |
| 2.2 | Generate unique `JWT_SECRET_KEY` (>=32 chars) and Fernet `MFA_ENCRYPTION_KEY` | **Requires external credentials or services** | Store in staging secrets manager; back up `MFA_ENCRYPTION_KEY` securely. |
| 2.3 | Configure `backend/.env` / secret injection from `backend/.env.staging.example` | **Implemented but not tested against real infrastructure** | Set `ENVIRONMENT=production`, `DEBUG=false`, `COOKIE_SECURE=true`, explicit HTTPS `CORS_ORIGINS` and `FRONTEND_BASE_URL`. |
| 2.4 | Configure authenticated TLS SMTP (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS=true`) | **Requires external credentials or services** | Verify real Administrator invitation email delivery in staging. |
| 2.5 | Mount persistent encrypted volumes for `EVIDENCE_STORAGE_DIR` and `OFFICER_DOC_STORAGE_DIR` | **Requires external credentials or services** | Note: `docker-compose.yml` currently mounts only `urbasight_evidence`; add a dedicated persistent volume for `OFFICER_DOC_STORAGE_DIR` before containerized staging deploy. |
| 2.6 | Configure HTTPS/TLS reverse proxy (Nginx/Caddy/ALB) with HSTS and trusted proxy headers | **Requires external credentials or services** | Launch Uvicorn with `--proxy-headers --forwarded-allow-ips=<PROXY_CIDR>` and `workers=1` (until Redis limiter is implemented). |
| 2.7 | Redis-backed distributed rate limiter (only required if scaling to `>1` worker/instance) | **Documented but not implemented** / **Blocked by infrastructure availability** | Keep `uvicorn --workers 1` in initial single-instance staging; implement Redis backend before multi-worker scale. |

---

## 3. Database Migration & Initial Bootstrap

| # | Check | Status | Procedure |
|---|---|---|---|
| 3.1 | Run `alembic upgrade head` against staging DB (`0010_admin_invitations_step_up`) | **Implemented and tested** (local PG 17.6) | Execute from `backend/` prior to routing staging traffic; confirm `alembic current` prints `0010_admin_invitations_step_up (head)`. |
| 3.2 | Verify `postgis` extension and `spatial_ref_sys` table exist | **Implemented and tested** | Run `SELECT PostGIS_Full_Version();`. |
| 3.3 | Bootstrap initial Staging Administrator via CLI | **Implemented and tested** | Run `python -m app.cli bootstrap-admin --email <staging-admin> --full-name "Staging Administrator"` interactively; enroll TOTP MFA immediately and store offline recovery codes. |
| 3.4 | Verify `Settings.validate_production_readiness()` passes on startup | **Implemented and tested** | Confirm FastAPI boots cleanly with `ENVIRONMENT=production`, `DEBUG=false`, and `/docs` returns `404`. |

---

## 4. Post-Deploy Staging Smoke Verification

| # | Smoke Test | Status | Expected Outcome |
|---|---|---|---|
| 4.1 | `GET /`, `GET /health`, `GET /health/db` | **Implemented and tested** (local) | All return HTTP `200`; `/health/db` confirms live PostgreSQL connectivity. |
| 4.2 | Verify `/docs`, `/redoc`, `/api/v1/openapi.json` disabled | **Implemented and tested** (code) | All return `404` when `ENVIRONMENT=production` and `DEBUG=false`. |
| 4.3 | Public portal (`/`, `/projects`, `/map`) over HTTPS | **Implemented but not tested against real infrastructure** | Loads over HTTPS with valid TLS cert, HSTS header, zero console/mixed-content errors. |
| 4.4 | Citizen login + cookie flags (`Secure`, `HttpOnly`, `SameSite`) + CSRF mutation | **Implemented but not tested against real infrastructure** | `urbasight_session` carries `Secure; HttpOnly`; `POST/PATCH/DELETE` require valid `X-CSRF-Token`. |
| 4.5 | Admin login + TOTP MFA + SMTP invitation send + step-up action | **Requires external credentials or services** | Real invitation email delivered over TLS SMTP; no dev token returned in API response. |
| 4.6 | Officer verification upload + Evidence upload + VisionVerify + `blob:` preview + Human Review | **Implemented and tested** (local) | Private files stream with `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`; unauthorized roles receive `401`/`403`. |
| 4.7 | Verify automated staging DB backup & restore drill on isolated DB | **Documented but not implemented** | Complete one restore rehearsal per `STAGING_DATABASE_AND_BACKUP_GUIDE.md` before sign-off. |
