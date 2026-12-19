# Janadrishti — Clean Installation, Verification & Release Checklist

## 1. Reproducible Installation Guide
- **Supported Runtimes:** Python `3.11+` (`3.13.5` verified), Node.js `18+` (`v20+` recommended).
- **Backend Setup:**
  ```bash
  cd backend
  python3 -m venv ../.venv
  ../.venv/bin/pip install -r requirements.txt
  cp ../.env.example .env   # Configure strong SECRET_KEY & valid GEMINI_API_KEY
  PYTHONPATH=. ../.venv/bin/python -m alembic upgrade head
  ```
- **Frontend Setup:**
  ```bash
  cd ../frontend && npm install && npm run build
  ```
- **Single-Click macOS Launch:** Double-click `./Run_Janadrishti.command` (or run `./Restart_Janadrishti.command --detach --no-browser`).
- **Sanitized Release Package Build:**
  ```bash
  .venv/bin/python scripts/build_release_package.py
  ```
  Strictly excludes `.env`, `*.db`, `backups/`, `logs/`, `node_modules/`, `.venv/`, and scans all packaged source files for API keys or hardcoded secrets.

## 2. Prototype vs. Production Acceptance Gate Checklist

### Academic Research Prototype Gates
- [x] Pre-Phase-10 backup & online restore integrity check verified (`janadrishti_pre_phase10_2026-12-09.db`, `manage_backups.py`)
- [x] All 16 Phase 9 benchmark failures investigated, fixed without benchmark gaming, and re-scored (`100/100` regression; `60/60` independent holdout)
- [x] Three-way comparative GenAI, RAG ablation, ML challenge, and workflow benchmarks documented honestly with synthetic data disclaimers
- [x] Full `pytest`, `oxlint` (`0` warnings), `vitest`, `vite build`, Chrome Playwright E2E, WCAG DOM fixes, `Bandit` (`0`), `pip-audit` (`0`), and `npm audit` (`0`) verified
- [x] Sanitized release archive verified with zero secret/PII/DB inclusion

### Public Government Production Rollout Gates (Deferred External Approvals)
- [ ] Approved Karnataka state hosting infrastructure & CA-signed TLS certificates mounted for `docker/nginx.https.conf`
- [ ] Approved MySQL 8.0 `utf8mb4` cutover with least-privilege DB credentials & KMS-encrypted automated backups
- [ ] Official Seva Sindhu / Sakala / eOffice API & holiday circular ingestion agreements
- [ ] Independent third-party CERT-In VAPT, formal DPDP legal review, & human screen-reader WCAG 2.2 AA certification
