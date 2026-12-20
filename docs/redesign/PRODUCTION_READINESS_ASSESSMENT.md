# UrbaSight — Production Readiness Assessment (Stage G)

**Assessment Date:** Stage G Final Release Verification  
**Branch Evaluated:** `feature/urbasight-product-redesign` (Stages A–G complete)  
**Baseline Preserved:** `main` (`0837e8707656fc2850570d17ebde0345b025fdcf`, Phase 1–10 SIH Release) untouched.

---

## 1. Environment Readiness Classification

| Target Environment | Classification | Justification |
|---|---|---|
| **Local Development** | **READY** | Full FastAPI + PostgreSQL 17.6 + PostGIS 3.7.0 + Vite stack runs cleanly; `64 passed` pytest, `0` oxlint errors/warnings, `vite build` succeeds in `380ms`, live Chrome E2E verified across all roles. |
| **Controlled Single-Instance Demo (SIH / Stakeholder Showcase)** | **READY** | All 4 portals (Public, Citizen, Government Official, Administrator) and all 8 intelligence engines (`rf-v1.0` preserved) are live, responsive across `320px–1920px`, and backed by persistent PostgreSQL + PostGIS with MFA, RBAC, and human-in-the-loop evidence review. |
| **Staging Environment** | **CONDITIONALLY READY** | Requires TLS termination (`HTTPS`), `COOKIE_SECURE=true`, production-grade CORS allowlist, configured SMTP credentials, and isolated staging PostgreSQL + PostGIS credentials. |
| **Multi-Worker / Multi-Instance Production** | **NOT READY (BLOCKED BY EXTERNAL INFRASTRUCTURE)** | Requires external deployment prerequisites listed below — specifically Redis-backed distributed rate limiting, production SMTP delivery, object storage + backup/retention policy, TLS/HSTS ingress, and operational monitoring. |

---

## 2. Explicit Production Deployment Blockers

1. **Distributed Rate Limiting (Redis Required for Multi-Worker/Multi-Instance):**
   - Current `RateLimitMiddleware` (`backend/app/main.py`) uses an in-memory per-process sliding window. Redis is **not installed** in the local Windows environment (`REDIS_INSTALLED: False`). Multi-worker (`uvicorn --workers > 1`) or multi-replica deployments must replace or back the limiter with Redis to enforce consistent cross-process rate limits.
2. **SMTP Email Delivery Configuration:**
   - Local environment has `SMTP_CONFIGURED: False`. While `email_service.py` fails safely in production (`DELIVERY_UNAVAILABLE`, `dev_url=None`, no plaintext token leak), real Administrator invitations and operational notifications require configured, authenticated TLS SMTP credentials (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`).
3. **HTTPS / TLS & Secure Cookie Transport:**
   - Production deployments must terminate TLS at a reverse proxy/load balancer, enforce HSTS, configure `COOKIE_SECURE=true`, set strict `CORS_ORIGINS` (no localhost origins), and generate fresh environment-specific `JWT_SECRET_KEY` and `MFA_ENCRYPTION_KEY`.
4. **Private File Storage Persistence & Backup:**
   - `backend/storage/evidence/` and `backend/storage/officer_documents/` currently use local filesystem storage. Production deployments with ephemeral containers or multiple replicas require shared encrypted object storage (e.g., S3-compatible/GCS with server-side encryption) or durable replicated volume mounts plus automated backups and retention policies.
5. **External DEM / Terrain & Administrative Boundary Providers (Optional Enhancement for TerraVerify AI):**
   - TerraVerify AI currently operates deterministically on PostGIS geometry and registered `TerrainDataSource` metadata without live external satellite/DEM API keys. Connecting authoritative government GIS/DEM providers is recommended for production field verification.

---

## 3. Verified Strengths & Release Quality Gates

- **Automated Backend Suite:** `64 passed, 0 failed` (`29.10s`, including Stage G security, rate limiter, storage traversal, SMTP production fail-safe, `rf-v1.0` invariance, and Evidence E2E tests).
- **Static Quality (`oxlint`):** `0 warnings, 0 errors` across `101` frontend files (`104` rules).
- **Production Bundle (`vite build`):** `120` modules transformed, built in `380ms` with route-level code splitting.
- **Database Integrity:** PostgreSQL 17.6 + PostGIS 3.7.0, Alembic head `0010_admin_invitations_step_up` (no unnecessary Stage G migration introduced), Permanent Administrator `id=1` intact, PostgreSQL 19 (port `5433`) untouched.
- **Human-in-the-Loop Governance:** VisionVerify AI never auto-approves evidence; Risk Fusion `rf-v1.0` presents explainable decision-support signals, never automated accusations of fraud.
