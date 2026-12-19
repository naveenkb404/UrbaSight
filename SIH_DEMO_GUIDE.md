# UrbaSight — SIH Demonstration Guide

> **Synthetic Data Notice:** All demonstration records created by `seed-demo` are explicitly fictional and prefixed with `SIH-DEMO-` / `[SYNTHETIC DEMO]`. They do **not** represent authentic MPLADS or government project records. Risk indicators and anomalies prioritize human audit review and never constitute proof of corruption or fraud.

---

## 1. Demo Preparation & Reset Commands

Ensure PostgreSQL 17 (`urbasight_db`) is running and the permanent Administrator account exists (`admin@urbasight.gov.in`).

### Seed Synthetic Demo Dataset (Idempotent)
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.cli seed-demo --confirm-demo
```
* Refuses execution automatically when `ENVIRONMENT=production`.
* Safe to re-run: never creates duplicate projects, evidence, or reviews.
* Never modifies non-demo projects or the permanent Administrator account.

### Clean / Reset Demo Dataset
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.cli clean-demo --confirm-demo
```
* Deletes **only** `SIH-DEMO-%` projects, cascading assessments/reviews, and synthetic demo PNG files.

### Launch Local Stack for Live SIH Demo
* **Backend:** `cd backend; .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000`
* **Frontend:** `npm run dev` (opens `http://localhost:5173`)

---

## 2. Synthetic Demonstration Scenarios (12 Records)

| Code | Scenario | Key Attributes | Expected Engine Findings | Expected Risk Fusion & ExplainAudit |
|---|---|---|---|---|
| `SIH-DEMO-01` | Normal baseline project | 52% progress on schedule, ₹22L/₹42L spend, verified sharp photo | All 6 engines within normal tolerances; VisionVerify `CONSISTENT_WITH_REPORTED_PROGRESS` | **`LOW`** risk, `100%` verified evidence, routine monitoring recommendation |
| `SIH-DEMO-02` | Delayed infrastructure project | Past deadline (Sep 2025), 44% progress | ProjectPulse `OVERDUE` / `DELAYED` | Elevated `PROJECT_EXECUTION` dimension; recommends measurement book & EOT check |
| `SIH-DEMO-03` | Expenditure ahead of progress | 88% spend (₹52.8L/₹60L) vs 25% progress | FairCost `HIGH_UTILIZATION_LOW_PROGRESS` + ProjectPulse `PROGRESS_SPEND_DIVERGENCE` (deduplicated!) | `FINANCIAL_PROGRESS_CORRELATION`, duplicate excluded from double-counting |
| `SIH-DEMO-04` | Budget overrun / exhaustion | 118% utilization (₹59L/₹50L) | FairCost `COST_OVERRUN` (`HIGH_COST_ANOMALY`) | High `FINANCIAL` dimension; recommends voucher & revised sanction audit |
| `SIH-DEMO-05` | Incomplete evidence | 72% reported progress, 0 photos | VisionVerify `POTENTIAL_INCONSISTENCY` (`HIGH_REPORTED_PROGRESS_WITHOUT_VISUAL_EVIDENCE`) | Elevated `EVIDENCE_VERIFICATION`; recommends georeferenced site photos |
| `SIH-DEMO-06` | Inconsistent evidence quality | 82% progress, 1 dark unusable unverified frame | VisionVerify `UNUSABLE`/`LOW_QUALITY`, `PENDING_REVIEW` | Elevated `EVIDENCE_VERIFICATION`, low confidence; recommends replacement photos |
| `SIH-DEMO-07` | **Multi-Signal Flagship Showcase** | Overrun (₹144L/₹120L), overdue, concentrated contractor+authority, ~11m from `SIH-DEMO-11`, duplicate unverified photos | Triggers **all 6 engines**, exact checksum duplicate, 4 cross-engine correlations, seeded human review (`UNDER_INVESTIGATION`) | **`HIGH` / `CRITICAL`**, separated confidence & coverage, ExplainAudit timeline + human review |
| `SIH-DEMO-08` | Concentrated contractor & authority #2 | Mysuru road, same contractor & authority as `07`/`09`/`11`, overdue + overrun | NetworkGuard `HIGH_CONTRACTOR_PROJECT_CONCENTRATION`, `REPEATED_CONTRACTOR_AUTHORITY_ASSOCIATION`, `FINANCIAL_ANOMALY_CLUSTER`, `DELAYED_PROJECT_NETWORK` | High `NETWORK_RELATIONSHIPS`, `FINANCIAL`, `PROJECT_EXECUTION` |
| `SIH-DEMO-09` | Multi-district footprint #3 | Mandya road, 3rd district for same contractor & authority | NetworkGuard `MULTI_DISTRICT_CONTRACTOR_CONCENTRATION` | Highlights multi-district supervision verification |
| `SIH-DEMO-10` | Coordinate inconsistency | `(0.0, 0.0)` Null Island GPS | TerraVerify `GEOGRAPHICALLY_IMPLAUSIBLE_COORDINATES` | Elevated `GEOGRAPHICAL` dimension; recommends GPS verification |
| `SIH-DEMO-11` | Near-duplicate location + metadata conflict | ~11m from `SIH-DEMO-07`, conflicting district (`Ramanagara` vs `Bengaluru Urban`) | TerraVerify `DUPLICATE_OR_NEAR_DUPLICATE_PROJECT_LOCATION` + `PROJECT_LOCATION_METADATA_INCONSISTENCY`; GeoTemporal proximity | Deduplicates GeoTemporal/TerraVerify proximity overlap; recommends boundary audit |
| `SIH-DEMO-12` | Insufficient information | ₹0 budget, no dates, no coords, no contractor/authority, no evidence | `INSUFFICIENT_DATA` across missing dimensions | **`INSUFFICIENT_DATA`** (`overall_risk_score: null`, NOT falsely scored as Low Risk) |

---

## 3. Recommended 14-Step SIH Presentation Sequence

1. **Problem Statement:** Fragmented infrastructure monitoring across budgets, schedules, field photos, geography, and contractor networks.
2. **Executive Dashboard (`DashboardView`):** Show live six-engine Risk Fusion portfolio summary distinguishing `ASSESSED`, `HIGH/CRITICAL`, and `INSUFFICIENT_DATA` projects.
3. **Select Flagship Project (`SIH-DEMO-07`):** Open Project Intelligence dossier showing separated Risk Score, Confidence, Coverage %, and 6 Risk Dimensions.
4. **ProjectPulse AI:** Demonstrate deterministic schedule slippage and overdue forecast.
5. **FairCost AI:** Show ₹144L vs ₹120L budget overrun and category peer benchmarking.
6. **GeoTemporal AI:** Show PostGIS WGS84 proximity radar, clusters, and district risk concentration.
7. **VisionVerify AI (`EvidenceWorkflowView`):** Show SHA-256 duplicate detection, unverified EXIF disclaimer, and mandatory human review (`SIH-DEMO-01` verified vs `SIH-DEMO-07` pending).
8. **NetworkGuard AI (`RiskInvestigationView`):** Interact with the live SVG relationship graph showing `Synthetic Apex Civic Infra Consortium` across 3+ districts and repeated authority pairings.
9. **TerraVerify AI (`GeoTemporalView -> TerraVerify AI` & `ProjectMapView`):** Show `(0,0)` implausible coordinate (`SIH-DEMO-10`), ~11m near-duplicate conflict (`SIH-DEMO-11`), and transparent `INSUFFICIENT_TERRAIN_DATA` provenance (no fabricated elevation).
10. **Unified Risk Fusion:** Highlight how duplicate observations are excluded from double-counting while genuine cross-engine correlations are surfaced.
11. **ExplainAudit AI (`ExplainAuditView`):** Walk through *Why Flagged*, dimension weights/contributions, missing information, and signal-linked recommendations.
12. **Human Review & Timeline:** Submit a live human review decision (`REVIEWED` / `UNDER_INVESTIGATION`), show it appears on the chronological timeline as `HUMAN_REVIEWER`, and prove the automated Risk Fusion score remains unaltered.
13. **Public Transparency (`PublicPortalView` & `ProjectMapView` logged out):** Log out and show that citizens see public project progress and aggregate GIS coverage while contractor names, private evidence, and internal audit findings remain protected (`401`/`403`).
14. **Governance Principle:** Emphasize deterministic, offline-capable, explainable decision support for human auditors — never automated accusations of fraud.

---

## 4. Demo Recovery Checklist (If Reset Needed During Presentation)

1. Verify backend health: `curl http://127.0.0.1:8000/health/db` → `{"status":"healthy","database":"connected"}`.
2. Reset demo records cleanly: `python -m app.cli clean-demo --confirm-demo` then `python -m app.cli seed-demo --confirm-demo`.
3. Refresh browser (`Ctrl+Shift+R`) and sign in with the Administrator account.
4. Confirm zero external internet/LLM API dependencies are required for any step.
