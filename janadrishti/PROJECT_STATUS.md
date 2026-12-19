# Janadrishti (ಜನದೃಷ್ಟಿ) — Verified Implementation Baseline & Project Status

**Last Verified:** 2026-12-09  
**Current Phase Completed:** Phase 10 — Final Functionality Remediation, Production Deployment, Research Validation & Academic Delivery (`v5.0-phase10`)  
**Active Database:** SQLite (`backend/janadrishti.db`, `46` ORM tables, `51` FKs, `147` indexes, `754` columns; MySQL 8.0 `utf8mb4` migration & cutover staged via `scripts/migrate_sqlite_to_mysql.py`, awaiting operator approval)  
**Verified Backups:** `backups/janadrishti_baseline_2026-12-09.db` through `backups/janadrishti_pre_phase10_2026-12-09.db` & online backup drill `backups/janadrishti_phase10_verified_20261209T114116Z.db` (`PRAGMA integrity_check: ok`, `non_destructive_restore_verified: true`)

---

## 1. Verified Working Baseline

| Component | Current State | Verification Evidence |
| :--- | :--- | :--- |
| **Authentication & RBAC (3 Portals)** | `CITIZEN`, `OFFICER` / `OVERSIGHT_OFFICER`, `ADMIN` role separation, strong password policy, `PyJWT>=2.10.0` HS256 JWTs (`python-jose` & `ecdsa` removed), brute-force lock (`5`/min -> `429`), JWT `jti` revocation, `token_valid_after_ts` pre-rotation invalidation. | `test_security_hardening.py`, `test_v3_upgrade.py`, Chrome E2E (`rbac_citizen_blocked_from_admin: true`), `pip-audit` (`0` CVEs). |
| **Gemini AI Integration (`google-genai`)** | `gemini-2.5-flash` initialized dynamically via `pathlib` `.env`, tool calling, conversational memory, SSE streaming, jittered backoff + Circuit Breaker (`OPEN`/`HALF_OPEN`/`CLOSED`) tested under simulated 429/503/timeout/invalid-key outages. | Live `/api/health` (`gemini_configured: true`), 3-way evaluation (`6/6` live Gemini calls), `phase10_partc_validation.json`. |
| **Database & Deployment Engineering** | `46` ORM tables across Alembic `001`..`008_phase9_privacy_security`, MySQL `utf8mb4` compatibility verified (`--dry-run`), `docs/database_dictionary.md`, multi-profile `Settings.validate_profile()` (`development`/`testing`/`academic_demo`/`staging`/`production`), hardened `docker-compose.yml` + `docker-compose.prod.yml` + `docker/nginx.https.conf` TLS template. | Alembic `008`, `migrate_sqlite_to_mysql.py --dry-run` (`compatible=True`), `test_phase10_final.py`, `manage_backups.py`. |
| **Authorized Dataset Ingestion & Consent Ledger** | `8` categories × `CSV`/`XLSX`/`JSON` validation, `4` source classifications, staging preview -> explicit confirmation -> rollback, PII redaction, CSV formula neutralization, & Citizen DPDP consent withdrawal (`/api/citizen/consents`). | `test_phase2_datasets.py` (`8/8`), `AdminDashboard` Vitest. |
| **Verified Hybrid RAG & Sakala Grounding** | Zero `15`-day defaults; PDF/DOCX/TXT/HTML/JSON + SSRF-safe (`is_unspecified`) webpage ingestion (`PENDING_VERIFICATION -> VERIFIED`); `gemini-embedding-001` + `local-hash-256`; BM25+Semantic RRF; Phase 10 hybrid Sakala service matching (`resolve_sakala_service` + `statutory_days` export), ambiguity clarification, Kanglish filler cleanup, & OOV impossible-entity abstention (`unverified_oov_tokens`). | `test_phase3_rag.py` (`5/5`), `evaluate_rag.py` (`MRR=1.0`), `test_phase10_final.py`, `15/15` P10 RAG regression, `12/12` P10 holdout RAG, `27/27` RAG mode ablation. |
| **Multilingual Platform (`25` Languages + RTL + Voice)** | Kannada (`kn`) default, 25 `i18next` bundles (`100%` parity), `ur`/`ks` RTL layout verified in Chrome DOM, `25/25` scripts (`15` Phase 9 + `10` Phase 10 `as/brx/doi/kok/mai/mr/ne/sa/tcy/kfa`) PDF HarfBuzz & DOCX roundtrip validated, Web Speech STT/TTS with pre-recording privacy notice (physical mic hardware noted as OS-dependent). | `vitest`, `test_v4_multilingual.py`, `test_phase10_final.py`, `phase9_benchmark.json`, `phase10_partc_validation.json`. |
| **Citizen Portal (Module A)** | 5-mechanism Grievance Router (`SAKALA_APPEAL`, `IPGRS`, `RTI`, `DEPARTMENTAL_APPEAL`, `LOKAYUKTA` with strict minor-delay restraint & concrete bribery-evidence check), deterministic `Asia/Kolkata` Sakala & Holiday Calendar engine, Complaint/RTI/Sec-19(1) generators, in-app reminders, record-level DPDP consents, Privacy Dashboard. | `test_phase4_citizen.py`, `test_phase10_final.py`, `15/15` reg + `12/12` holdout Routing, Chrome E2E. |
| **Oversight & Analytics (Modules B & C) + Cross-Module Integration** | Raw-data 5-indicator Index (`indicator_pipeline.py` `sha256` dedup, pooled variance, sensitivity `Spearman rho=1.0`), calibrated ML classifiers (`LinearSVC`/`LogReg` `83.33%` on independent 36-item challenge set), KMeans/DBSCAN clustering, IsolationForest (`MIN_IF_SAMPLES=20`), Module C raw-event process mining (`MAE=0.0`, `18` variants), Cross-Module Gateway (`100%` coverage), & Privacy-Safe Governance Assistant (`0` SQL leakage). | `test_phase5_transparency.py`, `test_phase6_ml.py`, `test_phase7_workflow.py`, `test_phase8_integrated.py`, `evaluate_phase10_benchmarks.py`, Chrome E2E. |
| **Accessibility, Security Audits & Single-Click Launchers** | Resolved WCAG 2.2 DOM unlabeled input gaps (`0` across 7 audited Chrome views), `Bandit` (`0` med/high), `pip-audit` (`0` vulns / 69 deps), `npm audit` (`0` vulns), `0` `.map` files / `0` secrets in `dist/`, MacBook launchers (`Run/Stop/Restart_Janadrishti.command`), & sanitized academic ZIP builder (`scripts/build_release_package.py`). | `phase10_partc_validation.json`, `bandit`, `pip-audit`, `npm audit`, `oxlint`, `pytest`, `vitest`. |

---

## 2. Explicit Scope & Completion Statuses (Phase 10 Rule 60)

| Domain | Honest Status | Notes |
|---|---|---|
| **Functional Implementation** | **Complete (Academic Prototype Scope)** | All 3 portals & Modules A/B/C implemented, remediated (`100/100` P9 regression, `60/60` holdout). |
| **Research Evaluation** | **Complete (Synthetic + Curated Baselines)** | Controlled 3-way GenAI, RAG ablation, ML challenge, workflow, sensitivity & correlation benchmarks verified. |
| **Academic Delivery** | **Complete** | Dissertation (22 chapters), SRS, DFD/UML/46-table ER diagrams, test report, manuals, 24-slide deck, 105+ viva Q&As, sanitized release archive. |
| **Security Validation** | **Complete for Local Prototype** | `Bandit` `0`, `pip-audit` `0`, `npm audit` `0`, RBAC/SQL/prompt-injection/privacy tests passed; external CERT-In VAPT pending pre-prod. |
| **Deployment Configuration** | **Prepared & Staged** | SQLite active & backed up; MySQL `utf8mb4` + Nginx HTTPS + `docker-compose.prod.yml` staged (no unapproved live cutover or internet publishing). |
| **Government Integration** | **Blocked by External Authorization** | Official Seva Sindhu / Sakala / iPGRS / eOffice APIs & certified holiday circulars require institutional MoUs. |
| **Public Production Readiness** | **Not Yet Approved for Live State Hosting** | Requires signed TLS certs, KMS backup/DB encryption, certified WCAG human screen-reader audit, & external VAPT/DPDP legal sign-off. |
