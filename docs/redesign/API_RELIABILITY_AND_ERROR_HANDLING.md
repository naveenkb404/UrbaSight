# UrbaSight — API Reliability & Error Handling (Stage F)

## Standardized HTTP Client (`src/api/httpClient.js`)
Refined to guarantee predictable, user-safe failure modes across all portals:

- **Cookie + CSRF Transport:** Always sends `credentials: 'include'` and attaches `X-CSRF-Token` from the `urbasight_csrf` cookie on mutating verbs (`POST`, `PUT`, `PATCH`, `DELETE`). Never stores tokens in `localStorage` or `sessionStorage`.
- **Status Code Normalization (`normalizeServerDetail`):**
  - `401`: Emits `urbasight:session-expired` for non-auth paths so `AuthContext` clears authenticated UI state cleanly once without redirect loops.
  - `403`: Preserves meaningful server permission/jurisdiction denial details and extracts `X-Step-Up-Required: true` for administrator step-up prompts.
  - `404` / `409`: Preserves backend conflict/missing-record messages.
  - `422`: Formats FastAPI/Pydantic validation arrays into readable field-level errors.
  - `429`: Displays rate-limit backoff guidance.
  - `5xx`: Masks raw stack traces and internal server details behind a safe user-facing fallback (preserving intentional `503` service-configuration notices when non-traceback).
  - Network failures (`status = 0`): Returns a clear connectivity error.
- **No Automatic Mutation Retries:** Non-idempotent requests are never auto-retried.
- **Request Cancellation (`AbortController`):** `apiFetchJson`, `projectsClient.js`, `useAuthorizedProjects`, `GovProjectsPage`, and `GovProjectDetailPage` cancel stale in-flight requests on unmount/navigation/filter change and ignore `AbortError` via `isAbortError(err)`.

## Project Detail Deduplication & Isolation
- `GovProjectDetailPage.jsx` reuses `dossier.assessment` from `GET /api/v1/explain-audit/projects/{id}` instead of making a redundant duplicate `GET /api/v1/risk-fusion/projects/{id}` call on initial load (reducing concurrent project-detail API calls from 9 to 8 while ensuring assessment/explanation version consistency).
- Every intelligence card is wrapped in `GovEngineErrorBoundary` with independent loading/error state so one failing engine cannot crash the workspace.

## Status
- **Implemented and verified** via `oxlint`, `vite build`, backend regression tests, and live Chrome QA.
