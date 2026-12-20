# UrbaSight — Stage C Privacy, Document Handling & Security Architecture

**Document Scope:** Stage C Officer Verification, TOTP MFA, Session Management, and Security Audit Logging.  
**Notice:** This document describes technical security controls implemented in the UrbaSight codebase. It does **not** constitute formal legal advice or statutory/regulatory compliance certification.

---

## 1. Identity Information Collected During Officer Onboarding

| Field | Purpose | Minimality Justification |
|---|---|---|
| `full_name` | Verify applicant identity against official documentation | Required to match ID card & appointment proof |
| `official_email` | Official communication, account login, and institutional domain check | Required unique identity key |
| `contact_number` | Secondary administrative verification contact | Optional/verified contact for review clarification |
| `designation` & `department` | Validate official authority and departmental mandate | Required to assess eligibility |
| `office_location`, `state`, `district`, `jurisdiction_area` | Establish administrative jurisdiction for project-scoping RBAC | Enforces least-privilege project access |
| `employee_id` | Institutional cross-check reference | Optional identifier provided on appointment records |
| Verification documents (`official_id_card`, `employment_proof`, `authorization_letter`) | Evidence of official appointment for human administrator review | Minimum set needed to prevent unauthorized civic/gov impersonation |

No biometric data, Aadhaar numbers, financial account numbers, or personal residential addresses are collected.

---

## 2. Private Document Storage & Access Control

- **Isolated Logical Namespace:** Stored under `OFFICER_DOC_STORAGE_DIR` (default `backend/storage/officer_documents/`), completely separate from public frontend assets and from `backend/storage/evidence/`.
- **Git Exclusion:** Entire `backend/storage/` directory is ignored via `.gitignore`.
- **Upload Hardening:**
  - Allowed formats strictly limited to PDF, JPEG, PNG, and WebP.
  - Verified against BOTH declared MIME type and binary file magic bytes (plus Pillow image validation for raster files).
  - Enforced size ceiling (`MAX_OFFICER_DOC_UPLOAD_BYTES`, default 5 MB per document).
  - Server-generated random hex filenames (`<32-hex>.<ext>`) with strict regex & `Path.resolve()` traversal guards.
  - SHA-256 checksum recorded for integrity verification.
  - Storage filesystem paths are **never** returned in any API response.
- **Authorization & Audit:**
  - No static file serving or predictable URLs.
  - Only authenticated `admin` accounts may stream a verification document via `GET /api/v1/admin/officer-applications/{application_id}/documents/{document_id}` with `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`, and `Content-Disposition: attachment`.
  - Every document download writes an append-only `OFFICER_DOCUMENT_ACCESSED` record in `security_audit_logs`.
  - Applicants can inspect only their own submission metadata and applicant-facing status updates (never internal administrator review notes).

---

## 3. Review Decisions & Retention Policy

- Every status transition (`PENDING_APPROVAL`, `UNDER_REVIEW`, `ADDITIONAL_INFORMATION_REQUIRED`, `APPROVED`, `REJECTED`, `SUSPENDED`) is persisted in `officer_application_reviews` with `previous_status`, `new_status`, `acting_admin_id`, `reason`, `applicant_message`, and `created_at`.
- **Target Retention Policy (Operational Guidance):**
  - Verification documents for **rejected** applications should be purged after a defined dispute window (e.g., 90 days) while retaining the non-PII review audit record.
  - Verification documents for **approved** officers should be retained while active and scheduled for archival/deletion upon account termination according to institutional retention rules.
  - Automated scheduled purging is not yet enabled in Stage C and should be configured operationally in deployment (Stage D/production operations).

---

## 4. TOTP MFA Secret & Recovery Code Protection

- **RFC 6238 TOTP (`pyotp`):** 6-digit SHA-1 codes, 30-second interval, ±1 step window tolerance (`valid_window=1`).
- **Encryption at Rest:** TOTP secrets are encrypted with `cryptography.fernet.Fernet` using `MFA_ENCRYPTION_KEY` before persistence in `user_mfa.encrypted_secret`. If `MFA_ENCRYPTION_KEY` is missing or invalid, MFA operations fail safely (`503`) rather than storing plaintext.
- **Zero External QR Exposure:** Enrollment QR codes are rendered locally as inline SVG data URIs using `qrcode` — secrets are never transmitted to external QR web services.
- **Replay Prevention:** `user_mfa.last_used_totp_step` records the exact 30-second time step of each accepted TOTP verification and rejects any replay within the same or earlier time step.
- **Recovery Codes:** 8 cryptographically random codes generated via `secrets.token_hex` / `secrets.choice`, shown **only once** at enrollment or authorized regeneration, stored solely as Argon2id hashes in `mfa_recovery_codes`, and marked `used_at` atomically on single use.
- **MFA Reset:** Officers cannot disable MFA by editing their profile. Only an authorized administrator (`POST /api/v1/admin/users/{user_id}/mfa/reset`) may reset MFA, which revokes active sessions and logs an `MFA_RESET` audit event.

---

## 5. Session Lifecycle & CSRF Protection

- **Server-Managed Persistence:** Every authenticated login creates a `user_sessions` record with unique `jti`, `user_id`, `mfa_verified`, `created_at`, `expires_at`, `last_activity_at`, `revoked_at`, and truncated `user_agent` / client IP. Raw tokens are never stored.
- **Cookie + CSRF Protection:** Browser authentication uses `HttpOnly`, `SameSite=Lax`, `Secure` (configurable; mandatory in production) cookie `urbasight_session` paired with a readable double-submit CSRF cookie (`urbasight_csrf`) validated against the `X-CSRF-Token` request header on all state-changing cookie-authenticated requests.
- **Immediate Revocation:** Logout, session revocation, account deactivation, officer suspension, and MFA reset immediately mark `user_sessions.revoked_at` and advance `users.sessions_invalidated_before`, blocking any previously issued token immediately.

---

## 6. Append-Only Security Audit Logging

- Persisted in `security_audit_logs` (`event_type`, `actor_user_id`, `target_user_id`, `target_application_id`, `outcome`, `reason`, `metadata_json`, `request_id`, `ip_address`, `created_at`).
- No update or delete API endpoints exist for audit logs.
- Passwords, JWTs, TOTP secrets, recovery codes, and document binary payloads are strictly excluded from audit records and application logs.

---

## 7. Rate Limiting Scope & Known Limitations

- Sliding-window rate limiting is enforced on login, official login, registration, officer application submission, MFA verification/confirmation/recovery, and admin review actions.
- **Known Limitation:** The current rate limiter uses an in-memory per-process sliding window (`backend/app/core/rate_limit.py`). In multi-worker or multi-instance production deployments, this must be backed by a shared store (e.g., Redis) to provide distributed protection.
