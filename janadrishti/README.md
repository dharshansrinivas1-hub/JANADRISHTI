# Janadrishti (ಜನದೃಷ್ಟಿ) – GenAI for Governance Transparency in Karnataka

**MCA Final Year Main Project (BIT / VTU)**  
- **Student:** Darshan S (`1BI25MC021`), Department of MCA, Bangalore Institute of Technology  
- **Project Guide:** Vidya S  

Janadrishti (ಜನದೃಷ್ಟಿ) is a **25-language multilingual AI-powered governance transparency platform** for Karnataka citizens, Oversight Officers, and Platform Administrators. Built around a strict **3-Portal RBAC Architecture**, it combines general-purpose conversational AI (`google-genai` SDK + RAG + verified government website tool-calling), Sakala deadline calculation, multilingual legal drafting (PDF HarfBuzz / DOCX / TXT), a deterministic Transparency-Risk / Upgrade-Need Index, and authorized Module C file-movement & bottleneck analytics.

---

## Core Architecture (3-Module & 3-Portal System)

### 1. Citizen Portal (`CITIZEN` Role)
- **Citizen Dashboard:** Overview of tracked service applications, saved grievances, RTI drafts, and Sakala quick lookup.
- **Janadrishti AI Assistant:** General-purpose & Karnataka governance conversational assistant supporting 25+ languages, persistent chat history, verified portal tool-calling, Web Speech voice input/TTS, and an **independent AI response language switcher**.
- **Government Services & Verified Website Registry:** Searchable official Karnataka & Central portals (Seva Sindhu, Sakala, Janaspandana/iPGRS, Karnataka RTI, Nadakacheri, Bhoomi, Kaveri, DigiLocker, RBI, etc.).
- **Sakala Deadline Checker:** Calculates statutory completion dates, elapsed/remaining/overdue days, working-day vs calendar-day indicators, compensation rules, and pre-fills Complaint Draft Generator when overdue.
- **Multilingual Complaint Draft Generator & RTI Draft Generator:** Separate purpose-built AI generators supporting independent input vs output document languages (25+ UI languages plus custom languages), editable previews, HarfBuzz-shaped PDF, BiDi DOCX, and TXT downloads.
- **Application Tracker, My Grievances, & My RTI Applications:** Strict relational separation between service applications (`service_applications`), grievances (`grievances`), and RTI requests (`rti_requests`), distinguishing citizen-reported statuses from officially verified statuses.

### 2. Oversight Officer Portal (`OFFICER` / `OVERSIGHT_OFFICER` Role)
- **Oversight Dashboard, Department, Office & Service Performance Analytics:** Drill-downs across 30+ districts, departments, and offices.
- **Transparency Diagnostic & Transparency-Risk / Upgrade-Need Index:** Deterministic weighted index (`30% Breach + 25% Complaint Density + 15% RTI Patterns + 15% Digitization Gap + 15% Processing Variance`) with configurable weights, missing-indicator weight renormalization, and evidence-grounded AI summaries.
- **Complaint & RTI Pattern Analysis & Digitization Gap Analysis:** Anonymized, consented trend breakdowns without exposing private citizen records.
- **Authorized File-Movement Analytics & Bottleneck Heatmap (Module C):** Restricted by secondary `file_analytics_authorized` clearance; reconstructs raw `WorkflowEvent` journeys against versioned `WorkflowDefinition` specifications, computes calendar/working dwell times, directly-follows process graphs, workflow conformance, FIFO queue deviations, multi-dimensional heatmaps, pseudonymous desk workloads, and natural-language queries.
- **Governance Analytics Assistant & Cross-Module Intelligence (`backend/app/governance/`):** Unified Module A + B + C cross-module evidence aggregator (`dimensions.py`, `authorization.py`, `aggregator.py`, `assessment.py`, `assistant_orchestrator.py`), multi-turn session isolation, `ANALYTICAL_TOOL_REGISTRY`, separated `[CITE-N]` RAG legal references, post-generation numeric/SQL validation, `PROPOSED`-first intervention tracking, before/after period comparisons, and PDF/DOCX governance report export (`routers/governance.py`).
- **ML Complaint & Anomaly Intelligence:** Calibrated supervised grievance classification (12 categories), human verification overrides, semantic clustering (`KMeans`, `DBSCAN`, `Agglomerative`) + 2D PCA plot, cosine similarity search, emerging period deltas, and service-normalized `IsolationForest` + IQR/MAD/P90 anomaly screening (`/oversight/anomaly-intelligence`).

### 3. System Administrator Portal (`ADMIN` Role)
- **User & Role Management:** RBAC administration without automatic access to private citizen chats or Module C confidential files.
- **Department, Service, Knowledge Base & Website Registry Management:** Maintain Sakala catalogs, verified government portals, and departments cleanly.
- **25-Language Translation & Localization Management:** Toggle active UI languages, edit JSON translation overrides live, and export UI bundles.
- **AI & Phase 6 ML Configuration, Authorized Dataset Ingestion & Audit Logs:** Monitor Gemini model/key settings, inspect ML training consent gates, train/benchmark complaint & RTI classifiers, inspect confusion matrices, activate/rollback SHA-256-verified models (`AdminMLPanel.jsx`), stage/validate/import `CSV`/`XLSX`/`JSON` governance datasets, and inspect security audit trails.

---

## 25-Language Multilingual & RTL Support

Janadrishti defaults to **Kannada (`kn`)** for first-time users while respecting authenticated profile preferences and browser persistence (`localStorage` + `i18next` lazy bundles). It supports full UI translation across **25 languages**:

`kn` (ಕನ್ನಡ), `en` (English), `ta` (தமிழ்), `te` (తెలుగు), `hi` (हिन्दी), `ur` (اردو - RTL), `ml` (മലയാളം), `mr` (मराठी), `bn` (বাংলা), `gu` (ગુજરાતી), `pa` (ਪੰਜਾਬੀ), `or` (ଓଡ଼ିଆ), `as` (অসমীয়া), `kok` (कोंकणी), `tcy` (ತುಳು - Kannada script), `kfa` (ಕೊಡವ - Kannada script), `ne` (नेपाली), `sa` (संस्कृतम्), `sd` (सिन्धी), `ks` (کٲشُر - RTL), `mai` (मैथिली), `doi` (डोगरी), `brx` (बर'), `sat` (ᱥᱟᱱᱛᱟᱲᱤ - Ol Chiki), `mni` (ꯃꯩꯇꯩꯂꯣꯟ - Meitei Mayek).

---

## Project Structure

```text
janadrishti/
├── backend/
│   ├── app/
│   │   ├── ai/                  # google-genai client, tool definitions, RAG & system prompts
│   │   ├── auth/                # JWT authentication, bcrypt hashing, 3-role RBAC guards
│   │   ├── ml/                  # preprocessing, features, datasets, classifiers, clustering, anomaly, evaluation/
│   │   ├── workflow/            # Phase 7 reconstruction, analytics_engine, synthetic_workflow, evaluation/
│   │   ├── governance/          # Phase 8 cross-module dimensions, authorization, aggregator, assessment, orchestrator, evaluation/
│   │   ├── routers/             # auth, grievances, rti, applications, services, assistant, analytics, oversight, admin, websites, datasets, ml, workflow, governance
│   │   ├── services/            # sakala_checker, grievance_router, reminder_service, indicator_pipeline, indicator_normalization, synthetic_generator, multilingual_writer, document_exporter, transparency_engine, web_search, dataset_ingestion, knowledge_pipeline, embedding_service, rag_retriever, rag_evaluator
│   │   ├── data/                # Sakala rules catalog & verified website seeds
│   │   ├── main.py              # FastAPI app initialization & seed hook
│   │   ├── models.py            # 46 SQLAlchemy ORM tables (Core + Phase 2–9 Infrastructure)
│   │   ├── schemas.py           # Pydantic v2 ConfigDict request/response schemas
│   │   ├── config.py            # Multi-profile Settings (development/testing/academic_demo/staging/production)
│   │   └── security.py          # Prompt injection defense, URL/IP SSRF allowlists, rate limiter
│   ├── alembic/                 # Alembic schema revisions (001 through 008_phase9_privacy_security)
│   ├── tests/                   # Pytest suite (core, Phases 2–10 security, privacy, RAG, ML, workflow)
│   └── requirements.txt         # PyJWT>=2.10.0, FastAPI, google-genai, scikit-learn, fpdf2, alembic
├── frontend/
│   ├── src/
│   │   ├── api/                 # Axios client with JWT interceptor & 401 redirect
│   │   ├── components/          # Portal layouts, GlobalLanguageSelector, ThemeContext, ProtectedRoute
│   │   ├── i18n/                # i18next config, languages.js (25 languages), locales/*/translation.json
│   │   ├── pages/               # Dedicated Citizen, Oversight, and Admin pages
│   │   ├── tests/               # Vitest unit, RBAC routing, i18n completeness, RTL, & component suites
│   │   └── utils/               # Validated actionExecutor & internal route guard
│   └── package.json
├── database/
│   │   ├── schema.sql               # UTF8MB4 MySQL / MariaDB DDL
│   │   ├── seed.sql                 # Initial MySQL reference seed script
│   │   ├── synthetic_datasets/      # Clearly labelled CSV/XLSX/JSON synthetic datasets & validation test cases
│   │   └── migrations/              # Incremental SQL upgrade migrations (002..011_phase9_privacy_security.sql)
├── scripts/
│   │   ├── evaluate_phase10_benchmarks.py # Phase 10 regression (100-Q), independent holdout (60-Q), 3-way & RAG ablation
│   │   ├── run_phase10_partc_validation.py # Chrome Playwright E2E, WCAG DOM, 10-script docs, load & outage tests
│   │   ├── manage_backups.py        # Online SQLite backup, SHA-256 manifest, integrity check & non-destructive restore drill
│   │   ├── migrate_sqlite_to_mysql.py # Schema check & utf8mb4 SQLite->MySQL migration utility
│   │   ├── reset_demo_db.py         # Safe isolated demonstration DB builder
│   │   └── build_release_package.py # Sanitized academic release archive builder (zero secrets/DBs)
├── docs/
│   │   ├── diagrams.md              # Architecture, DFD L0-L2, UML, 46-Table Conceptual & Partitioned ER Diagrams
│   │   ├── database_dictionary.md   # Auto-introspected 46-table / 754-column schema reference
│   │   ├── final_requirement_audit.md # Strict synopsis-to-code status audit
│   │   ├── phase9_failure_analysis.md # 16-failure remediation report (84/100 -> 100/100)
│   │   ├── final_ai_evaluation.md / final_ml_evaluation.md / final_rag_evaluation.md / final_workflow_evaluation.md
│   │   ├── final_security_assessment.md / final_accessibility_assessment.md / final_browser_test_report.md / final_performance_report.md
│   │   ├── mysql_migration_report.md / deployment_guide.md / disaster_recovery.md / research_limitations.md
│   │   ├── project_report.md        # Complete 22-chapter MCA Dissertation & SRS
│   │   ├── test_cases.md            # Verification & QA Test Matrix
│   │   ├── user_manual.md           # Setup & Usage Manual
│   │   ├── presentation.md / viva_questions.md / demonstration_guide.md / release_checklist.md
│   │   └── api_documentation.md     # REST API Specifications
├── docker/                          # Dockerfile.backend, Dockerfile.frontend, nginx.conf, nginx.https.conf (TLS template)
├── docker-compose.yml               # Local containerized template (env-required SECRET_KEY)
├── docker-compose.prod.yml          # Hardened MySQL 8.0 utf8mb4 + FastAPI + Nginx TLS production template
├── RELEASE_NOTES.md                 # Phase 10 final academic release summary
└── .env.example
```

---

## Quick Start (macOS One-Click Launcher)

Double-click directly in **macOS Finder** (paths resolve automatically relative to the project folder):
- **`Run_Janadrishti.command`** — Verifies Python 3.10+, Node.js/npm, `.venv`, dependencies, DB initialization/migrations (preserving all existing data), checks ports, starts Backend (`127.0.0.1:8000`) & Frontend (`localhost:5173`), checks Gemini status, and opens **Google Chrome**.
- **`Stop_Janadrishti.command`** — Safely stops only Janadrishti-tracked frontend/backend processes without affecting unrelated apps or pre-existing MySQL services.
- **`Restart_Janadrishti.command`** — Cleanly stops the active instance, starts a fresh session (reloading any updated `backend/.env` keys), and opens Chrome.

Runtime logs are written cleanly without exposing secrets to `logs/startup.log`, `logs/backend.log`, and `logs/frontend.log`.

---

## Manual Setup (macOS Terminal)

### 1. Environment Configuration
```bash
cp .env.example backend/.env
# Optionally set GEMINI_API_KEY in backend/.env (grounded offline fallbacks work when unset)
```

### 2. Launch FastAPI Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. python -m uvicorn app.main:app --reload --port 8000
```
API Swagger docs: `http://localhost:8000/docs`

### 3. Launch React Frontend
```bash
cd frontend
npm install
npm run dev
```
Frontend URL: `http://localhost:5173`

### 4. Run Automated Tests & Checks
```bash
# Backend Pytest
cd backend
PYTHONPATH=. python -m pytest -v

# Frontend Lint, Unit/i18n Tests, & Production Build
cd ../frontend
npm run lint
npm test -- --run
npm run build
```

---

## Account Provisioning & Credential Security
For security, no default passwords are exposed in the UI or repository.
- **Citizens:** Self-register via `/register` (always provisioned strictly with the `CITIZEN` role).
- **Oversight Officers & Administrators:** Provisioned and rotated locally via the administrative CLI without exposing credentials in frontend bundles or logs:
```bash
cd backend
../.venv/bin/python ../scripts/manage_accounts.py list
../.venv/bin/python ../scripts/manage_accounts.py set-password --email admin@janadrishti.in
../.venv/bin/python ../scripts/manage_accounts.py create-account --name "Officer Name" --email officer@domain.gov.in --role OFFICER --file-analytics
```
