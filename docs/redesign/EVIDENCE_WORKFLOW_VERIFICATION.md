# UrbaSight — Populated Evidence Workflow Verification (Stage G)

**Target Capability:** End-to-end Evidence Upload → VisionVerify AI Analysis → Never-Auto-Approve Invariant → Authorized Private `blob:` Preview → Human Verification Review → Project Detail Timeline Reflection → RBAC Enforcement.  
**Test Project:** Disposable QA fixture `STGG-QA-01` (`Pune Swargate Stormwater Culvert`, Pune, Maharashtra — `id=977`, cleaned up after verification).  
**Test Evidence Artifact:** Valid PNG photograph (`stageg_site_inspection.png`, `2192 bytes`, `image/png`, `640×480px`, `evidence_type=progress_photo`, evidence `id=278`, deleted from DB and `backend/storage/evidence/` after verification).

---

## 1. Execution Method Transparency

- **Multipart Upload (`POST /api/v1/evidence/projects/977/upload`):** The Chrome DevTools MCP server blocks all local disk file paths in `upload_file` (`Access denied: path is not within any of the configured workspace roots`). Therefore, the authenticated multipart upload (with full officer login, TOTP MFA verification, HttpOnly session cookie, and `X-CSRF-Token` header) was executed directly against the live running FastAPI backend (`http://127.0.0.1:8000`) via HTTPX **and** independently verified in automated Pytest (`test_stage_g_evidence_workflow_e2e_human_review_and_authorization`).
- **Interactive UI Workflow (Steps 2–6):** Executed **100% live in Google Chrome** on `/gov/evidence?projectId=977` and `/gov/projects/977` as the authenticated, MFA-verified Pune Government Official (`stageg.qa.officer@example.com`).

---

## 2. Step-by-Step Verification Results

| Step | Action | Observed Result | Verdict |
|---|---|---|---|
| 1 | Multipart PNG upload (`POST /api/v1/evidence/projects/977/upload`) as Pune official | Returned `201 Created`, `id=278`, `verification_status=PENDING_REVIEW`, `mime_type=image/png`, `file_size_bytes=2192`, 64-char SHA-256 checksum persisted, `stored_filename` omitted from API response. | **PASS** |
| 2 | Load `/gov/evidence?projectId=977` in Chrome (`1440×900`) | Evidence `#278` rendered in Evidence Ledger with Processing = `Validated`, Human Status = **`Pending Review`**, KPI strip `TOTAL EVIDENCE: 1`, `HUMAN VERIFIED: 0`, `1 pending human review`. | **PASS** |
| 3 | Click **Analyze** (VisionVerify AI) in Chrome | `POST /api/v1/vision-verify/evidence/278/analyze` returned `200 OK`. UI rendered deterministic findings (`COMPLETED`, SHA-256 digest, Quality `Unusable` `25/100`, `640x480px`, `[HIGH] Image Quality Flagged as UNUSABLE`, `[INFO] No EXIF Capture Metadata Present`, `[INFO] Visual Classification: UNKNOWN`). | **PASS** |
| 4 | Verify **Never Auto-Approve** Human-in-the-Loop Invariant | After VisionVerify completion, Processing changed to `Analyzed` while Human Status **remained `Pending Review`** (`HUMAN VERIFIED: 0`, `1 pending human review`). | **PASS** |
| 5 | Click **Preview** in Chrome (Authorized Binary Retrieval) | `GET /api/v1/evidence/278/file` returned `200 OK` with `Content-Type: image/png`, `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`. Modal `Authorized Preview — stageg_site_inspection.png` rendered image via authenticated `blob:` URL cleanly. | **PASS** |
| 6 | Submit Human Verification Review (`Verified` + note) in Chrome | Displayed `"Human verification decision recorded in audit history."`, KPI updated to `HUMAN VERIFIED: 1` (`0 pending human review`), ledger status updated to **`Verified`**, and `Human Review History (1)` recorded the reviewer note. | **PASS** |
| 7 | Navigate to `/gov/projects/977` in Chrome | `4. VisionVerify AI` card updated to **`1 Item(s)`**, provenance badge **`Human-Reviewed Finding`**, `Verified: 1`, `Pending Review: 0`, `Follow-Up / Rejected: 0`. `Project Audit, Evidence & Assessment Timeline` listed both `Evidence Uploaded` and `Evidence Verification Decision: VERIFIED`. | **PASS** |
| 8 | Cross-Role & Cross-Jurisdiction Access Control (`GET /api/v1/evidence/{id}/file`) | Verified in `test_stage_g_evidence_workflow_e2e_human_review_and_authorization`: Anonymous -> `401 Unauthorized`; Public Citizen -> `403 Forbidden`; Out-of-jurisdiction Jaipur Official -> `403 Forbidden`. | **PASS** |
| 9 | Post-QA Cleanup & Physical File Deletion | Deleted evidence `#278`, DB rows, and `1` physical stored binary via `get_evidence_storage().delete(stored_filename)`. Verified `0` QA projects and `0` QA evidence rows remain in `urbasight_db`. | **PASS** |
