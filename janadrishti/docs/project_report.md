# JANADRISHTI (ಜನದೃಷ್ಟಿ) — GenAI for Governance Transparency in Karnataka

**MCA Final Year Project Dissertation (VTU / Bangalore Institute of Technology)**  
**Student:** Darshan S (`1BI25MC021`)  
**Department:** Master of Computer Applications (MCA), Bangalore Institute of Technology  
**Project Guide:** Vidya S  
**Version Baseline:** `v5.0-phase10` (2026-12-09)  
**Institutional Note:** *Guide signatures, institutional examination board approvals, and external legal certifications are intentionally left unsigned until formal institutional viva defense and external review.*

---

## Abstract & Synopsis Consistency Statement

**Historical Approved Synopsis Preserved:** [docs/synopsis.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/synopsis.md).  
**Consistency Summary:** All original synopsis pillars—multilingual Citizen Grievance Assistant, voice input, grounded Sakala RAG rules (no hallucinated statutory deadlines), automated petition/RTI synthesis, Transparency Risk Index, file-movement NL queries, and Admin governance controls—have been realized across three strictly separated role portals (`CITIZEN`, `OVERSIGHT_OFFICER`, `ADMIN`) backed by `46` relational database tables. Where official state government telemetry feeds (Seva Sindhu / Bhoomi / eOffice APIs) and state-wide holiday circulars require institutional MoUs and credentials (`REQUIRES_GOVERNMENT_AUTHORIZATION`), quantitative evaluations cleanly disclose use of labeled **`SYNTHETIC_DEMONSTRATION`** datasets alongside verified curated baselines. Full requirement grading appears in [final_requirement_audit.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/final_requirement_audit.md).

---

## Chapter 1: Introduction
The **Karnataka Sakala Services Act, 2011** establishes statutory time-bound delivery guarantees across notified citizen services (`7` days for Income Certificate, `21` days for Caste Certificate, `30` days for Khata Transfer and Ration Card, `60` days for Land Conversion/RTC). Despite digital portals such as Seva Sindhu (`sevasindhu.karnataka.gov.in`), Nadakacheri (`nadakacheri.karnataka.gov.in`), Janaspandana iPGRS (`ipgrs.karnataka.gov.in`), and Karnataka RTI Online (`rtionline.karnataka.gov.in`), ordinary citizens experience legal friction across regional languages, ambiguous grievance channels, and non-transparent processing queues. **Janadrishti (ಜನದೃಷ್ಟಿ)** bridges this civic asymmetry through grounded Generative AI, deterministic statutory calculators, machine learning screening, and process-mining transparency analytics.

## Chapter 2: Literature Survey
1. **Retrieval-Augmented Generation (RAG):** Lewis et al. (2020) demonstrated parametric LLM grounding through non-parametric retrieval stores to curb factual hallucination; Robertson & Zaragoza (2009) established BM25 probabilistic lexical scoring; Cormack et al. (2009) formalized Reciprocal Rank Fusion (RRF) for hybrid rank combination without sensitive score normalization tuning.
2. **Process Mining & Civic Bottlenecks:** van der Aalst (2016) Process Mining methodologies derive directly-follows control-flow graphs, conformance deviations, and stage dwell baselines directly from timestamped operational logs rather than static flowcharts.
3. **Interpretable Text Categorization & Anomaly Screening:** `scikit-learn` (Pedregosa et al., 2011) `TF-IDF` + calibrated `LinearSVC`, `LogisticRegression`, `KMeans`/`DBSCAN` clustering, and Liu et al. (2008) `IsolationForest` paired with robust MAD/IQR baselines provide explainable administrative pattern screening.
4. **Civic Frameworks & Statutory Instruments:** Karnataka Guarantee of Services to Citizens (Sakala) Act, 2011; Right to Information Act, 2005; Digital Personal Data Protection (DPDP) Act, 2023.

## Chapter 3: Problem Statement
1. Citizens struggle to match real-world issues (service delay, unexplained rejection, record inspection, bribery demand) to the correct statutory mechanism (`Sakala Form-1 Appeal`, `iPGRS`, `RTI Sec 6(1)/19(1)`, `Departmental Appeal`, `Karnataka Lokayukta`).
2. Naive LLM chatbots risk fabricating uniform deadlines (e.g., assuming "15 days" across unverified services) or generating defamatory corruption accusations from ordinary administrative delays.
3. Regional-language citizens face barriers when filing structured petitions across Kannada, code-mixed Kanglish (`"Income certificate apply madbeku"`), Hinglish, and scheduled Indian scripts.
4. Oversight authorities lack an auditable, privacy-preserving cross-module pipeline linking citizen grievance pressure, statistical service delay variance, and confidential stage bottlenecks without exposing citizen PII or raw SQL internals.

## Chapter 4: Research Gap
1. **Verification-Gated Multilingual Civic RAG:** Existing chatbots rarely enforce deterministic out-of-domain abstention when impossible qualifiers (`"Martian land registration"`) share legal tokens (`"land"`, `"registration"`) across cross-lingual bridges.
2. **Lokayukta Restraint vs. Real Misconduct Signals:** Automated civic routers lack deterministic boundaries distinguishing plain delays (`NOT_LOKAYUKTA`) from substantiated bribery/corruption evidence (`LOKAYUKTA`).
3. **Consent-Gated Cross-Module Intelligence:** Few civic analytics architectures enforce purpose-separated DPDP consents, `k=5` complementary cell suppression, non-causal correlation warnings (`Spearman rho`), and tiered clearance (`OVERSIGHT_MODULE_C` vs `ADMIN_MONITORING`) inside a single auditable platform.

## Chapter 5: Objectives and Scope
- Deliver a responsive, mobile-ready React SPA defaulting to **Kannada (`kn`)** with **25 languages** and dynamic **RTL (`ur`/`ks`)** layout.
- Provide hybrid Sakala service identification, `Asia/Kolkata` statutory calendar computation, 5-mechanism grievance routing, and HarfBuzz-shaped PDF + BiDi DOCX document generation.
- Implement deterministic 5-indicator **Transparency-Risk / Upgrade-Need Index**, leakage-free ML categorization/clustering/anomaly detection, and raw-event **Module C** process mining under strict RBAC boundaries.
- Validate security (`Bandit`, `pip-audit`, `npm audit`), accessibility (Chrome WCAG DOM audit), cold/warm load performance, backup/recovery, MySQL `utf8mb4` compatibility, and honest academic evaluation benchmarks.

## Chapter 6: Proposed Methodology
Janadrishti combines **deterministic rule execution** (Python statutory math, regex/corpus OOV gates, pooled variance SQL aggregation) with **hybrid retrieval (`BM25 + Semantic cosine + RRF k=60`)** and **bounded Gemini synthesis** (`google-genai`). Every analytical step produces immutable evidence metadata (`EVD-*`, `source_classification`, verification status, SHA-256 dataset signatures), guaranteeing offline continuity under LLM outages via circuit breaker fallback.

## Chapter 7: Software Requirements Specification (SRS)
### 7.1 Purpose, Scope & User Roles
Defines functional and non-functional specifications for three strict roles:
- **Citizen (`CITIZEN`):** Self-registered; accesses Module A assistant, Sakala checker, petition/RTI writers, personal tracking, portal navigation, and privacy controls.
- **Oversight Officer (`OVERSIGHT_OFFICER` / `OFFICER`):** Reads anonymized aggregate analytics, ML findings, and (when `file_analytics_authorized=True`) Module C workflow bottlenecks and cross-module Governance Assistant.
- **System Administrator (`ADMIN`):** Manages users/roles, Sakala catalog, holidays, official websites, localization overrides, dataset staging/confirmation, KB verification, ML registry, privacy/retention policies, and audit logs while excluded from confidential Module C file telemetry and non-consented citizen drafts.

### 7.2 Functional Requirements Summary
- `FR-01`–`FR-06`: Citizen Auth/RBAC (`PyJWT`), 25-Language/RTL UI (`i18next`), Citizen Assistant (`gemini-2.5-flash` + portal navigation), Hybrid Sakala Engine (`resolve_sakala_service`), 5-Mechanism Grievance Router, HarfBuzz PDF/DOCX Export (`multilingual_writer.py`, `document_exporter.py`).
- `FR-07`–`FR-12`: Verified KB Ingestion (`knowledge_pipeline.py`), Authorized Dataset Staging/Confirm (`CSV`/`XLSX`/`JSON`), 5-Indicator Index (`indicator_pipeline.py`), ML Training/Clustering/Anomaly Screening (`/api/ml/*`), Module C Workflow Process Mining (`/api/workflow/*`), Cross-Module Governance Assistant & Interventions (`/api/governance/*`), DPDP Privacy Lifecycle (`/api/privacy/*`).

### 7.3 Non-Functional Requirements
- **Security:** `bcrypt` password hashing, `HS256` JWT + `revoked_tokens` (`jti`) + `token_valid_after_ts` rotation invalidation, per-IP/email rate limiting (`5`/min lock on failed logins), SSRF IP validation (`is_unspecified`/RFC1918 blocklist), CSV formula escaping, zero client-side secret exposure (`VITE_*`).
- **Reliability & Performance:** Single-node warm API target `< 25 ms` on deterministic routes, `0` errors under 10-thread concurrency (`18.35 ms` median observed), circuit-breaker fallback (`CLOSED`/`OPEN`/`HALF_OPEN`) on external AI failures.
- **Portability & Privacy:** SQLite + MySQL 8.0 `utf8mb4` SQLAlchemy/Alembic schema parity; explicit purpose-specific DPDP consent toggles (`optional`, never gating citizen access).

### 7.4 Hardware, Software & External Interfaces
- **Development/Demo Host:** Apple Silicon macOS (or Linux x86_64/ARM64), Python `3.11+` (`3.13.5` tested), Node.js `18+`, Chrome/modern browser, 4 GB+ RAM.
- **External Interfaces:** Google Gemini REST API (`gemini-2.5-flash`, `gemini-embedding-001`), Browser Web Speech API (client hardware dependent), official Karnataka/Central public HTTPS portals (redirect navigation only).

## Chapter 8: System Architecture and Design
Implemented cleanly in [backend/app/main.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/main.py), modular routers (`backend/app/routers/`), service engines (`backend/app/services/`), ML (`backend/app/ml/`), workflow (`backend/app/workflow/`), cross-module governance (`backend/app/governance/`), and React role layouts (`CitizenLayout.jsx`, `OversightLayout.jsx`, `AdminLayout.jsx`). Complete DFD Levels 0–2, UML Class, Sequence, Activity, Component, State Machine, and Deployment diagrams are documented in [docs/diagrams.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/diagrams.md).

## Chapter 9: Database Design
ORM introspection verifies **`46` relational tables**, **`754` columns**, **`51` foreign keys**, and **`147` indexes** across Alembic revisions `001`–`008_phase9_privacy_security`. Partitioned ER diagrams covering Core Auth/Citizen, Dataset/KB RAG, Index/ML, Workflow Mining, Integrated Governance, and DPDP Privacy domains appear in [docs/diagrams.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/diagrams.md), with exhaustive column-by-column definitions in [docs/database_dictionary.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/database_dictionary.md) and MySQL `utf8mb4` cutover/rollback steps in [docs/mysql_migration_report.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/mysql_migration_report.md).

## Chapter 10: System Implementation
Covers all 14 FastAPI routers (`auth`, `grievances`, `rti`, `applications`, `services`, `assistant`, `citizen_tools`, `analytics`, `admin_assistant`, `admin`, `datasets`, `ml`, `websites`, `workflow`, `governance`, `privacy`), multi-profile `Settings.validate_profile()` (`config.py`), Docker Compose + TLS Nginx templates, macOS single-click launchers (`Run/Stop/Restart_Janadrishti.command`), and React 19 production pages (`vite build`, `sourcemap: false`).

## Chapter 11: Generative AI and RAG Implementation
Implemented via `gemini_client.py` (`google-genai`), `language.py` (`25`-language registry, Kanglish/Hinglish detection, clean hint mapping), `knowledge_pipeline.py` (600/100-token chunking, SSRF/ZIP-bomb guards), `embedding_service.py` (`gemini-embedding-001` + `local-multilingual-hash-256`), and `rag_retriever.py` (BM25 + Semantic RRF `k=60`, effective/superseded filters, `[CITE-N]` validation, OOV impossible-entity rejection). See [docs/final_rag_evaluation.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/final_rag_evaluation.md).

## Chapter 12: Machine Learning Implementation
Implemented across `backend/app/ml/`: multilingual PII masking, dual word+char TF-IDF `FeatureUnion`, `GroupShuffleSplit` preventing `template_family` leakage, calibrated `LinearSVC` (`12`-class complaints), `LogisticRegression` (`7`-class RTI), `KMeans`/`DBSCAN`/`Agglomerative` clustering, `IsolationForest` + statistical IQR/MAD anomaly screening (`MIN_IF_SAMPLES=20`), and SHA-256 integrity-verified `.joblib` persistence (`ml_model_registry`). See [docs/final_ml_evaluation.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/final_ml_evaluation.md).

## Chapter 13: Transparency Index Methodology
Deterministic composite risk prioritization:
$$\text{Risk Score} = 0.30\,I_{\text{breach}} + 0.25\,I_{\text{density}} + 0.15\,I_{\text{RTI}} + 0.15\,I_{\text{dig\_gap}} + 0.15\,I_{\text{variance}}$$
Calculated exclusively from validated raw transactions, consented grievances, RTI counts, and workflow digitization flags using pooled numerators/denominators, strict period isolation (`no_data: true`), weight renormalization on missing indicators, confidence grading, and `4`-profile weight sensitivity testing (`Spearman rho = 1.0`). Interpreted strictly as an administrative review priority metric, never an assertion of corruption.

## Chapter 14: File-Movement and Workflow Analytics (Module C)
`backend/app/workflow/` validates raw `WorkflowEvent` streams (dropping `8/2,766` duplicate/negative-duration records in synthetic benchmarks), aligns journeys to version-pinned `WorkflowDefinition` graphs (`MAE=0.0`, `18` discovered process variants), checks parallel/optional/approved exceptions (`1.000` conformance F1), compares FIFO ordering strictly inside `(service, workflow, version, office, stage, priority)` cohorts, distinguishes approved vs unusual rework (`F1=0.9167`), and renders privacy-suppressed heatmaps & bottlenecks (`RI_INSPECTION` P90 `23.33d`). See [docs/final_workflow_evaluation.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/final_workflow_evaluation.md).

## Chapter 15: Cross-Module Governance Intelligence
`backend/app/governance/` bridges Modules A, B & C via canonical dimension matching (`dimensions.py`), `AuthorizationContext` tiers (`authorization.py`), standardized `EVD-*` snapshots (`aggregator.py`), non-causal Spearman/Pearson statistical checks (`n >= 5` guard), `PROPOSED -> MONITORING` interventions (`assessment.py`), and multi-turn validated oversight narrative synthesis (`assistant_orchestrator.py`).

## Chapter 16: Security, Privacy and Responsible AI
Phase 10 eliminated all `Bandit` medium/high issues (`0` remaining via SHA-256 dedup & `is_unspecified` SSRF checks), eliminated all `pip-audit` CVEs (`PyJWT>=2.10.0` migration across `69` deps, `0` vulns), maintained `0` `npm audit` vulns, enforced strict Citizen Privacy Dashboard controls (`4` optional consents, JSON export, erasure/correction workflows, cache invalidation on withdrawal, `k=5` suppression), and validated `0` SQL/credential leaks across Chrome & unit benchmarks. See [docs/final_security_assessment.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/final_security_assessment.md).

## Chapter 17: Testing and Validation
Full empirical verification spanning automated `pytest` (`80` existing + `7` Phase 10 unit/regression tests), `oxlint` (`0` warnings/errors), Vitest, `vite build` (`0` secrets/`.map`), Alembic `008` migration check, MySQL `--dry-run`, online backup + restore drill (`manage_backups.py`), real Google Chrome Playwright E2E across 3 portals + mobile `390px` (`0` console/page/500 errors), WCAG 2.2 DOM fixes (`0` unlabeled inputs across 7 audited views), `25/25` script PDF/DOCX validation, concurrency load (`0/20` errors), and Gemini outage simulations. See [docs/test_cases.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/test_cases.md), [docs/final_browser_test_report.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/final_browser_test_report.md), [docs/final_accessibility_assessment.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/final_accessibility_assessment.md), and [docs/final_performance_report.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/final_performance_report.md).

## Chapter 18: Experimental Results and Discussion
- **AI Benchmark Remediation:** Original Phase 9 suite (`84/100`, preserved in `phase9_benchmark.json`) improved cleanly to **`100/100`** on corrected regression ([phase10_regression_benchmark.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_regression_benchmark.json)) and **`60/60` (`100.0%`)** on a brand-new disjoint holdout dataset ([phase10_holdout_benchmark.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_holdout_benchmark.json)).
- **Three-Way GenAI Comparison:** Integrated Janadrishti achieved `6/6` (`100%`) grounded checks vs `2/6` for Standalone Gemini (`0` DB/RAG citations) and `CMP-02` Martian false match in Single-Module lookup ([docs/final_ai_evaluation.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/final_ai_evaluation.md)).
- **RAG Ablation (`27` queries):** Keyword (`7.23 ms` median), Semantic (`25.33 ms`), and Hybrid RRF (`25.22 ms`) all achieved `100%` recall/abstention accuracy with strict OOV guards (`docs/final_rag_evaluation.md`).
- **ML Generalization:** Held-out `36`-item unseen challenge benchmark reached `83.33%` (`Macro F1 = 0.8310`, `72.22%` pure TF-IDF ablation); KMeans clustering reached `0.8057` cosine silhouette (`6` clusters).
- **Cross-Module Observed Correlation (`SYNTHETIC`):** `Module C Mean Elapsed Workflow Days` vs `Module B Risk Index` yielded `Spearman rho = 0.7091` (`p = 0.0146`, `n = 11`, association only).
- **Limitations:** Detailed honestly in [docs/research_limitations.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/research_limitations.md).

## Chapter 19: Conclusion
Janadrishti demonstrates that GenAI governance tools can combine accessible, 25-language civic usability with verifiable statutory fidelity, strict DPDP consent controls, statistical process mining, and zero tolerance for hallucinated deadlines or defamatory inference. All academic prototype acceptance gates pass empirically while transparently isolating external institutional dependencies required before public deployment.

## Chapter 20: Future Enhancements
1. Authorized onboarding with Seva Sindhu, Sakala Mission, Bhoomi, and Karnataka eOffice APIs plus verified automated holiday circular sync.
2. Native-speaker legal translation audits across all 23 non-English/Kannada scheduled Indian languages and on-device Indic ASR models.
3. Live MySQL 8.0 `utf8mb4` cutover, KMS-encrypted database/backup vaults, signed TLS ingress, external CERT-In VAPT, and independent human WCAG 2.2 AA certification.

## Chapter 21: References
1. Government of Karnataka, *The Karnataka Guarantee of Services to Citizens (Sakala) Act, 2011*, Official Sakala Portal: `https://sakala.kar.nic.in/`
2. Government of Karnataka, *Seva Sindhu & Nadakacheri Portals*: `https://sevasindhu.karnataka.gov.in/`, `https://nadakacheri.karnataka.gov.in/`
3. Government of India, *The Right to Information Act, 2005* & Karnataka RTI Online: `https://rtionline.karnataka.gov.in/`
4. Government of Karnataka, *Janaspandana (iPGRS)* & *Karnataka Lokayukta*: `https://ipgrs.karnataka.gov.in/`, `https://lokayukta.karnataka.gov.in/`
5. Ministry of Electronics & IT (GoI), *Digital Personal Data Protection Act, 2023*.
6. Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. NeurIPS 2020.
7. Robertson, S., & Zaragoza, H. (2009). *The Probabilistic Relevance Framework: BM25 and Beyond*. Foundations and Trends in Information Retrieval.
8. Cormack, G. V., Clarke, C. L. A., & Buettcher, S. (2009). *Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods*. SIGIR 2009.
9. van der Aalst, W. M. P. (2016). *Process Mining: Data Science in Action*. Springer.
10. Pedregosa, F., Varoquaux, G., Gramfort, A., et al. (2011). *Scikit-learn: Machine Learning in Python*. JMLR 12.
11. Liu, F. T., Ting, K. M., & Zhou, Z.-H. (2008). *Isolation Forest*. IEEE ICDM 2008.
12. Official Documentation: FastAPI, React 19, SQLAlchemy 2.0, Alembic, Google `google-genai` SDK, `PyJWT`, `fpdf2`, `uharfbuzz`, `python-docx`, Vite, Tailwind CSS, and `i18next`.

## Chapter 22: Appendices
- **Appendix A — File Structure & Database Dictionary:** [README.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/README.md), [docs/database_dictionary.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/database_dictionary.md).
- **Appendix B — Benchmark & Validation JSONs:** `phase9_benchmark.json`, `phase10_regression_benchmark.json`, `phase10_holdout_benchmark.json`, `phase10_comparative_eval.json`, `phase10_partc_validation.json`, `benchmark_summary.json`, `phase6_followup_challenge.json`, `workflow_benchmark_summary.json`, `integrated_benchmark.json`.
- **Appendix C — Deployment, Demonstration & Release Checklists:** [docs/deployment_guide.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/deployment_guide.md), [docs/disaster_recovery.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/disaster_recovery.md), [docs/demonstration_guide.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/demonstration_guide.md), [docs/release_checklist.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/docs/release_checklist.md).
