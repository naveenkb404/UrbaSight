# UrbaSight — Staging Database & Backup Guide

**Verified Local Baseline:**
- PostgreSQL `17.6` (`postgresql-x64-17`, port `5432`)
- PostGIS `3.7.0`
- Database: `urbasight_db`
- Current Alembic Revision: `0010_admin_invitations_step_up` (head)
- Permanent Administrator: `id=1` (`admin@urbasight.gov.in`, `role=admin`, `is_active=True`, `is_verified=True`) — **preserved intact**
- Separate PostgreSQL `19` (`postgresql-x64-19`, port `5433`) — **untouched**

---

## 1. Migration Inventory (`Implemented and tested`)

All 10 Alembic revisions form a linear, verified chain up to `0010_admin_invitations_step_up`:
1. `0001_initial_projects_table` — Base `projects` table & PostGIS readiness
2. `0002_create_users_table` — `users` table & RBAC roles
3. `0003_project_management_fields` — Project lifecycle/archival/metadata fields
4. `0004_geotemporal_postgis_geometry` — PostGIS spatial geometry columns & spatial index
5. `0005_evidence_vision_verify` — `project_evidence`, `evidence_analysis`, `evidence_findings`, `evidence_reviews`
6. `0006_terrain_data_sources` — `terrain_data_sources` for TerraVerify AI
7. `0007_risk_fusion_explain_audit` — `risk_assessments`, `risk_assessment_signals`, `risk_signal_correlations`, `audit_reviews`
8. `0008_citizen_workspace` — `citizen_preferences`, `citizen_saved_projects`
9. `0009_officer_verification_auth` — `officer_applications`, `officer_verification_documents`, `officer_application_reviews`, `user_mfa`, `mfa_recovery_codes`, `user_sessions`, `security_audit_logs`
10. `0010_admin_invitations_step_up` — `admin_invitations` and step-up MFA columns

---

## 2. Staging Database Initialization (`Requires external credentials or services`)

Never reuse the local developer database (`urbasight_db`) or a production database for staging.

1. **Create a dedicated least-privilege PostgreSQL 17+ role and database:**
   ```sql
   CREATE ROLE urbasight_staging_user WITH LOGIN PASSWORD '<STRONG_UNIQUE_PASSWORD>';
   CREATE DATABASE urbasight_staging_db OWNER urbasight_staging_user;
   ```
2. **Enable PostGIS in `urbasight_staging_db`:**
   ```sql
   \c urbasight_staging_db
   CREATE EXTENSION IF NOT EXISTS postgis;
   SELECT PostGIS_Full_Version();
   ```
3. **Run Alembic migrations from `backend/` using the staging `DATABASE_URL`:**
   ```bash
   alembic current
   alembic upgrade head
   alembic current  # Must confirm: 0010_admin_invitations_step_up (head)
   ```
4. **Bootstrap the initial Staging Administrator (never via SQL inserts):**
   ```bash
   python -m app.cli bootstrap-admin \
     --email staging-admin@urbasight.example \
     --full-name "Staging Administrator"
   ```
   Complete TOTP MFA enrollment immediately on first login and archive recovery codes securely.

---

## 3. Isolated Migration Rehearsal Policy (`Implemented and tested` discipline)

- Never run destructive migration tests (`downgrade`, drop, truncate, reseed) against `urbasight_db` or live staging/production databases.
- Always rehearse schema changes against an isolated temporary database (`urbasight_migration_rehearsal_db`) created from a sanitized backup or fresh schema, then drop the temporary database after verification.

---

## 4. Backup & Restore Procedure (`Documented but not implemented` automation in staging)

### Logical Backup (`pg_dump` custom format)
```bash
pg_dump \
  --host=<STAGING_PG_HOST> \
  --port=5432 \
  --username=urbasight_staging_user \
  --format=custom \
  --no-owner \
  --file="urbasight_staging_$(date -u +%Y%m%dT%H%M%SZ).dump" \
  urbasight_staging_db
```
- Encrypt backup artifacts at rest (KMS/AES-256) and never store database dumps inside the Git repository.
- Schedule daily logical backups plus continuous WAL archiving (PITR) for staging/production.

### Coordinated File Storage Backup
Database backups **MUST** be coordinated with encrypted backups of:
- `EVIDENCE_STORAGE_DIR` (project evidence images referenced by `project_evidence.stored_filename` and SHA-256 digests)
- `OFFICER_DOC_STORAGE_DIR` (private officer identity documents referenced by `officer_verification_documents.stored_filename`)
- `MFA_ENCRYPTION_KEY` (stored separately in secrets manager; required to decrypt `user_mfa.encrypted_secret` after restore)

### Restore Verification Drill (Isolated Restore DB)
```bash
createdb -h <HOST> -U postgres urbasight_restore_verify_db
psql -h <HOST> -U postgres -d urbasight_restore_verify_db -c "CREATE EXTENSION IF NOT EXISTS postgis;"
pg_restore -h <HOST> -U postgres --no-owner --dbname=urbasight_restore_verify_db urbasight_staging_<TIMESTAMP>.dump
psql -h <HOST> -U postgres -d urbasight_restore_verify_db -c "SELECT version_num FROM alembic_version; SELECT count(*) FROM users; SELECT count(*) FROM projects;"
```
Verify row counts, PostGIS spatial queries, and SHA-256 checksum integrity of sampled restored evidence files before declaring a backup valid.

---

## 5. Evidence & Document Retention Considerations (`Documented but not implemented`)
- `security_audit_logs` and `evidence_reviews` are append-only governance trails; archive older partitions to immutable cold storage rather than deleting rows in place.
- Officer verification identity documents contain sensitive PII; define a government-approved retention window and secure erasure workflow for rejected/expired applications while preserving non-PII audit metadata.
