# Janadrishti — Pending Implementation, Completed Resolutions & Production Prerequisites

All MCA engineering deliverables across Phases 1–10 are complete for the academic research prototype. Items requiring external institutional credentials, live government APIs, or production infrastructure certification are transparently documented below rather than concealed.

---

## 1. Resolved Engineering Phases (Phases 1–10)
- **Phases 1–9:** Resolved `46`-table relational schema (`51` FKs, `147` indexes), verified hybrid RAG (zero `15`-day assumptions), `Asia/Kolkata` deterministic Sakala deadline & 5-mechanism router engine, 5-indicator Transparency Index pipeline, supervised/unsupervised ML classifiers/clustering/anomaly detection, Module C raw-event workflow process mining, Cross-Module Governance Intelligence Gateway, 25-language localization (`kn` default + `ur`/`ks` RTL), DPDP privacy dashboard, & circuit-breaker resilience.
- **Phase 10 Remediations & Audits (Completed):**
  1. Investigated & resolved all 16 failed Phase 9 benchmark items without altering expected answers (`phase9_benchmark.json` preserved as `84/100` historical record; Phase 10 regression `100/100`; independent disjoint holdout `60/60`; 3-way GenAI comparison `6/6` for Integrated Janadrishti).
  2. Added hybrid Sakala service matching (`resolve_sakala_service`) with ambiguity clarification, RTI `"Right to Information"`/`"file noting"` detection, explicit-overdue `SAKALA_APPEAL` + date prompt, concrete bribery-evidence `LOKAYUKTA` trigger with delay restraint, Kanglish filler token normalization, and out-of-domain OOV entity cutoff (`rag_retriever.py`).
  3. Resolved dependency & SAST findings: migrated `python-jose` + `ecdsa` -> `PyJWT>=2.10.0` (`pip-audit`: `0` vulnerabilities across 69 packages), eliminated weak SHA-1 hashes & literal `0.0.0.0` findings (`Bandit`: `0` med/high issues), verified `npm audit`: `0` vulnerabilities.
  4. Resolved Chrome WCAG DOM labeling gaps (`unlabeledInputs: 0` across 7 audited views), verified remaining 10 scripts (`as`, `brx`, `doi`, `kok`, `mai`, `mr`, `ne`, `sa`, `tcy`, `kfa`) PDF/DOCX exports, ran concurrent load & Gemini outage tests (`phase10_partc_validation.json`), added `config.py` production profile fail-safe, `nginx.https.conf`, `docker-compose.prod.yml`, `manage_backups.py`, `reset_demo_db.py`, `build_release_package.py`, & full 18 Phase 10 docs.

---

## 2. External & Pre-Production Prerequisites (Non-Engineering / Blocked by External Authority)
1. **Live Government Telemetry & APIs (`REQUIRES_GOVERNMENT_AUTHORIZATION`):** Automated synchronization with Seva Sindhu, Nadakacheri, Sakala Mission, Bhoomi, iPGRS, eOffice desk event logs, and official Karnataka gazette/holiday feeds requires formal institutional MoUs, API credentials, and data-sharing authorization.
2. **SMS / Email External Gateway (`PARTIALLY_IMPLEMENTED`):** Reminders are strictly `in_app_only`; external SMS/email alerts await telecom/NIC gateway integration.
3. **Production Database Cutover & Encryption (`IMPLEMENTED_PARTIALLY_VERIFIED`):** Active DB intentionally remains SQLite (`backend/janadrishti.db`) while `scripts/migrate_sqlite_to_mysql.py --dry-run` verified MySQL `utf8mb4` compatibility across all `46` tables. Live cutover, KMS-encrypted database/backup storage, and CA-signed TLS termination (`docker/nginx.https.conf`) require approved server infrastructure.
4. **Independent Audits & Regional Legal Review (`REQUIRES_GOVERNMENT_AUTHORIZATION`):** Accredited third-party VAPT (including OWASP ZAP active scanning), human-assisted screen-reader WCAG 2.2 AA certification, formal DPDP legal counsel approval, native-speaker review of the 23 non-English/Kannada legal translation packs, and physical-device speech testing across Indian accents remain institutional pre-production requirements.
