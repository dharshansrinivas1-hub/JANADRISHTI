# Janadrishti (ಜನದೃಷ್ಟಿ) – User Manual & Setup Guide

## 1. Prerequisites
- **Python:** 3.11+
- **Node.js:** 18+
- **Optional:** MySQL 8 (`utf8mb4_unicode_ci`) or Docker Compose

---

## 2. Running Locally (macOS Terminal)

### Backend (FastAPI)
```bash
cd /Users/darshansrinivas/Desktop/Main/janadrishti/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env
PYTHONPATH=. python -m uvicorn app.main:app --reload --port 8000
```
- Swagger UI: `http://localhost:8000/docs`

### Frontend (React + Vite)
```bash
cd /Users/darshansrinivas/Desktop/Main/janadrishti/frontend
npm install
npm run dev
```
- Portal URL: `http://localhost:5173`

---

## 3. Portal Walkthrough

### Global 25-Language & RTL Switcher
- First-time visitors open directly in **Kannada (`kn`)** with **English (`en`)** and **23 additional languages** available in the searchable **Global Language Selector** on every page header and sidebar.
- Selecting **Urdu (`ur`)** or **Kashmiri (`ks`)** switches the page layout to **Right-to-Left (`dir="rtl"`)**, while keeping identifiers and numeric badges readable.

### Citizen Portal (`/citizen/*`)
- **Login / Registration:** Self-register via `/register` or sign in with your Citizen credentials -> redirects to `/citizen/dashboard`.
- **Citizen Dashboard & Reminders:** Review unified active application, grievance, and RTI counters alongside in-app deadline & personal reminders (`Done` / `Dismiss`; strictly in-app, no external SMS/email).
- **AI Assistant:** Ask general knowledge, career, coding, or Karnataka governance queries; set an independent **AI Response Language**; review evidence-based routing guidance (`Sakala Appeal` vs `iPGRS` vs `RTI` vs `Lokayukta`) and verified portal actions (*"Open Seva Sindhu"*).
- **Sakala Deadline Checker:** Select department & service, optionally enter `actual_completion_date` and region, inspect verified Holiday Calendar status, elapsed/remaining/overdue days, indicative compensation assessment, and launch a pre-filled complaint draft if overdue.
- **Complaint & RTI Draft Generators:** Describe issues in any language/transliteration, pick complaint category or **RTI First Appeal (Sec 19(1))**, choose an independent **Document Language**, generate/translate/edit/save drafts (optional anonymized analytics opt-in), and export shaped **PDF**, BiDi **DOCX**, or **TXT**.
- **Application Tracker / My Grievances / My RTI Applications:** Maintain separate histories (`service_applications`, `grievances`, `rti_requests`) with follow-up notes, resolution summaries, partial-response/rejection records, one-click First Appeal drafting, and clear `Draft` vs `Citizen Reported` markers.

### Oversight Officer Portal (`/oversight/*`)
- **Login:** Authorized Oversight Officers (provisioned via `scripts/manage_accounts.py`) sign in -> redirects to `/oversight/dashboard`.
- **Phase 8 Integrated Cross-Module Intelligence (`OversightDashboard`):** Filter synchronously across Office, Service, Department, Period (`YYYY-QN`), and Source Classification (`SYNTHETIC_DEMONSTRATION`, `AUTHORIZED_INTERNAL_GOVERNMENT`, `VERIFIED_PUBLIC_GOVERNMENT`); inspect **Evidence Coverage %** (`Module A + B + C`), observed **Cross-Module Findings**, **Before/After Period Deltas**, register **Governance Interventions** (`PROPOSED -> UNDER_REVIEW -> MONITORING`), and export **Evidence-Backed PDF or DOCX Governance Reports**.
- Explore **Transparency Diagnostic** (with one-click **Propose Intervention** and cross-module coverage badges), **Transparency Index**, **Complaint Patterns + ML Intelligence**, **Anomaly Intelligence** (`/oversight/anomaly-intelligence`), **Department/Office/Service Analytics**, **RTI Patterns**, **Digitization Gaps**, **Module C File-Journey Reconstruction, Dynamic Process Graph & Bottleneck Heatmaps**, and the **Governance Analytics Assistant** (multi-turn scoped filters, **Reset Scope**, separated `[CITE-N]` legal citations, and response validation status).

### Administrator Portal (`/admin/*`)
- **Login:** Authorized System Administrators (provisioned via `scripts/manage_accounts.py`) sign in -> redirects to `/admin/dashboard`.
- Monitor **Phase 8 Cross-Module Job Freshness, RAG Verification Counts, Active ML Models & Export Activity** on `/admin/dashboard` (including manual **Invalidate Stale Cache** control; confidential Module C internal file movements and citizen drafts remain strictly excluded), and manage Users & Roles, Departments, Sakala Services, Official Website Registry, **25-Language Translations**, Data Sources & Dataset Ingestion (`CSV`/`XLSX`/`JSON` staging preview -> confirm), **Verified Knowledge Base Governance**, **AI & Phase 6 ML Management**, Retention Dry-Runs, Security Incidents, and System Audit Logs.

---

## 4. Single-Click Launchers, Backups, Demo Isolation & Troubleshooting

- **macOS One-Click Launch:** Double-click `Run_Janadrishti.command` (or run `./Restart_Janadrishti.command --detach --no-browser`). Stop gracefully with `./Stop_Janadrishti.command`.
- **Database Backup & Non-Destructive Verification:** Run `.venv/bin/python scripts/manage_backups.py --tag manual` to capture an online SQLite snapshot with SHA-256 verification and automatic temporary restore check (`backups/manifest.json`).
- **Isolated Demo Showcase Reset:** Run `DEMO_RESET_PASSPHRASE="ChooseStrongDemoPass#2026" .venv/bin/python scripts/reset_demo_db.py` to generate a self-contained synthetic showcase DB (`backups/janadrishti_demo_showcase.db`) without touching active `backend/janadrishti.db`.
- **Troubleshooting:**
  - *Gemini reported offline:* Check `GEMINI_API_KEY` in `backend/.env` and restart via `./Restart_Janadrishti.command`; deterministic Sakala, routing, and RAG workflows continue running cleanly.
  - *Database lock / port busy:* Run `./Stop_Janadrishti.command` to clear tracked processes, verify `lsof -i :8000` and `:5173`, and inspect `logs/startup.log` and `logs/backend.log`.
