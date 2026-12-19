# Janadrishti — Final Browser, Voice & 25-Script Document Validation Report

## 1. Real Google Chrome Playwright E2E Validation ([phase10_partc_validation.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_partc_validation.json))
- **Environment:** Isolated disposable SQLite demo DB (`backups/janadrishti_demo_showcase.db`) served via Uvicorn (`127.0.0.1:8015`) + isolated Vite production bundle (`127.0.0.1:4175`, zero modification to active `backend/janadrishti.db` or `frontend/dist`), driven via `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` (Playwright headless).
- **Console Errors:** `0` | **Uncaught Page Errors:** `0` | **HTTP `>= 500` Responses:** `0`

| Workflow Case | Role Scope | Verified Behavior | Result | Screenshot Evidence |
|---|---|---|---|---|
| Landing & Kannada Default | Public | Kannada (`kn`) hero, 11 Sakala services, 22+ portals, 25 languages, 3 modules | **PASS** | `01_landing_desktop.png` |
| RTL Language Switch (`ur`) | Public | Switching to Urdu updates `document.documentElement.dir = "rtl"` dynamically | **PASS** | Verified DOM check |
| Citizen Auth & Dashboard | `CITIZEN` | Form login redirects to `/citizen/dashboard`; synthetic citizen counters & in-app reminders rendered | **PASS** | `02_citizen_dashboard.png` |
| Sakala Checker Page | `CITIZEN` | Department filter, service selector, dates, completion toggle loaded cleanly (`0` unlabeled controls) | **PASS** | `03_sakala_checker.png` |
| RBAC Cross-Portal Block | `CITIZEN` | Direct navigation to `/admin/dashboard` displays Unauthorized (`CITIZEN`) block; Admin Users UI hidden | **PASS** | Verified in Chrome |
| Oversight Dashboard & Index | `OVERSIGHT_OFFICER` | Cross-module dashboard & mobile (`390px`) Transparency Index (`70.2 / 100 High risk`, `n=1050`) rendered with `0 px` horizontal overflow | **PASS** | `04_oversight_dashboard.png`, `06_mobile_transparency_index.png` |
| Governance Analytics Assistant | `OVERSIGHT_OFFICER` | Privacy-protected scope rendered; **0** SQL statements (`SELECT`, `GROUP BY`) and **0** `TOOL:` schemas exposed | **PASS** | `05_oversight_assistant.png` |
| Admin Dashboard & Tab Nav | `ADMIN` | Redirected to `/admin/dashboard`; `13/13` verified RAG docs card & `100%` cache badge rendered; `Tab` focus moved cleanly | **PASS** | `07_admin_dashboard.png` |

## 2. Voice Input / Output Verification Scope (Mocked vs. Live Hardware)
- **Automated Vitest / JS Verification (`voiceService.js`):** Verified `Start`, `Stop`, `Cancel`, `Pause`, `Resume`, `Stop` TTS, editable transcript confirmation prior to submission, pre-recording Voice Privacy Notice display, and graceful fallback when `SpeechRecognition` or native regional voice packs are unavailable.
- **Physical Hardware Boundary:** Headless CI/Playwright sessions cannot inject live physical room audio into host macOS microphone hardware; physical mic capture depends on end-user Google Chrome permissions and installed macOS/OS speech recognition engines (not uniformly available across all 25 scheduled Indian languages).

## 3. Complete 25-Language PDF & DOCX Validation
- **Phase 9 (`15` languages incl. `kn`, `en`, `hi`, `ta`, `te`, `ml`, `bn`, `gu`, `pa`, `or`, RTL `ur`, RTL `ks`, `kn-latn`, `hi-latn`, `mixed`):** Validated `15/15` PDF + DOCX (`phase9_benchmark.json`).
- **Phase 10 Remaining `10` Scripts ([phase10_partc_validation.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_partc_validation.json)):** Validated **Assamese (`as`)**, **Bodo (`brx`)**, **Dogri (`doi`)**, **Konkani (`kok`)**, **Maithili (`mai`)**, **Marathi (`mr`)**, **Nepali (`ne`)**, **Sanskrit (`sa`)**, **Tulu (`tcy`, Kannada script)**, and **Kodava (`kfa`, Kannada script)**:
  - `10/10` generated valid `%PDF` documents (`61,555–64,832` bytes, `1` page each) with `fpdf2` + `uharfbuzz` glyph shaping (`Arial Unicode MS` / Devanagari / Kannada / Bengali system fonts).
  - `10/10` generated valid `.docx` packages (`36,844–36,883` bytes) preserving input reference text cleanly on `python-docx` roundtrip inspection.
  - **Known Limitation:** Rare OpenType AAT `morx`/`feat`/`kerx` font tables trigger harmless `fontTools` subset warnings on macOS (`Arial Unicode MS`); Linux Docker deployments must ensure `fonts-noto` (`NotoSansKannada`, `NotoSansDevanagari`, `NotoSansBengali`, `NotoNaskhArabic`) packages are installed alongside `fpdf2`.
