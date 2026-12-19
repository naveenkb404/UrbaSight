# UrbaSight — Database Schema (Phases 2–9)

* **Engine:** PostgreSQL 17.6 + PostGIS 3.7.0
* **Database:** `urbasight_db`
* **Alembic Head Revision:** `0007_risk_fusion_explain_audit`

---

## Migration History

1. `0001_initial_projects` — Creates foundational `projects` table.
2. `0002_create_users_table` — Creates `users` table with role check constraint and unique email index.
3. `0003_extend_projects_phase4` — Adds `contractor_name`, `implementing_authority`, `is_archived`, `archived_at`, `created_by_user_id` FK, and WGS84 latitude/longitude range checks.
4. `0004_add_postgis_location_geom` — Adds `location_geom geography(Point, 4326)`, backfills existing coordinates, creates GiST spatial index `ix_projects_location_geom`, and installs trigger `trg_projects_sync_location_geom`.
5. `0005_evidence_and_vision` — Creates `project_evidence`, `evidence_analyses`, `evidence_findings`, and `evidence_reviews` tables with cascading FKs, status/checksum/type constraints, and indexes.
6. `0006_phase8_indexes_sources` — Adds `ix_projects_contractor_name` and `ix_projects_implementing_authority` indexes on `projects` and creates `terrain_data_sources` registry table.
7. `0007_risk_fusion_explain_audit` — Creates versioned `risk_assessments`, `risk_assessment_signals`, `risk_signal_correlations`, and human `audit_reviews` tables.

---

## Tables

### `users`
* `id` (`INTEGER`, PK)
* `full_name` (`VARCHAR(150)`, NOT NULL)
* `email` (`VARCHAR(255)`, UNIQUE, INDEXED, NOT NULL, lowercase normalized)
* `hashed_password` (`VARCHAR(255)`, NOT NULL, Argon2id)
* `role` (`VARCHAR(32)`, INDEXED, NOT NULL, `CHECK (role IN ('admin', 'official', 'public'))`)
* `is_active` (`BOOLEAN`, NOT NULL, default `true`)
* `is_verified` (`BOOLEAN`, NOT NULL, default `false`)
* `created_at`, `updated_at`, `last_login` (`TIMESTAMPTZ`)

### `projects`
* Identifiers & Metadata: `id` (PK), `project_code` (`VARCHAR(32)`, UNIQUE, INDEXED), `project_name` (`VARCHAR(255)`), `description` (`TEXT`), `project_category` (`VARCHAR(120)`, INDEXED), `contractor_name` (`VARCHAR(255)`), `implementing_authority` (`VARCHAR(255)`)
* Geography & PostGIS:
  * `project_location` (`VARCHAR(255)`), `district` (`VARCHAR(100)`, INDEXED), `state` (`VARCHAR(100)`, INDEXED), `city` (`VARCHAR(100)`), `local_area` (`VARCHAR(120)`), `pincode` (`VARCHAR(16)`), composite index `ix_projects_state_district`
  * `latitude` (`NUMERIC(9, 6)`, `CHECK (-90..90)`), `longitude` (`NUMERIC(9, 6)`, `CHECK (-180..180)`)
  * `location_geom` (`geography(Point, 4326)`, GiST indexed `ix_projects_location_geom`, synced automatically via `trg_projects_sync_location_geom` with `(longitude, latitude)` ordering; `NULL` when coordinates are absent)
* Financials & Schedule:
  * `sanctioned_amount` (`NUMERIC(14, 2)`, `>= 0`), `expenditure_amount` (`NUMERIC(14, 2)`, `>= 0`)
  * `start_date` (`DATE`), `expected_completion_date` (`DATE`), `reported_progress` (`NUMERIC(5, 2)`, `0..100`), `project_status` (`VARCHAR(64)`, INDEXED)
* Archival & Provenance:
  * `is_archived` (`BOOLEAN`, INDEXED, default `false`), `archived_at` (`TIMESTAMPTZ`)
  * `created_by_user_id` (`INTEGER`, FK → `users.id` `ON DELETE SET NULL`, INDEXED)
  * `created_at`, `updated_at` (`TIMESTAMPTZ`)

### `project_evidence`
* `id` (`INTEGER`, PK), `evidence_uid` (`VARCHAR(40)`, UNIQUE, INDEXED)
* `project_id` (`INTEGER`, FK → `projects.id` `ON DELETE CASCADE`, INDEXED)
* `submitted_by_user_id` (`INTEGER`, FK → `users.id` `ON DELETE SET NULL`, INDEXED)
* `evidence_type` (`VARCHAR(48)`, CHECK allowed types), `title` (`VARCHAR(255)`), `notes` (`TEXT`)
* File & Integrity: `original_filename` (`VARCHAR(255)`), `stored_filename` (`VARCHAR(128)`, UNIQUE — never exposed in API), `mime_type` (`VARCHAR(100)`), `file_size_bytes` (`INTEGER`, `> 0`), `sha256_checksum` (`VARCHAR(64)`, INDEXED), `perceptual_hash` (`VARCHAR(32)`, INDEXED)
* Unverified EXIF Capture Metadata: `capture_timestamp` (`TIMESTAMPTZ`, nullable — distinct from `uploaded_at`), `capture_latitude` (`NUMERIC(9, 6)`), `capture_longitude` (`NUMERIC(9, 6)`)
* Lifecycle: `processing_status` (`UPLOADED | VALIDATED | PROCESSING | ANALYZED | FAILED`), `verification_status` (`PENDING_REVIEW | VERIFIED | REJECTED | NEEDS_FOLLOW_UP`), `is_archived` (`BOOLEAN`, default `false`), `archived_at`, `uploaded_at`, `updated_at` (`TIMESTAMPTZ`)

### `evidence_analyses`
* `id` (`INTEGER`, PK), `evidence_id` (`INTEGER`, FK → `project_evidence.id` `ON DELETE CASCADE`, INDEXED)
* `pipeline_status` (`COMPLETED | FAILED`), `image_quality` (`GOOD | ACCEPTABLE | LOW_QUALITY | UNUSABLE | NOT_APPLICABLE`), `quality_score` (`NUMERIC(5, 2)`), `quality_explanation` (`TEXT`)
* Metrics: `image_width`, `image_height` (`INTEGER`), `blur_score`, `brightness_mean`, `contrast_std` (`NUMERIC(10, 4)`)
* Structured Metadata: `exif_metadata` (`JSONB`), `predicted_category` (`VARCHAR(80)`), `classification_confidence` (`NUMERIC(5, 4)`), `model_info` (`VARCHAR(160)`), `classification_explanation` (`TEXT`), `comparison_summary` (`JSONB`), `pipeline_stages` (`JSONB`), `error_message` (`TEXT`), `analyzed_at` (`TIMESTAMPTZ`)

### `evidence_findings`
* `id` (`INTEGER`, PK), `evidence_id` (`INTEGER`, FK → `project_evidence.id` `ON DELETE CASCADE`, INDEXED), `analysis_id` (`INTEGER`, FK → `evidence_analyses.id` `ON DELETE CASCADE`, INDEXED)
* `finding_code` (`VARCHAR(80)`, INDEXED), `severity` (`INFO | LOW | MEDIUM | HIGH`), `title` (`VARCHAR(255)`), `explanation` (`TEXT`), `supporting_metrics` (`JSONB`), `created_at` (`TIMESTAMPTZ`)

### `evidence_reviews`
* `id` (`INTEGER`, PK), `evidence_id` (`INTEGER`, FK → `project_evidence.id` `ON DELETE CASCADE`, INDEXED), `reviewer_user_id` (`INTEGER`, FK → `users.id` `ON DELETE SET NULL`, INDEXED)
* `decision` (`VERIFIED | REJECTED | NEEDS_FOLLOW_UP`), `review_notes` (`TEXT`), `reviewed_at` (`TIMESTAMPTZ`)

### `terrain_data_sources`
* `id` (`INTEGER`, PK), `provider_name` (`VARCHAR(160)`, NOT NULL), `dataset_identifier` (`VARCHAR(160)`, UNIQUE, INDEXED, NOT NULL)
* `data_category` (`VARCHAR(48)`, INDEXED, `CHECK IN ('DEM', 'ADMIN_BOUNDARY', 'GEO_REFERENCE', 'ENVIRONMENTAL')`)
* `spatial_resolution` (`VARCHAR(80)`), `coordinate_reference_system` (`VARCHAR(64)`, default `'EPSG:4326'`), `coverage_description` (`VARCHAR(255)`)
* `reliability_level` (`VARCHAR(48)`, `CHECK IN ('AUTHORITATIVE', 'ESTABLISHED_PUBLIC', 'PRELIMINARY', 'UNAVAILABLE')`), `notes` (`TEXT`)
* `is_active` (`BOOLEAN`, INDEXED, default `true`), `last_retrieved_at`, `created_at`, `updated_at` (`TIMESTAMPTZ`)

### `risk_assessments`
* `id` (`INTEGER`, PK), `assessment_uid` (`VARCHAR(48)`, UNIQUE, INDEXED), `project_id` (`INTEGER`, FK → `projects.id` `ON DELETE CASCADE`, INDEXED)
* `version_number` (`INTEGER`), `scoring_config_version` (`VARCHAR(32)`), `triggered_by_user_id` (`INTEGER`, FK → `users.id` `ON DELETE SET NULL`, INDEXED)
* Scores & Metrics: `overall_risk_score` (`NUMERIC(5, 2)`, nullable, `0..100`), `risk_classification` (`INSUFFICIENT_DATA | LOW | MODERATE | HIGH | CRITICAL`), `confidence_score` (`NUMERIC(5, 2)`), `confidence_level` (`LOW | MODERATE | HIGH`), `data_coverage_pct` (`NUMERIC(5, 2)`), `evidence_verification_pct` (`NUMERIC(5, 2)`, nullable)
* Structured Details (`JSONB`): `available_dimensions`, `unavailable_dimensions`, `dimension_scores`, `contributing_engines`, `missing_information`, `duplicate_signals_excluded`, `recommended_priorities`, `methodology_summary`
* Lifecycle: `is_latest` (`BOOLEAN`, INDEXED, default `true`), `assessed_at` (`TIMESTAMPTZ`)

### `risk_assessment_signals`
* `id` (`INTEGER`, PK), `assessment_id` (`INTEGER`, FK → `risk_assessments.id` `ON DELETE CASCADE`, INDEXED), `project_id` (`INTEGER`, FK → `projects.id` `ON DELETE CASCADE`, INDEXED)
* `signal_id` (`VARCHAR(80)`), `source_engine` (`PROJECT_PULSE | FAIR_COST | GEO_TEMPORAL | VISION_VERIFY | NETWORK_GUARD | TERRA_VERIFY`), `dimension` (`VARCHAR(40)`), `finding_type` (`VARCHAR(120)`), `severity` (`INSUFFICIENT_DATA | INFO | LOW | MEDIUM | HIGH | CRITICAL`), `confidence` (`NUMERIC(5, 4)`, nullable), `evidence_quality` (`VERIFIED_EVIDENCE | ANALYTICAL_OBSERVATION | UNVERIFIED_OBSERVATION | INSUFFICIENT_INFORMATION`)
* `observation`, `explanation` (`TEXT`), `supporting_references`, `data_completeness` (`JSONB`), `is_verified`, `requires_human_review`, `is_duplicate_excluded` (`BOOLEAN`), `duplicate_reason` (`TEXT`, nullable), `source_timestamp` (`TIMESTAMPTZ`)

### `risk_signal_correlations`
* `id` (`INTEGER`, PK), `assessment_id` (`INTEGER`, FK → `risk_assessments.id` `ON DELETE CASCADE`, INDEXED)
* `correlation_code` (`VARCHAR(80)`), `title` (`VARCHAR(255)`), `severity` (`VARCHAR(24)`), `source_engines` (`JSONB`), `signal_ids` (`JSONB`), `rationale`, `interpretation` (`TEXT`), `created_at` (`TIMESTAMPTZ`)

### `audit_reviews`
* `id` (`INTEGER`, PK), `project_id` (`INTEGER`, FK → `projects.id` `ON DELETE CASCADE`, INDEXED), `assessment_id` (`INTEGER`, FK → `risk_assessments.id` `ON DELETE SET NULL`, INDEXED)
* `reviewer_user_id` (`INTEGER`, FK → `users.id` `ON DELETE SET NULL`, INDEXED), `reviewer_name` (`VARCHAR(150)`), `reviewer_role` (`VARCHAR(32)`)
* `review_status` (`PENDING_REVIEW | UNDER_INVESTIGATION | ADDITIONAL_INFORMATION_REQUIRED | REVIEWED | CLOSED`), `rationale` (`TEXT`), `investigation_notes` (`TEXT`, nullable), `flagged_finding_ids` (`JSONB`), `requested_documentation` (`TEXT`, nullable), `created_at`, `updated_at` (`TIMESTAMPTZ`)
