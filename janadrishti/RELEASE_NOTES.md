# Janadrishti — Release Notes (`v5.0-phase10`)

**Release Date:** 2026-12-09  
**Baseline State:** MCA Research Prototype & Production-Prepared Academic Distribution  

## Highlights & Resolved Engineering Items
- **Part A Functional Remediation:** Fixed all 16 failed scenarios from Phase 9 (`84/100` -> `100/100` regression while preserving `phase9_benchmark.json` as baseline) and achieved `60/60` (`100.0%`) on a new disjoint holdout suite (`H001–H060`):
  - Added hybrid `resolve_sakala_service` matching (exact code/name, controlled Kannada/Kanglish aliases, boundary-safe abbreviation detection, fuzzy matching with ambiguity clarification, zero fabricated SLAs for Birth/Residence/unverified certificates, consistent `statutory_days` export).
  - Upgraded `grievance_router.py` (`Right to Information`/`file noting`/`inspection` RTI matching, explicit-overdue `SAKALA_APPEAL` with date clarification, documented corruption evidence `LOKAYUKTA` trigger preserving strict minor-delay restraint).
  - Upgraded `rag_retriever.py` & `language.py` (fixed Kanglish filler stopwords for `"Income certificate apply madbeku"`, fixed Indic RTI matching for `"RTI ಹೇಗೆ ಸಲ್ಲಿಸಬೇಕು?"`, and blocked out-of-domain impossible qualifiers like `"Martian land registration"` and `"Moon colony khata"` even across language bridges).
  - Strengthened `assistant_orchestrator.py` privacy guard against personal complaint draft & CSV event extraction.
- **Part B Database & Deployment Hardening:**
  - Verified `46` ORM tables, `51` FKs, `147` indexes, `754` columns across SQLite and MySQL `utf8mb4` (`migrate_sqlite_to_mysql.py --dry-run`), plus auto-generated `docs/database_dictionary.md`.
  - Added multi-profile fail-safe configuration (`development`, `testing`, `academic_demo`, `staging`, `production`) in `backend/app/config.py`.
  - Hardened `docker-compose.yml` (removed hardcoded default JWT secret), added `docker-compose.prod.yml` and `docker/nginx.https.conf` (TLS reverse proxy template), `scripts/manage_backups.py` (online backup + SHA-256 + `PRAGMA integrity_check` + non-destructive restore drill), `scripts/reset_demo_db.py`, and `scripts/build_release_package.py`.
- **Part C Empirical Security, Browser & Accessibility Audits:**
  - Replaced `python-jose` + `ecdsa` with `PyJWT>=2.10.0`, resolving **all `pip-audit` CVEs** (`0` vulnerable dependencies across 69 Python packages, `0` `npm audit` vulnerabilities, `0` medium/high `Bandit` findings after replacing SHA-1 deduplication keys with SHA-256 and `is_unspecified` SSRF checks).
  - Resolved WCAG 2.2 form control accessibility gaps (`aria-label` on `SakalaChecker.jsx`, `OversightDashboard.jsx`, and `TransparencyIndexPage.jsx` range sliders), validated remaining 10 regional scripts (`as`, `brx`, `doi`, `kok`, `mai`, `mr`, `ne`, `sa`, `tcy`, `kfa`) PDF/DOCX rendering, and simulated Gemini 429/503/timeout/circuit-breaker outages.
- **Parts D–G Academic Documentation & Release Package:** Synchronized complete 22-chapter dissertation, SRS, architecture/DFD/UML/46-table ER diagrams, test report, manuals, 24-slide presentation, 100+ viva Q&As, demo walkthrough guides, and sanitized ZIP release builder.
