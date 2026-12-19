# UrbaSight — Staging Environment Variables Reference

**Source of Truth Inspected:** `backend/app/core/config.py`, `backend/.env.example`, `backend/.env.staging.example`, `src/api/httpClient.js`, `.env.example`, `.env.staging.example`, `Dockerfile.frontend`, `docker-compose.yml`.  
**Security Rule:** This document contains **zero real secrets**. Use `.env.staging.example` and `backend/.env.staging.example` as placeholder templates only.

---

## 1. Frontend Build-Time Variables

| Variable | Required | Source Code Usage | Staging Value Format | Status |
|---|---|---|---|---|
| `VITE_API_BASE_URL` | Yes (build-time) | `src/api/httpClient.js` (`import.meta.env.VITE_API_BASE_URL`) | `https://api.staging.urbasight.example` (or empty `""` if same-origin reverse proxy routes `/api/*` directly to FastAPI) | **Implemented and tested** |

> **Warning:** Never put backend secrets (JWT keys, DB passwords, SMTP credentials, Fernet keys) into any `VITE_*` variable, as Vite embeds `VITE_*` values directly into client-side JavaScript bundles.

---

## 2. Backend Runtime Variables (`backend/app/core/config.py`)

### A. Application & Readiness Gates
| Variable | Default in Code | Required Staging Setting | Notes & Status |
|---|---|---|---|
| `APP_NAME` | `UrbaSight` | `UrbaSight` | **Implemented and tested** |
| `APP_VERSION` | `1.0.0` | `1.0.0` | **Implemented and tested** |
| `ENVIRONMENT` | `development` | **`production`** | **Implemented and tested.** Setting `ENVIRONMENT=production` activates `Settings.validate_production_readiness()` and disables `/docs`, `/redoc`, `/api/v1/openapi.json`. Setting `"staging"` does **not** trigger `is_production` in current `config.py`! |
| `DEBUG` | `false` | **`false`** | **Implemented and tested.** Startup fails fast if `DEBUG=true` with `ENVIRONMENT=production`. |
| `API_V1_PREFIX` | `/api/v1` | `/api/v1` | **Implemented and tested** |

### B. Origins, CORS & Cookies
| Variable | Default in Code | Required Staging Setting | Notes & Status |
|---|---|---|---|
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | `https://staging.urbasight.example` | **Implemented and tested.** Comma-separated explicit HTTPS origins only; `*` is rejected in `production` mode. |
| `FRONTEND_BASE_URL` | `http://localhost:5173` | `https://staging.urbasight.example` | **Implemented and tested.** Used when generating Administrator invitation acceptance URLs. |
| `COOKIE_SECURE` | `false` | **`true`** | **Implemented but not tested against real infrastructure** (requires live HTTPS staging ingress). |
| `COOKIE_SAMESITE` | `lax` | `lax` (same-site proxy) or `none` (cross-site HTTPS) | **Implemented but not tested against real infrastructure.** Same-site deployment (`https://staging.urbasight.example` proxying `/api/*`) with `lax` is strongly recommended. |

### C. Database
| Variable | Default in Code | Required Staging Setting | Notes & Status |
|---|---|---|---|
| `DATABASE_URL` | `None` | `postgresql+psycopg://<user>:<url-encoded-pass>@<host>:5432/<staging_db>` | **Requires external credentials or services.** SQLite is explicitly rejected by `validate_postgres_url`. Must target PostgreSQL 17+ with PostGIS 3.7+. |

### D. Authentication, JWT & MFA Cryptography
| Variable | Default in Code | Required Staging Setting | Notes & Status |
|---|---|---|---|
| `JWT_SECRET_KEY` | `None` | Random secret (`>=32` chars, no placeholder markers) | **Requires external credentials or services.** Enforced by `validate_production_readiness()`. |
| `JWT_ALGORITHM` | `HS256` | `HS256` | **Implemented and tested** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | `60` (or stricter, e.g. `30`) | **Implemented and tested** |
| `MFA_ENCRYPTION_KEY` | `None` | Valid base64 Fernet key | **Requires external credentials or services.** Required for Officer/Admin TOTP enrollment & login; back up securely in secrets manager. |
| `MFA_CHALLENGE_EXPIRE_MINUTES` | `5` | `5` | **Implemented and tested** |
| `MFA_SETUP_EXPIRE_MINUTES` | `15` | `15` | **Implemented and tested** |
| `STEP_UP_WINDOW_MINUTES` | `10` | `10` | **Implemented and tested** |
| `ADMIN_INVITATION_EXPIRE_HOURS` | `24` | `24` | **Implemented and tested** |

### E. File Storage & Upload Limits
| Variable | Default in Code | Required Staging Setting | Notes & Status |
|---|---|---|---|
| `EVIDENCE_STORAGE_DIR` | `./storage/evidence` | `/var/lib/urbasight/storage/evidence` (persistent encrypted volume) | **Implemented and tested** (local disk); **Requires external credentials or services** for staging mount/object storage. |
| `OFFICER_DOC_STORAGE_DIR` | `./storage/officer_documents` | `/var/lib/urbasight/storage/officer_documents` (persistent encrypted volume) | **Implemented and tested** (local disk); **Requires external credentials or services** for staging mount/object storage. |
| `MAX_EVIDENCE_UPLOAD_BYTES` | `10485760` (10 MB) | `10485760` | **Implemented and tested** |
| `MAX_OFFICER_DOC_UPLOAD_BYTES` | `5242880` (5 MB) | `5242880` | **Implemented and tested** |

### F. SMTP Email Delivery
| Variable | Default in Code | Required Staging Setting | Notes & Status |
|---|---|---|---|
| `SMTP_HOST` | `None` | Real staging SMTP host | **Requires external credentials or services** / **Blocked by infrastructure availability** locally. |
| `SMTP_PORT` | `587` | `587` (STARTTLS) | **Requires external credentials or services** |
| `SMTP_USERNAME` | `None` | Staging SMTP username | **Requires external credentials or services** |
| `SMTP_PASSWORD` | `None` | Staging SMTP password | **Requires external credentials or services** |
| `SMTP_FROM_EMAIL` | `None` | Verified sender identity (e.g., `noreply-staging@urbasight.example`) | **Requires external credentials or services** |
| `SMTP_USE_TLS` | `true` | **`true`** | **Implemented but not tested against real infrastructure.** When SMTP is unconfigured and `ENVIRONMENT=production`, `email_service.py` safely returns `DELIVERY_UNAVAILABLE` with `dev_url=None`. |

### G. Rate Limiting
| Variable | Default in Code | Required Staging Setting | Notes & Status |
|---|---|---|---|
| `RATE_LIMIT_ENABLED` | `true` | **`true`** | **Implemented and tested** (single-process in-memory sliding window). |
| `AUTH_RATE_LIMIT_PER_MINUTE` | `120` | `60` | **Implemented and tested** |
| `MFA_RATE_LIMIT_PER_MINUTE` | `20` | `15` | **Implemented and tested** |
| `REDIS_URL` *(planned)* | Not yet in `config.py` | `rediss://:<pass>@<host>:6379/0` | **Documented but not implemented** / **Blocked by infrastructure availability** (required before scaling beyond 1 Uvicorn worker). |
