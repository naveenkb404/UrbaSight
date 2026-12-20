# UrbaSight — Deployment Architecture & Readiness Guide

UrbaSight uses a provider-neutral containerized architecture designed for any standard Linux VM, Kubernetes cluster, or managed container/database platform.

---

## 1. Provider-Neutral Component Topology

```text
Internet (HTTPS / TLS Termination Reverse Proxy)
   ├── Frontend Static Bundle (Nginx — frontend/Dockerfile, frontend/dist/)
   └── FastAPI Backend (Uvicorn — backend/Dockerfile, port 8000)
          ├── Managed PostgreSQL 17+ with PostGIS 3.7+ (Private Network Only, SSL)
          └── Persistent Evidence Storage (Mounted Volume or S3/GCS/Blob Adapter)
```

---

## 2. Deployment Readiness Classification

| Component | Classification | Notes |
|---|---|---|
| React 19 + Vite Production Build (`dist/`) | **VERIFIED** | Code-split (`282.29 kB` entry JS / `87.49 kB` gzip), `oxlint` 0 warnings/0 errors |
| FastAPI Application & Health Endpoints (`/`, `/health`, `/health/db`) | **VERIFIED** | Security headers, auth rate limiter, production fail-fast config validation tested |
| PostgreSQL 17.6 + PostGIS 3.7.0 Schema & Migrations (`0001`–`0007`) | **VERIFIED** | Fresh `base -> head -> base -> head` and `pg_dump`/`pg_restore` rehearsed locally |
| Containerization (`backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `frontend/nginx.conf`) | **CONFIGURED BUT NOT DEPLOYED** | Ready for Docker/Compose builds; no external cloud host or Docker daemon deployment was executed |
| External HTTPS / Domain / Reverse Proxy | **REQUIRES EXTERNAL CREDENTIALS** | Requires organization domain, TLS certificates (e.g., Let's Encrypt / ACM), and DNS |
| Production Object Storage (S3 / GCS / Azure Blob) | **REQUIRES EXTERNAL CREDENTIALS** | `EvidenceStorageBackend` protocol is ready; local isolated volume (`LocalEvidenceStorage`) is verified for dev/demo |
| External Authoritative DEM & Admin Boundary Datasets | **REQUIRES EXTERNAL CREDENTIALS** | `TerrainDataProvider` protocol falls back deterministically to `INSUFFICIENT_TERRAIN_DATA` / `INSUFFICIENT_BOUNDARY_DATA` |

---

## 3. Environment Variable Reference

### Backend (`backend/.env.example` & `backend/.env.production.example`)
* `ENVIRONMENT`: `development` | `testing` | `production` (when `production`, startup fails fast if `DEBUG=true`, `DATABASE_URL` missing, `JWT_SECRET_KEY` < 32 chars or placeholder, or `CORS_ORIGINS` contains `*`).
* `DATABASE_URL`: PostgreSQL + Psycopg 3 URL (`postgresql+psycopg://user:pass@host:5432/urbasight_db?sslmode=require`).
* `JWT_SECRET_KEY`: Cryptographically random secret (`>= 32` characters).
* `JWT_ALGORITHM`: `HS256` (default).
* `ACCESS_TOKEN_EXPIRE_MINUTES`: `60` (dev) / `30` (recommended production).
* `CORS_ORIGINS`: Comma-separated explicit origins (no `*` in production).
* `EVIDENCE_STORAGE_DIR`: Isolated server path outside web root (`/var/lib/urbasight/evidence`).
* `MAX_EVIDENCE_UPLOAD_BYTES`: `10485760` (10 MB).
* `RATE_LIMIT_ENABLED` / `AUTH_RATE_LIMIT_PER_MINUTE`: `true` / `120` (dev/demo) or `30` (production).

### Frontend (`frontend/.env.example` & `frontend/.env.staging.example`)
* `VITE_API_BASE_URL`: Backend origin (e.g., `https://api.urbasight.example.gov.in` in production; `http://127.0.0.1:8000` locally).

---

## 4. Containerized Local Integration (Docker Compose)

```bash
export POSTGRES_PASSWORD="<strong-db-password>"
export JWT_SECRET_KEY="$(openssl rand -hex 48)"
docker compose up --build -d
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.cli bootstrap-admin --email admin@urbasight.gov.in --full-name "System Administrator"
```
* PostgreSQL stays strictly inside the private Docker network (not published on host interfaces).
* Interactive `/docs` and `/redoc` are automatically disabled when `ENVIRONMENT=production` and `DEBUG=false`.

---

## 5. Production Evidence Storage Migration Path

`backend/app/core/storage.py` defines `EvidenceStorageBackend` (`save_bytes`, `read_bytes`, `delete`, `exists`).
* **Development & SIH Demo (Verified):** `LocalEvidenceStorage` with strict filename regex `^[a-f0-9]{32}\.(jpg|png|webp|pdf)$`, SHA-256 checksum verification, and path-traversal protection.
* **Production Recommendation:** Attach an S3/GCS/Azure Blob implementation behind `EvidenceStorageBackend` with private bucket ACLs, server-side encryption (SSE-KMS), object versioning, and lifecycle backups, continuing to serve downloads exclusively through authenticated `GET /api/v1/evidence/{id}/file`.
