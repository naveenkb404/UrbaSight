# UrbaSight — PostgreSQL 17 & PostGIS Backup and Recovery Guide

Target database: `urbasight_db` on PostgreSQL 17.6 (`localhost:5432`) with PostGIS 3.7.0.
> **Important:** Never target or interfere with separate PostgreSQL instances (e.g., PostgreSQL 19 on port `5433`).

---

## 1. Custom-Format Backup (`pg_dump -Fc`)

Create a compressed, restorable custom-format backup (prompts securely for password via `-W` or `PGPASSWORD` in a secured shell):

```powershell
& "C:\Program Files\PostgreSQL\17\bin\pg_dump.exe" `
  -h localhost -p 5432 -U postgres -W `
  -Fc -f "urbasight_db_$(Get-Date -Format 'yyyyMMdd_HHmmss').dump" `
  urbasight_db
```

Also back up the isolated evidence storage directory (`backend/storage/evidence/` or `/var/lib/urbasight/evidence`) alongside every database snapshot so file checksums remain synchronized with `project_evidence` records.

---

## 2. Backup Verification (List Contents Without Restoring)

```powershell
& "C:\Program Files\PostgreSQL\17\bin\pg_restore.exe" -l urbasight_db_backup.dump | Select-Object -First 30
```

---

## 3. Restore Procedure (Into a Clean Target Database)

Never overwrite a live database without taking a fresh pre-restore snapshot first.

```powershell
# 1. Create target database and enable PostGIS
& "C:\Program Files\PostgreSQL\17\bin\psql.exe" -h localhost -p 5432 -U postgres -d postgres -c "CREATE DATABASE urbasight_db_restored;"
& "C:\Program Files\PostgreSQL\17\bin\psql.exe" -h localhost -p 5432 -U postgres -d urbasight_db_restored -c "CREATE EXTENSION IF NOT EXISTS postgis;"

# 2. Restore custom-format dump
& "C:\Program Files\PostgreSQL\17\bin\pg_restore.exe" `
  -h localhost -p 5432 -U postgres -W `
  -d urbasight_db_restored --no-owner --no-privileges `
  urbasight_db_backup.dump
```

---

## 4. Pre-Migration Backup Precautions

Before running `alembic upgrade head` in staging or production:
1. Run `pg_dump -Fc` and verify dump file size > 0 and `pg_restore -l` succeeds.
2. Record current revision via `alembic current`.
3. Run `alembic upgrade head` in a maintenance window or blue-green cutover.
4. Verify `/health/db` returns `200` and inspect `alembic current`.
5. If rollback is required, execute `alembic downgrade <previous_revision>` or restore the pre-migration dump.

---

## 5. Recovery Verification Checklist

- [ ] `SELECT version_num FROM alembic_version;` matches expected head (`0007_risk_fusion_explain_audit`).
- [ ] `SELECT PostGIS_Version();` confirms PostGIS 3.7 active.
- [ ] `SELECT count(*) FROM users WHERE role = 'admin' AND is_active = true;` confirms Administrator account intact.
- [ ] `GET /health/db` returns HTTP `200`.
- [ ] Evidence files in storage match `project_evidence.sha256_checksum`.

*Phase 10 Rehearsal Status:* **VERIFIED** locally on PostgreSQL 17.6 using an isolated temporary database (`pg_dump -Fc` `62,914` bytes → `pg_restore` exit code `0` → verified `0007_risk_fusion_explain_audit`, PostGIS `3.7`, 15 tables, and `admin_count = 1`, followed by clean removal of the temporary DB).
