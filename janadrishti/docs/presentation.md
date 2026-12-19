# Project Presentation Slides: Janadrishti (ಜನದೃಷ್ಟಿ)

**24 Concise Final-Defense Slides (VTU / BIT MCA Format)**  
*All empirical charts and office figures below clearly distinguish curated Sakala baseline rules from labeled **SYNTHETIC_DEMONSTRATION** datasets.*

---

### Slide 1: Title Slide
- **Title:** Janadrishti (ಜನದೃಷ್ಟಿ) – GenAI for Governance Transparency in Karnataka
- **Candidate:** Darshan S (`1BI25MC021`), Department of MCA, Bangalore Institute of Technology
- **Project Guide:** Vidya S | **Academic Year:** 2026

### Slide 2: Introduction & Context
- **Sakala Services Act (2011):** Guarantees citizens time-bound delivery of public services in Karnataka.
- **Ground Reality:** Citizens struggle to identify exact service categories, calculate working-day deadlines excluding gazetted holidays, or select between Sakala Appeals, iPGRS, RTI, and Lokayukta.

### Slide 3: Problem Statement
1. Complex statutory rules and fragmented grievance portals confuse ordinary citizens.
2. Language barriers limit access for Kannada, Kanglish, and regional-script speakers.
3. Unverified AI chatbots risk hallucinating default deadlines (e.g., assuming "15 days") or making inappropriate corruption accusations.
4. Administrators lack unified, privacy-preserving visibility across grievance patterns, processing variance, and workflow bottlenecks.

### Slide 4: Existing System & Limitations
- Official portals (`sevasindhu.karnataka.gov.in`, `sakala.kar.nic.in`, `ipgrs.karnataka.gov.in`) operate independently without conversational guidance or cross-language drafting.
- Generic LLMs lack verified Karnataka rule grounding, expose no database auditability, and cannot enforce statutory RBAC boundaries.

### Slide 5: Research Gap
- **Gap 1:** Multilingual citizen AI assistants combining deterministic SLA calendars with verified RAG abstention (`"Insufficient information"` when unverified).
- **Gap 2:** Connecting Module A citizen records (strictly consent-gated), Module B composite transparency & ML anomaly screening, and Module C confidential workflow mining under one non-causal authorization gateway.

### Slide 6: Proposed System Overview
- Three-portal role-isolated web platform (`CITIZEN`, `OVERSIGHT_OFFICER`, `ADMIN`) backed by `46` relational tables, Gemini `gemini-2.5-flash` + `gemini-embedding-001`, hybrid RAG, ML pipelines, and raw-event process mining.

### Slide 7: Core Objectives & Scope
- Bilingual/25-language Citizen Assistant + voice support + verified portal navigation (`22+` links).
- Deterministic Sakala deadline & compensation calculator + 5-mechanism grievance router + HarfBuzz PDF/DOCX petition writer.
- Five-indicator Transparency-Risk / Upgrade-Need Index + ML complaint/RTI/anomaly intelligence.
- Privacy-restricted File-Movement & Bottleneck Analytics (Module C) + DPDP consent controls.

### Slide 8: System Architecture
- **Presentation:** React 19 + Vite + Tailwind + i18next (`25` languages, `ur`/`ks` RTL, WCAG DOM audited).
- **Application & Security:** FastAPI + `PyJWT` + `bcrypt` + SSRF/SQL/Prompt-Injection/CSV guards + multi-profile fail-safe config.
- **Persistence:** SQLite (active local dev/demo) & MySQL 8.0 `utf8mb4` staged via Alembic `008` (`46` tables, `51` FKs, `147` indexes).

### Slide 9: Module A — Citizen Grievance Assistant
- Unified Citizen Dashboard, AI Assistant (`25` languages + Kanglish/Hinglish detection), Sakala Checker (`resolve_sakala_service` hybrid matching), Grievance Router (`SAKALA_APPEAL`, `IPGRS`, `RTI`, `DEPARTMENTAL_APPEAL`, `LOKAYUKTA` with strict restraint), and Complaint/RTI/First Appeal PDF & DOCX generation.

### Slide 10: Module B — Transparency Diagnostic & Index
- Aggregates raw consented grievances, RTI applications, service transactions, and digitization gaps by office, service, and reporting period (`no_data: true` isolation with zero silent period fallback).

### Slide 11: Module C — File-Movement & Official-Step Analytics
- Requires secondary `file_analytics_authorized` clearance. Reconstructs journeys from raw `WorkflowEvent` telemetry against versioned `WorkflowDefinition` rules (`MAE=0.0`, `18` discovered variants on synthetic logs), detecting bottlenecks (`RI_INSPECTION` P90 `23.33d`), rework, and comparable FIFO deviations.

### Slide 12: Generative AI & Verified Hybrid RAG
- Indexed `13` verified baseline documents (`24` chunks) using BM25 + semantic cosine + **Reciprocal Rank Fusion (`k=60`)**.
- Strict `[CITE-N]` post-generation citation check & OOV impossible-entity rejection (e.g., `"Martian land"` / `"Moon colony khata"` -> abstains with `0` hits).
- Resilient circuit breaker handles Gemini `429`/`503`/timeout outages gracefully.

### Slide 13: Machine Learning Methodology (Synthetic Corpus Evaluation)
- Leakage-free `GroupShuffleSplit` across `1,440` multilingual grievances: `TFIDF_CALIBRATED_LINEAR_SVC` selected (`76.16%` val Macro F1 `0.7191`; `83.33%` / `72.22%` pure-TFIDF ablation on independent 36-item Challenge Set).
- `KMeans` semantic clustering (`6` clusters, cosine silhouette `0.8057`), `IsolationForest` + IQR/MAD outlier screening (`MIN_IF_SAMPLES=20`).

### Slide 14: Five-Indicator Transparency Index Formula
- Weighted Composite Index (0–100): **SLA Breach Rate (`30%`) + Complaint Density (`25%`) + RTI Transparency Patterns (`15%`) + Digitization Gap (`15%`) + Processing-Time Variance (`15%`)**.
- Supports missing-data weight renormalization, pooled numerators/denominators, and administrative review prioritization (never a corruption score).

### Slide 15: Workflow Reconstruction & Process Mining
- Filters duplicate/negative-duration events (`8/2,766` excluded in synthetic benchmark), classifies mandatory omissions, reorderings, parallel overlap, approved exceptions, open stages (`1.000` F1), and rework (`0.9167` F1).

### Slide 16: Database Architecture (`46` Tables)
- Spans Core Catalog/Auth (`users`, `departments`, `services`, `offices`), Module A (`grievances`, `rti_requests`, `holiday_calendar`), RAG/Ingestion (`dataset_imports`, `knowledge_documents`, `knowledge_chunks`), Module B/ML (`transparency_indicators`, `ml_model_registry`, `complaint_clusters`), Module C (`workflow_definitions`, `workflow_events`, `reconstructed_file_journeys`), Governance (`integrated_assessments`, `governance_interventions`), and DPDP Privacy (`consent_records`, `privacy_requests`, `retention_policies`, `security_incidents`).

### Slide 17: Security, Privacy & DPDP Controls
- Migrated JWT to `PyJWT>=2.10.0` (`pip-audit: 0` CVEs across `69` packages; `npm audit: 0`; `Bandit: 0` med/high issues).
- `4` independent DPDP citizen consent switches with instant cache/opt-out propagation, `k=5` small-cell suppression, external AI internal-data blocker, and `0` raw SQL leaks in Oversight Assistant.

### Slide 18: Multilingual (25 Languages) & Voice Architecture
- `100%` key parity across `25` locale bundles, Kannada default, dynamic Urdu/Kashmiri RTL layout (`dir="rtl"`), and verified PDF (HarfBuzz) + DOCX rendering across all `25` scripts (`15` Phase 9 + `10` Phase 10 `as/brx/doi/kok/mai/mr/ne/sa/tcy/kfa`).
- Web Speech STT/TTS includes explicit privacy notice & editable transcript box (OS/Chrome speech-pack dependent).

### Slide 19: Experimental Results Summary
- **Phase 9 -> Phase 10 Benchmark:** Remediated all 16 failures (`84/100` -> `100/100`); **Disjoint Holdout (`H001–H060`):** `60/60 (100%)`.
- **3-Way GenAI Comparison:** Integrated Janadrishti `6/6` (`100%` grounded) vs Standalone Gemini (`2/6` grounded, `0` citations) vs Single-Module (`false Martian match`).
- **Index Sensitivity:** `Spearman rho = 1.0` across weight perturbations; **Cross-Module (`SYNTHETIC`):** Workflow elapsed days vs Risk Index `rho = 0.7091` (`p = 0.0146`, association only).
- **Performance:** `2.16 ms` warm Sakala API; `0/20` errors at 10-thread concurrency (`18.35 ms` median).

### Slide 20: System Demonstration Flow
- Live local Chrome verification across all 3 portals (`0` console/page/500 errors, `0` unlabeled controls, `390px` responsive mobile verified), launched via single-click `Run_Janadrishti.command` on isolated synthetic demo showcase data.

### Slide 21: Research & Operational Limitations
- Quantitative Index, ML & Module C numbers use synthetic demonstration corpora rather than live state government feeds.
- Regional legal translations outside EN/KN require certified linguistic review; MySQL `utf8mb4`, TLS `nginx.https.conf`, KMS backups, & third-party VAPT/WCAG certifications remain pre-production prerequisites.

### Slide 22: Conclusion
- Delivered a unified, privacy-preserving, grounded bilingual governance transparency platform advancing from simple rule prompting to audited multi-module architecture with honest abstention and reproducibility.

### Slide 23: Future Enhancements
- Official Seva Sindhu / iPGRS / eOffice API onboarding with institutional MoUs & digital signatures (`e-Pramaan` / `DigiLocker`).
- Certified multilingual legal glossaries across all 25 scheduled Indian languages & on-premise Indic speech models.
- Accredited MySQL HA + KMS + CERT-In security audit sign-off for municipal pilot deployment.

### Slide 24: References & Primary Sources
- Karnataka Sakala Services Act, 2011 (`sakala.kar.nic.in`); Right to Information Act, 2005 (`rtionline.karnataka.gov.in`); Janaspandana iPGRS (`ipgrs.karnataka.gov.in`); Karnataka Lokayukta (`lokayukta.karnataka.gov.in`); Digital Personal Data Protection Act, 2023; Lewis et al. (2020) RAG; Cormack et al. (2009) RRF; Robertson & Zaragoza (2009) BM25; van der Aalst Process Mining; Pedregosa et al. (2011) `scikit-learn`; FastAPI, React, SQLAlchemy & Alembic documentation.
