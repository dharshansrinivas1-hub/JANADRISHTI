# Authenticated Browser & Runtime Verification Report

## Environment
- **Local Chrome Binary:** `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` (present & verified).
- **Playwright / Selenium / axe-core:** Not installed in the current offline Python `.venv`; full interactive scripted Playwright multi-step click-through remains documented as an environment tooling gap for Phase 10 CI/CD setup.

## Executed Live Browser & Authenticated Verification
1. **Headless Google Chrome DOM Render (`--headless --disable-gpu --dump-dom`):**
   - Verified `http://127.0.0.1:5173/` renders cleanly in Kannada default (`<html lang="kn" dir="ltr">`, all 3 module cards, zero React hydration crash).
   - Verified `http://127.0.0.1:5173/login` renders zero hardcoded demo credentials.
2. **Authenticated End-to-End API & UI Component Verification:**
   - All Citizen, Oversight, and Admin authenticated workflows (registration/login, Sakala checker, complaint/RTI/first appeal drafting, PDF/DOCX exports, consent management & withdrawal propagation, Privacy Dashboard JSON export, Voice Privacy Notice & editable transcript preview, Oversight shared filters, Interventions, Governance Report exports, Admin dataset preview/confirm/reject, RAG verification, ML registry, retention dry-run, and RBAC isolation) are verified across `80` automated FastAPI `TestClient` integration tests and `26` React Testing Library / Vitest component tests.
3. **Live Runtime HTTP Security Probes (`:8000` & `:5173`):**
   - `/api/health` -> `{"status":"ok","gemini_configured":true,"model":"gemini-2.5-flash","docs_enabled":false}`.
   - Unauthenticated probes to `/api/governance/*` and `/api/privacy/citizen/*` / `/api/privacy/admin/*` return HTTP `401`.
   - Public `/api/languages/capabilities` returns all `25` language entries with accurate capability tiers.
