# UrbaSight — Application & Route Architecture Proposal (Stage A)

UrbaSight transitions from a single shared audience switcher into **three distinct, role-appropriate product experiences** built on the Civic Light Design System (`#FFFFFF` / `#F8FAFC` / Civic Teal `#0D9488` / Plus Jakarta Sans), while reusing 100% of existing Phase 1–10 backend APIs and analytical engines.

---

## 1. Three Product Experiences

### A. Public Experience (Anonymous — Zero Login Friction)
* **Audience:** General public, journalists, researchers, civic observers.
* **Capabilities:** Browse editorial civic transparency homepage, discover active public infrastructure projects by locality/category/status, explore the public geospatial map, inspect public-safe project details (sanctioned budget, expenditure, reported progress, timeline condition), and optionally register as a Citizen or apply as a Government Official.
* **Strict Data Boundary:** Only `/api/v1/projects/public*`, `/api/v1/project-pulse/public/*`, `/api/v1/fair-cost/public/*`, `/api/v1/geotemporal/public/*`, and `/api/v1/terra-verify/public/*`. Never exposes contractor names, private evidence, Risk Fusion scores, NetworkGuard graphs, or ExplainAudit notes.

### B. Citizen Experience (Authenticated `public` Role)
* **Audience:** Registered local citizens wanting personalized civic transparency.
* **Capabilities:** Everything in Public + personalized locality preferences (state/district/city/pincode), saved/bookmarked projects watchlist, project milestone/status alerts, and citizen profile management.
* **Strict Data Boundary:** Backend enforces `public` role — citizens remain strictly blocked (`403 Forbidden`) from all government analytical engines, evidence vaults, Risk Fusion, ExplainAudit, and admin endpoints.

### C. Government Experience (Authenticated & Approved `official` and `admin` Roles)
Two cleanly separated workspaces sharing a crisp Civic Light sidebar shell:

1. **Government Official Workspace (`/gov/*`)**
   * Portfolio Risk Fusion Dashboard, Project Dossiers, ProjectPulse AI, FairCost AI, GeoTemporal AI, TerraVerify AI, NetworkGuard AI, VisionVerify Evidence Workflow, Risk Investigation, and ExplainAudit AI (scoped by backend to own/unassigned authorized projects).
2. **Administrator Console (`/admin/*`)**
   * Full portfolio oversight + User Account Management, Officer Application Review & Approval Queue, Administrator Invitation Management, Project Registry & Archival, Security Audit Logs, and System Health.

---

## 2. Proposed URL Route Architecture

| Experience | Route Path | Access Policy | Primary View / Module |
|---|---|---|---|
| **Public** | `/` | Public | Civic Landing Page (search, impact summary, featured projects) |
| **Public** | `/projects` | Public | Public Project Discovery Directory (search, district/category filters) |
| **Public** | `/projects/:projectId` | Public | Public Project Transparency Detail (public budget/progress/map) |
| **Public** | `/map` | Public | Public Infrastructure Transparency Map |
| **Public Auth** | `/login` | Public | Unified Sign-In (+ TOTP MFA challenge step when required) |
| **Public Auth** | `/register` | Public | Optional Citizen Registration |
| **Public Auth** | `/official/apply` | Public | Government Official Verification Application & Document Upload |
| **Public Auth** | `/official/status` | Public / Applicant Token | Officer Application Status Tracker |
| **Public Auth** | `/admin/accept-invite/:token` | Invite Token | Invited Administrator Account Activation + Mandatory MFA Setup |
| **Citizen** | `/citizen` | `public` (auth) | Personalized Citizen Home (locality feed + saved summary) |
| **Citizen** | `/citizen/saved` | `public` (auth) | Saved / Watchlisted Projects |
| **Citizen** | `/citizen/alerts` | `public` (auth) | Locality & Project Milestone Alerts |
| **Citizen** | `/citizen/profile` | `public` (auth) | Citizen Profile & Locality Preferences |
| **Government Official** | `/gov/dashboard` | `official`, `admin` | Unified Risk Fusion Executive Dashboard |
| **Government Official** | `/gov/projects` | `official`, `admin` | Authorized Project Portfolio & Dossiers |
| **Government Official** | `/gov/projects/:projectId` | `official`, `admin` | Project Intelligence Dossier (6-Dimension Risk Fusion + all 6 engines) |
| **Government Official** | `/gov/risk` | `official`, `admin` | Risk Investigation Console + NetworkGuard AI |
| **Government Official** | `/gov/geotemporal` | `official`, `admin` | GeoTemporal AI + TerraVerify AI Workspace |
| **Government Official** | `/gov/faircost` | `official`, `admin` | FairCost AI Expenditure Analysis |
| **Government Official** | `/gov/projectpulse` | `official`, `admin` | ProjectPulse AI Schedule Intelligence |
| **Government Official** | `/gov/evidence` | `official`, `admin` | VisionVerify AI & Evidence Governance Workflow |
| **Government Official** | `/gov/audit/:projectId` | `official`, `admin` | ExplainAudit AI Dossier, Timeline & Human Review |
| **Administrator** | `/admin/overview` | `admin` only | System & Governance Control Overview |
| **Administrator** | `/admin/projects` | `admin` only | Project Registration, Editing & Safe Archival |
| **Administrator** | `/admin/applications` | `admin` only | Officer Verification Application Approval Queue |
| **Administrator** | `/admin/users` | `admin` only | User Directory, Activation/Deactivation & Session Revocation |
| **Administrator** | `/admin/invitations` | `admin` only | Administrator Invitation Issuance & Revocation |
| **Administrator** | `/admin/audit-logs` | `admin` only | Authentication & Governance Security Audit Log |

---

## 3. Permission Boundary Matrix

* **Frontend Route Guards:** Provide clean UX redirects (`/login`, `/unauthorized`) and hide inaccessible sidebar links. **Never** relied upon for security.
* **Backend Authorization:** Every API route independently validates JWT/session validity, session revocation state, MFA completion claim (for privileged roles), DB-authoritative `user.role`, `user.is_active`, and project ownership rules.

---

## 4. Phased Implementation Roadmap (Post Stage A)

* **Stage B — Public & Citizen Civic Light Experience:** Add URL router, redesign Public Landing, Public Project Directory, Public Project Detail, Public Map, and Citizen Workspace (saved projects, locality preferences, alerts) using `src/components/ui/*` primitives.
* **Stage C — Enhanced Authentication, Officer Onboarding, MFA & Admin Invites:** Implement Stage A's Authentication Architecture design (migrations `0008+`, officer application & verification workflow, TOTP MFA, admin invitations, revocable sessions, security audit log).
* **Stage D — Government Official & Admin Civic Light Workspaces:** Restyle Executive Dashboard, Project Intelligence, Risk Investigation, all 6 engine views, ExplainAudit, and Admin Control Console into the unified Civic Light sidebar layout while preserving all 48+ backend tests and `rf-v1.0` scoring intact.
* **Stage E — Final Accessibility, End-to-End QA & Release Cutover:** Full cross-role QA, accessibility audit (WCAG AA), performance check, and clean PR/merge review from `feature/urbasight-product-redesign` into `main`.
