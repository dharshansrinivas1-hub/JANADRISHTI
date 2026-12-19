# Janadrishti — Complete Project-Specific Viva Examination Guide (105 Q&As)

> **Defense Integrity Principle:** Every answer below matches the actual verified codebase and artifacts (`v5.0-phase10`). Where features rely on synthetic data or await external government authorization, that scope is stated honestly.

---

## Section 1: Project Motivation, Architecture & Objectives (Q1–Q15)
**Q1. What is Janadrishti and what civic problem does it solve?**  
A multilingual GenAI governance transparency platform helping Karnataka citizens verify Sakala SLAs, choose the right redressal channel (Sakala Appeal, iPGRS, RTI, Departmental Appeal, Lokayukta), and draft formal petitions, while providing Oversight Officers diagnostic Transparency Index and Module C workflow bottleneck analytics.

**Q2. What are the three core modules of Janadrishti?**  
Module A (Citizen Grievance Assistant), Module B (Transparency Diagnostic, 5-Indicator Index & ML Intelligence), and Module C (Restricted File-Movement & Official-Step Process Mining).

**Q3. Why did you split the system into three separate portals (`Citizen`, `Oversight`, `Admin`)?**  
To prevent privilege creep and privacy leaks: Citizen private chats/drafts must not be browsed by Admins, Admins manage system configuration without viewing confidential desk-level file steps, and Module C workflow analytics require explicit Oversight clearance (`file_analytics_authorized=True`).

**Q4. Which tech stack powers the frontend, backend, database, and AI layers?**  
React 19 + Vite + Tailwind + `i18next` (`25` locales), FastAPI + Python 3.13 + Pydantic v2 + `PyJWT` + `bcrypt`, SQLAlchemy ORM + Alembic (`008`) supporting SQLite (dev/demo) & MySQL 8.0 `utf8mb4`, `google-genai` (`gemini-2.5-flash` + `gemini-embedding-001`), `scikit-learn`, and `fpdf2` + `uharfbuzz` + `python-docx`.

**Q5. Why does the active MacBook workspace run SQLite while the synopsis cites MySQL?**  
SQLite guarantees zero-dependency local testing and single-click demonstration startup (`Run_Janadrishti.command`), while full `46`-table MySQL 8.0 `utf8mb4` compatibility and non-destructive cutover/rollback tooling (`scripts/migrate_sqlite_to_mysql.py`, `docker-compose.prod.yml`) are prepared cleanly without unapproved live DB cutover.

**Q6. What is the difference between a live government integration and Janadrishti's current prototype?**  
Janadrishti does not scrape or authenticate into live Seva Sindhu/Bhoomi/eOffice APIs (which require state institutional MoUs and API credentials); instead, it verifies URL navigation (`22+` official portals), uses curated rules + citizen-supplied dates, and evaluates Modules B & C on clearly labeled `SYNTHETIC_DEMONSTRATION` datasets alongside authorized CSV/XLSX/JSON ingestion.

**Q7. Why is FastAPI preferred over Flask or synchronous frameworks?**  
Native ASGI concurrency, strict Pydantic schema validation, clean dependency injection for JWT/RBAC (`get_current_user`, `RoleChecker`), and environment-gated OpenAPI docs (`ENABLE_API_DOCS=false` in production profiles).

**Q8. How does Janadrishti isolate configuration profiles across dev and production?**  
`Settings.validate_profile(strict=True)` in `backend/app/config.py` inspects `APP_ENV` (`development`, `testing`, `academic_demo`, `staging`, `production`) and refuses startup in `staging`/`production` if default/weak `SECRET_KEY`, `*` CORS, `DEV_MODE=true`, or `/docs` exposure is detected.

**Q9. What does `Run_Janadrishti.command` verify before opening Chrome?**  
It resolves relative paths cleanly, verifies Python `.venv`, Node.js/npm, installs missing dependencies only when manifests changed, initializes the schema non-destructively, handles ports `:8000`/`:5173`, builds minified non-sourcemap `dist/`, verifies `/api/health`, and launches Google Chrome.

**Q10. How does `Stop_Janadrishti.command` avoid killing unrelated system processes?**  
It tracks PID files under `logs/.pids/` and checks `ps -p <pid> -o command=` to ensure only `uvicorn ... app.main:app` and `vite` processes started by Janadrishti are signaled, leaving pre-existing `mysqld` or system shells untouched.

**Q11. How do you ensure `gemini_client.py` loads `backend/.env` regardless of working directory?**  
`config.py` resolves `.env` using `Path(__file__).resolve().parent.parent` (`pathlib`) rather than relying on current terminal `os.getcwd()`, plus `refresh_env_if_changed()` hot-reloads key updates cleanly.

**Q12. What happened when Google deprecated `google.generativeai`?**  
The project migrated cleanly to the supported `google-genai` SDK (`from google import genai; client = genai.Client(...)`) with separated embedding (`gemini-embedding-001`) and generation (`gemini-2.5-flash`) pipelines.

**Q13. What was your Research Gap compared to standard civic chatbots?**  
Existing civic bots either rely on static FAQs or ungrounded LLMs that hallucinate default 15-day SLAs or slander officers; Janadrishti fuses deterministic law math, strict RAG abstention, 5-channel legal routing, DPDP consent, and cross-module process mining.

**Q14. What happens to citizen records when `scripts/reset_demo_db.py` runs?**  
It explicitly checks `(demo_db.resolve() == (BACKEND_DIR / "janadrishti.db").resolve())` and raises a `RuntimeError` if targeted at the active live database, generating only an isolated synthetic showcase file.

**Q15. How did Phase 10 confirm single-command build hygiene on frontend and backend?**  
`oxlint` (`0` warnings/errors), `vitest` (`26+` tests), `vite build` (`sourcemap: false`, `0` `.map` files), `pytest` (`87+` tests), `Bandit` (`0`), `pip-audit` (`0`), and `npm audit` (`0`).

---

## Section 2: Generative AI, RAG, Embeddings, BM25 & RRF (Q16–Q35)
**Q16. Why did Janadrishti eliminate default `15`-day SLA fallbacks?**  
Statutory deadlines vary sharply by service (`7`, `15`, `21`, `30`, `60` days or municipal-tier variations); assuming `"15 days"` when a rule is missing causes legal misinformation (`test_phase3_rag.py` and `test_phase10_final.py` enforce zero fabrication).

**Q17. Explain your chunking strategy in `knowledge_pipeline.py`.**  
Uploaded PDF/DOCX/TXT/HTML/JSON documents are scrubbed against prompt injections, stripped cleanly into text pages, and split into structure-aware overlapping chunks (`RAG_CHUNK_TOKENS = 600`, `RAG_CHUNK_OVERLAP_TOKENS = 100`) linked back to parent page numbers and verification metadata.

**Q18. How does SSRF protection work when Admins ingest an official web URL?**  
`_validate_host_not_internal` in `knowledge_pipeline.py` (and `security.py`) enforces `http`/`https`, blocks `.local`, resolves DNS, and checks `ipaddress` flags (`is_private`, `is_loopback`, `is_link_local`, `is_reserved`, `is_multicast`, `is_unspecified`).

**Q19. Why use Hybrid RAG instead of pure vector similarity or pure keywords?**  
BM25 captures exact statutory identifiers (`"Section 6(1)"`, `"TRAN-DL"`, `"GSC"`), while dense cosine similarity (`gemini-embedding-001` or `local-multilingual-hash-256`) handles paraphrased or mixed-language concepts (`"Income certificate apply madbeku"`).

**Q20. Explain Reciprocal Rank Fusion (RRF) used in `rag_retriever.py`.**  
For each candidate chunk $i$, $\text{RRF}(i) = \frac{1}{k + \text{rank}_{\text{BM25}}(i)} + \frac{1}{k + \text{rank}_{\text{sem}}(i)}$ with smoothing constant $k=60$, plus small priority boosts for language match, verified official classification, and current effective dates.

**Q21. Why did `"Martian land registration fee"` falsely match in Phase 9 and how was it fixed?**  
Because `"land"`, `"registration"`, and `"fee"` matched 3/4 tokens in `CATALOG-STAMP-EC` (`0.75 >= 0.50`). Phase 10 tracks `corpus_df` across all chunks and rejects low-coverage queries carrying out-of-domain OOV qualifiers (`unverified_oov_tokens`) **even when a partial bridge term matches** (`"Moon colony khata"`).

**Q22. Why did `"Income certificate apply madbeku"` fail in Phase 9?**  
Kanglish verb `"madbeku"` and its expanded hint `"check"` were not excluded as intent fillers, dropping concrete token match ratio to `1/3` (`< 0.50`). Excluding Kanglish/Kannada helper verbs in `_intent_fillers` and tightening `language.py` hints lifted retrieval to `100%`.

**Q23. How are `[CITE-N]` citations validated against hallucinations?**  
Post-generation checks extract all `[CITE-N]` markers from LLM prose and confirm every referenced citation index corresponds to an actual verified chunk returned for that query (blocking fabricated references like `[CITE-99]`).

**Q24. What does `knowledge_documents` store to prevent stale or draft law leakage?**  
Each document stores `verification_status` (`DRAFT`, `PENDING_VERIFICATION`, `VERIFIED`, `REJECTED`, `SUPERSEDED`, `ARCHIVED`), `effective_date`, `expiry_or_superseded_date`, `sha256`, and `source_classification`; RAG queries filter strictly to active verified records.

**Q25. How do OCR-less scanned government PDFs behave?**  
`extract_document_pages` checks extracted text yield and safely refuses image-only PDFs with an explicit OCR status message unless host Tesseract OCR is provisioned, avoiding blank indexed chunks.

**Q26. Explain your Three-Way Comparative GenAI findings.**  
Across `6` controlled prompts, Standalone Gemini (`1015.07 ms` live) produced `0` verified DB citations and cannot enforce RBAC; Single-Module catalog lookup misclassified `"Martian Land"` via bare `"land"` matching; Integrated Janadrishti passed `6/6` (`100%`) grounded/security checks (`52.94 ms` deterministic median).

**Q27. What triggers the Gemini Circuit Breaker and how does it recover?**  
Consecutive transient API errors (`429`, `503`, `TimeoutError`) trip the circuit breaker from `CLOSED` to `OPEN` (e.g., at `3` failures with `30 s` cooldown), serving deterministic grounded fallbacks immediately instead of stalling requests until `HALF_OPEN` probes succeed or an admin resets it.

**Q28. Does Janadrishti send restricted `AUTHORIZED_INTERNAL_GOVERNMENT` rows to external Gemini APIs?**  
No. Privacy safeguards (`privacy_service.py`, `embedding_service.py`) block confidential/authorized internal records from external Gemini embedding or completion payloads.

**Q29. Explain the Controlled Query Planner in `assistant_orchestrator.py`.**  
Instead of letting an LLM author raw SQL strings against the database, user queries are parsed deterministically for scope, filters (`office`, `service`, `period`), and RBAC clearance, dispatching strictly pre-registered analytical functions (`ANALYTICAL_TOOL_REGISTRY`) with post-generation numeric and SQL-leak checks.

**Q30. Why does the Oversight Analytics Assistant validate numbers in Gemini prose?**  
`_collect_allowed_numbers` ensures any numbers synthesized by Gemini appear in the verified `EVD-*` evidence snapshot (`assistant_orchestrator.py`), catching hallucinated percentages or fabricated SLA durations.

**Q31. How is multi-turn conversation scope prevented from leaking across users?**  
`GovernanceAssistantLog` / assistant session stores scope filters keyed cleanly by authenticated user ID + session ID with an explicit UI **Reset Scope** control (`POST /api/oversight/assistant/reset`).

**Q32. Why did `"Birth Certificate"` and `"Residence Certificate"` fail Q019/Q020 in Phase 9, and why didn't you simply hardcode 7 days?**  
Because Karnataka municipal vs Nadakacheri tiers vary across notifications and no primary gazette PDF was ingested for them; Phase 10 honors completion confirmation (`status="Completed"`) while keeping `statutory_days=None` (`rule_verified=False`) to never fabricate statutory SLAs.

**Q33. How does `resolve_sakala_service` resolve `"Driving License Renewal"` or `"EC"` safely?**  
Using a layered hybrid strategy: exact `service_code`, normalized Kannada/English name, boundary-safe abbreviation matching (`\bec\b`, preventing `"certificate"` collisions!), controlled aliases (`"Driving License Renewal"` -> `TRAN-DL` with an explicit verification notice), token-overlap + `SequenceMatcher`, and `clarification_candidates` on ties.

**Q34. Why did `"My Sakala Income Certificate GSC123456 is overdue by 10 days"` route wrong before Phase 10?**  
`GOV_ABBREVIATIONS` split `"gsc123456"` into `"gsc"` and injected `"services"`, pushing `search_rules` to `REV-LAND` (`Land Conversion & RTC / Mutation Services`), and missing date input skipped the overdue `SAKALA_APPEAL` check. Both were fixed cleanly.

**Q35. Explain Lokayukta restraint in `grievance_router.py`.**  
Simple processing delays, minor pendency, or unverified grievances route to `SAKALA_APPEAL`, `IPGRS`, or `DEPARTMENTAL_APPEAL`; `LOKAYUKTA` is surfaced only when explicit bribery/corruption demands carry concrete evidentiary cues (audio/video/receipt/witness proof) or persistent documented maladministration across prior unresolved escalations.

---

## Section 3: Machine Learning, Clustering & Anomaly Detection (Q36–Q55)
**Q36. Which supervised algorithms were compared for 12-category complaint classification?**  
`TFIDF_CALIBRATED_LINEAR_SVC` (`CalibratedClassifierCV`), `TFIDF_LOGISTIC_REGRESSION`, `TFIDF_MULTINOMIAL_NB`, and `SEMANTIC_EMBEDDING_LOGISTIC_REGRESSION` using word + character n-gram `FeatureUnion`.

**Q37. How did you prevent data leakage during ML evaluation?**  
Used `GroupShuffleSplit` keyed by `template_family` (`0` overlap verified between Train `878`, Val `281`, and Test `281` in `phase6_followup_challenge.json`) and fit TF-IDF vectorizers strictly on Train.

**Q38. Why did Test F1 hit 1.000 while Validation Macro F1 was 0.7191?**  
Phase 6 follow-up audit diagnosed three factors cleanly: lower phrasing diversity (`2.05` avg copies) in Test, minority Indic scripts (`hi`, `ta`, `te`, `mr`, `ur`, `ml`) landing heavily in Validation, and `_MULTILINGUAL_CONCEPT_HINTS` alignment (`with_hints=1.000` vs `without_hints=0.6953`).

**Q39. How did you verify true generalization beyond synthetic templates?**  
Evaluated a separately authored `36`-item Challenge Set across `12` categories × English/Kannada/Kanglish (`83.33%` accuracy / `0.831` Macro F1 with concept hints; `72.22%` / `0.7246` pure TF-IDF ablation).

**Q40. What ML algorithm classifies RTI requests and how does it compare to Phase 5 rules?**  
7-category `TFIDF_LOGISTIC_REGRESSION` (`1.0000` on `n=96` synthetic Test) outperformed Phase 5 keyword rules (`0.8438` -> `1.0000` binary transparency accuracy, `+0.1562`), while falling back to Phase 5 rules automatically if no model is active.

**Q41. How are trained ML models protected from file tampering?**  
`MLModelRegistry` persists serialized `.joblib` models alongside SHA-256 checksums (`backend/ml_artifacts/`); any mismatch on load raises `ValueError("integrity mismatch")` before inference (`test_phase6_ml.py`).

**Q42. What happens to ML eligibility if a citizen consents only to anonymized analytics?**  
Citizen grievances opt-ins differentiate `MODULE_B_ANONYMIZED_ANALYTICS` vs `ML_MODEL_TRAINING`; training pipelines block records lacking explicit `ML_MODEL_TRAINING` consent (`test_phase6_ml.py`).

**Q43. Explain how PII is removed prior to ML training.**  
`preprocess_governance_text` applies multilingual regex redaction scrubbing Aadhaar-like 12-digit IDs, 10-digit phone numbers, emails, and GSC references while preserving Kannada/Indic Unicode scripts intact.

**Q44. Compare the clustering algorithms evaluated on synthetic complaints (`n=202`).**  
`KMeans` (`k=6`, cosine silhouette `0.8057`, Davies-Bouldin `0.6405`), `AgglomerativeClustering` (`0.8057`, `0.6405`), and `DBSCAN` (`k=5`, `0.8022`, `0.6873`, `0` noise) — visualized via 2D PCA (`[32.64%, 25.57%]` variance explained).

**Q45. Why can cosine similarity retrieval NOT auto-delete or merge duplicate complaints?**  
Similarity surfaced to Oversight (`NONE_READ_ONLY_FLAG`) aids pattern triage; legally distinct citizen filings must never be silently merged or erased by an unsupervised similarity threshold.

**Q46. How does administrative anomaly screening work without accusing officers of corruption?**  
Service-normalized `IsolationForest` combined with statistical IQR, Modified Z-Score (`MAD==0` safe), and P90 baselines screens extreme duration outliers (`4` synthetic outliers across `1,995` records), explicitly labeled *statistical process outliers for administrative review*.

**Q47. Why did Phase 8 raise `MIN_IF_SAMPLES` to `20` in anomaly screening?**  
Because Isolation Forest splits become erratic on tiny office cohorts (`n < 20`), small cohorts fall back strictly to interpretable deterministic statistical baselines.

**Q48. Can classification accuracy prove corruption detection?**  
Never. Classifier metrics measure text categorization accuracy on synthetic labels, not real-world misconduct detection.

**Q49. How are emerging issues detected across quarters?**  
Comparing topic cluster shares between reporting periods (currently `2_PERIOD_COMPARISON_DELTA` between `2026-Q3` and `2026-Q4`, designed cleanly for multi-quarter expansion once `>= 3` periods exist).

**Q50. Why keep both deterministic rule fallbacks and ML classifiers?**  
During cold-starts, missing consent, or low sample sizes, deterministic Phase 5 rules ensure uninterrupted analytical functionality without silent failures.

**Q51. How do ML insights enter the Transparency Diagnostic page?**  
Read-only summary aggregates (`ml_insights`) highlight dominant predicted complaint friction topics per office alongside statutory indicators.

**Q52. How does Admin manage model lifecycles?**  
Via `AdminMLPanel.jsx` and `/api/ml/*`: train models on eligible consented/synthetic data, inspect validation confusion matrices, activate verified artifacts, or roll back cleanly to a prior registered model version.

**Q53. Why use dual word + character n-gram TF-IDF features?**  
Word n-grams capture semantics across English/romanized terms, while character n-grams generalize across morphological suffixes in Kannada (`-ಅಲ್ಲಿ`, `-ಇಂದ`, `-ಗಳು`) and spelling variations.

**Q54. How does `semantic_embedding` classification handle offline test runs?**  
Falls back seamlessly to deterministic `local-multilingual-hash-256` projection vectors (`0.0004 ms/doc` inference) when external Gemini embedding calls are disabled.

**Q55. What limits the generalizability of current ML scores?**  
Small/synthetic sample diversity outside EN/KN means production deployment would require retraining and recalibration on audited real bilingual grievances.

---

## Section 4: Transparency Index, Process Mining & Cross-Module Integration (Q56–Q75)
**Q56. State the five weighted indicators of the Transparency-Risk / Upgrade-Need Index.**  
`30%` SLA Deadline Breach Rate + `25%` Complaint Density (`/1,000` applications) + `15%` RTI Transparency-Intent Share + `15%` Stage-Weighted Digitization Gap + `15%` Processing-Time Variance (`IQR`/`CV`).

**Q57. How does pooled aggregation avoid Simpson's paradox or weighted mean distortion across an office?**  
Department/office rollups sum exact pooled numerators and denominators (`total breached / total eligible transactions`) and pooled variance rather than taking unweighted averages of service percentages.

**Q58. What happens if an office lacks data for one of the five indicators?**  
The indicator remains explicitly `null` (`MISSING_DENOMINATOR` / `EXCLUDED_BY_CONSENT`), and remaining active indicator weights are renormalized proportionally while lowering the office's Confidence Grade (`Low`/`Medium` vs `High`).

**Q59. What happens when someone selects an empty reporting period like `2025-Q1`?**  
`transparency_engine.py` strictly returns `no_data: true` ("No data available for the selected reporting period") — never silently substituting rows from another quarter (`test_phase5_transparency.py`).

**Q60. How does weight sensitivity analysis validate Index stability?**  
Shifting Delay (`+10%`), Complaint (`+10%`), or Digitization (`+10%`) vs default baseline weights across `2026-Q4` preserved top-risk office orderings with `Spearman rho = 1.0` (`max_rank_shift = 0`).

**Q61. What fixed a Phase 5 recalculation caching edge case in Phase 6?**  
Counting only row counts missed updates when existing timestamps or consent flags changed. Phase 6 introduced content-aware SHA-256 `_compute_input_signature` over record revisions plus automatic non-blocking recalculation triggers on grievance/RTI updates.

**Q62. How does Module C reconstruct a file's lifecycle from raw events?**  
`reconstruction.py` validates timestamp order (`exit >= entry`), removes duplicate `event_uid`s (`8/2,766` excluded cleanly in Phase 7 synthetic validation), matches each file against its exact pinned `workflow_version` definition, and computes calendar/working dwell times in `Asia/Kolkata`.

**Q63. How does Module C handle parallel workflow branches and approved exceptions?**  
Parallel branches allowing overlapping timestamps are evaluated as conformant (`1.000`), optional stages omitted are accepted (`0.9896`), and documented exception tags skip mandatory penalties (`1.000` F1).

**Q64. Why were FIFO queue comparisons refactored in Phase 8?**  
Comparing files solely by `stage_id` mixed urgent/complex services with routine applications. Grouping strictly by `(service_name, workflow_code, workflow_version, office_name, stage_id, priority_category)` prevents false FIFO jump alerts.

**Q65. What distinguishes approved rework from anomalous looping?**  
Explicitly tagged clarification/resubmission revisits (`rework_classification`) are separated from repeated back-and-forth stage ping-pong (`rework F1 = 0.9167`).

**Q66. Why does `work_start_timestamp` stay `None` (`"Unavailable"`) instead of estimating officer idle time?**  
Without distinct assignment vs active-start timestamps in upstream event logs, guessing staff-level handling speed violates evidence integrity and unfairly blames front-line clerks.

**Q67. Explain how `backend/app/governance/` aligns disparate modules.**  
`dimensions.py` enforces canonical normalization across `(office, service, department, period, source_classification)` via `assert_strict_compatibility` before `aggregator.py` generates standardized `EVD-*` evidence cards.

**Q68. What cross-module correlation did Janadrishti observe, and does it prove causation?**  
Across `n=11` synthetic office-service units (`integrated_benchmark.json`), `Module C Mean Elapsed Workflow Days` correlated with `Module B Transparency-Risk Index` (`Spearman rho = 0.7091`, `p = 0.0146`; `Pearson r = 0.7793`, `p = 0.0047`). This strictly measures co-occurrence in synthetic data — **never** proof of causation.

**Q69. Explain the governance intervention lifecycle (`PROPOSED -> MONITORING`).**  
Interventions start as `PROPOSED` grounded in `EVD-*` evidence, progress through `UNDER_REVIEW` -> `APPROVED` -> `MONITORING`, and compute quantitative `before_after` deltas when subsequent quarterly data is ingested.

**Q70. How are `Citizen`, `Admin`, `Standard Officer`, and `Oversight Officer` differentiated in `authorization.py`?**  
Into four crisp clearance tiers: `PUBLIC_CITIZEN`, `ADMIN_MONITORING` (excludes Module C desk steps & private drafts), `OVERSIGHT_STANDARD` (Modules A+B aggregate), and `OVERSIGHT_MODULE_C` (`100%` coverage). Cache keys incorporate authorization tier to prevent cross-tier cache leakage.

**Q71. How does complementary small-cell suppression protect privacy (`k=5`)?**  
Categories below `k=5` records are suppressed (`<5`), and secondary largest cells are also masked when revealing only one small cell would allow subtraction back-calculation from totals.

**Q72. What distinguishes synthetic vs verified public vs authorized internal data in UI & DB?**  
Explicit `source_classification` column & UI filter/badges (`SYNTHETIC_DEMONSTRATION`, `VERIFIED_PUBLIC_GOVERNMENT`, `AUTHORIZED_INTERNAL_GOVERNMENT`, `CONSENTED_CITIZEN_DATA`) enforced at SQL query time.

**Q73. Explain deterministic deadline math in `sakala_checker.py`.**  
Uses `Asia/Kolkata` (`ZoneInfo`), separates working days (Mon–Sat excluding verified Sundays & `holiday_calendar` rows + optional 2nd/4th Saturdays) from calendar days, freezes delay at `actual_completion_date` if delivered, and emits `holiday_uncertainty_note` if the calendar year lacks verified notifications.

**Q74. How are indicative Sakala compensation amounts handled legally?**  
Only when verified `Rs 20/day` (`max Rs 500`) Section 18 provisions exist in the verified rule AND overdue > 0, `assess_compensation_eligibility` returns an *indicative calculation* clearly flagged as non-binding pending Competent Officer review.

**Q75. Why does the Oversight Dashboard show a Confidence Grade alongside every Risk Score?**  
Because offices with low sample sizes or missing indicators (`MISSING_DENOMINATOR`) should not rank equally with high-coverage peers (`High` vs `Low` confidence).

---

## Section 5: Security, Database, Multilingual, Testing & Deployment (Q76–Q105)
**Q76. Why did you migrate from `python-jose` to `PyJWT` in Phase 10?**  
`pip-audit` identified `PYSEC-2026-4298` (`python-jose 3.5.0`) and `PYSEC-2026-1325` (`ecdsa 0.19.2`). Migrating HS256 JWT handling to `PyJWT>=2.10.0` preserved token compatibility while eliminating both CVEs (`0` vulnerabilities across 69 scanned dependencies).

**Q77. How does token invalidation handle logouts and password rotations?**  
Every token includes a unique UUID `jti` checked against `revoked_tokens` on logout/change, AND user records update `token_valid_after_ts` upon password rotation so all earlier active JWTs fail immediately (`test_security_hardening.py`).

**Q78. How does Janadrishti block SQL injection and XSS?**  
Parameterized SQLAlchemy ORM queries (zero raw concatenated SQL), strict Pydantic v2 validation, output escaping via React JSX, nginx/backend CSP headers (`script-src 'self'`), and controlled planner tool whitelisting.

**Q79. How are uploaded CSV/XLSX spreadsheets protected against Excel formula injection?**  
`dataset_ingestion.py` neutralizes leading formula trigger characters (`=`, `+`, `-`, `@`, tab/CR) and validates column schemas in an uncommitted staging preview (`PREVIEW_READY`) before Admin confirmation.

**Q80. How many tables, foreign keys, and indexes exist in the final database schema?**  
Verified by ORM introspection: **`46` relational tables**, **`754` columns**, **`51` foreign keys**, and **`147` indexes** across Alembic revisions `001`–`008_phase9_privacy_security`.

**Q81. How are database backups verified in Phase 10?**  
`scripts/manage_backups.py` uses SQLite's online backup API, computes SHA-256 digests into `backups/manifest.json`, verifies `PRAGMA integrity_check == ok`, counts rows across all `46` tables, and executes an automated isolated temporary-DB restore drill.

**Q82. Explain the role of Alembic in both SQLite and MySQL environments.**  
Alembic versions (`001`–`008`) track incremental schema evolution reproducibly, complemented by `scripts/migrate_sqlite_to_mysql.py` (`--dry-run` verified) for transactional SQLite->MySQL `utf8mb4` copying and row/hash parity checks.

**Q83. How does DPDP citizen consent work end-to-end?**  
Citizens control `4` independent opt-in purposes on `/citizen/profile` (optional — never blocking assistant/Sakala access), download full JSON personal exports, submit correction/erasure `privacy_requests`, and withdrawing consent immediately propagates to `grievances`, invalidates evidence caches, and flags affected ML models.

**Q84. How does Janadrishti detect and classify `25` languages including Kanglish & Hinglish?**  
`detect_language` in `language.py` scans script Unicode ranges (`\u0C80-\u0CFF` Kannada, Devanagari, Ol Chiki `sat`, Meitei Mayek `mni`, Arabic `ur`/`ks`) alongside lexicon/phrase rules for romanized Kanglish (`madbeku`, `nanna`) and Hinglish (`kaise`, `shikayat`).

**Q85. How do Urdu (`ur`) and Kashmiri (`ks`) RTL layouts avoid reversing English IDs or GSC numbers?**  
Switching to `ur`/`ks` flips `document.documentElement.dir = "rtl"` dynamically while protected identifiers, emails, and GSC references carry `.rtl-keep-ltr` (`direction: ltr; unicode-bidi: isolate`).

**Q86. Why does PDF export use `fpdf2` + `uharfbuzz` instead of `reportlab` alone for citizen letters?**  
HarfBuzz shaping via `uharfbuzz` properly joins complex Kannada vowel ligatures, conjunct consonants, Devanagari halants, and Arabic-script Urdu contextual glyphs without disjoint Unicode boxes.

**Q87. How were all 25 script exports verified across Phases 9 & 10?**  
`15` scripts (`kn`, `en`, `hi`, `ta`, `te`, `ml`, `bn`, `gu`, `pa`, `or`, `ur`, `ks`, `kn-latn`, `hi-latn`, `mixed`) verified in Phase 9, plus the remaining `10` scripts (`as`, `brx`, `doi`, `kok`, `mai`, `mr`, `ne`, `sa`, `tcy`, `kfa`) verified via PDF parse & DOCX roundtrip in Phase 10 (`25/25` passing).

**Q88. Why shouldn't you claim all 25 languages work with Voice Recognition?**  
Web Speech STT (`SpeechRecognition`) and TTS (`speechSynthesis`) run inside the user's browser and rely strictly on host OS/Chrome language packs; minority Indian languages gracefully degrade to text input when native browser voice support is absent.

**Q89. What accessibility issues did real Chrome DOM auditing catch and fix in Phase 10?**  
Auditing rendered routes in headless Chrome flagged `5` unlabeled filter/date controls in `SakalaChecker.jsx`, `5` unlabeled weight sliders in `TransparencyIndexPage.jsx`, and `2` unlabeled selects in `OversightDashboard.jsx`. Adding descriptive `aria-label` attributes reduced unlabeled inputs to `0` across all 7 audited views (`390px` mobile overflow `0 px`).

**Q90. Explain what `Bandit` caught in `indicator_pipeline.py` and `security.py`?**  
`B324` (`HIGH`) flagged `hashlib.sha1` used for in-memory deduplication keys -> upgraded to `hashlib.sha256`; `B104` flagged `"0.0.0.0"` inside SSRF validation lists -> replaced cleanly with `ip_obj.is_unspecified`, bringing Bandit medium/high findings to `0`.

**Q91. What frontend security hygiene prevents leaking source maps or secrets?**  
`vite.config.js` builds with `sourcemap: false`, Oxc minification, and nginx/docker rules reject `.map`, `.env`, `.db`, `.py`, and `.git`; `GEMINI_API_KEY` stays strictly in backend `.env`, confirmed by `0` secrets and `0` `.map` files in `dist/`.

**Q92. Summarize your Phase 10 load & concurrency findings.**  
Against isolated Uvicorn (`127.0.0.1:8015`), cold `/api/health` took `1.82 ms`, warm `POST /api/citizen/sakala/check` median was `2.16 ms` (`2.58 ms` P95), and `20` concurrent requests (`10` threads) achieved **`0` errors** (`18.35 ms` median / `20.74 ms` P95).

**Q93. How did Playwright authenticate cleanly across all three portals without polluting live data?**  
`scripts/run_phase10_partc_validation.py` spins up a disposable showcase database (`backups/janadrishti_demo_showcase.db`), temporary isolated Vite bundle (`/tmp/janadrishti_e2e_dist`), and isolated Uvicorn (`:8015`), tears them down afterward, leaving `backend/janadrishti.db` and `frontend/dist` untouched.

**Q94. What does `docker/nginx.https.conf` provide vs what runs on localhost today?**  
It provides a production TLS 1.2/1.3 reverse-proxy configuration (`HSTS`, CSP, `/api/` SSE proxy, blocked `.env`/`.db`), whereas localhost runs plain HTTP on `127.0.0.1` (`:5173` / `:8000`) because no TLS certs or public domain are provisioned yet.

**Q95. Why is public HTTPS production readiness graded as deferred even when all code tests pass?**  
Automated unit/E2E suites prove prototype software behavior, not external operational readiness—live hosting still needs CA TLS certs, KMS-encrypted DB/backup storage, institutional DPDP legal review, independent VAPT, and government API agreements.

**Q96. How does `scripts/build_release_package.py` ensure a clean academic distribution archive?**  
It zips source, migrations, scripts, tests, templates, and docs while explicitly excluding `.env*` secrets, `*.db`, `backups/`, `logs/`, `node_modules/`, `.venv/`, and scans every included text file against API-key/secret regexes before finalizing `release_manifest.json`.

**Q97. What distinguishes `test_phase10_final.py` regression coverage?**  
It directly guards against regressions across all 16 fixed Phase 9 issues (DL Renewal alias, unverified domestic certificates without 15d SLA, `"Income Certificate GSC123456"` routing, `"Right to Information"` inspection routing, Kanglish RAG `madbeku`, `"Martian land"` OOV cutoff, draft extraction blocking, and `Settings.validate_profile` fail-safe).

**Q98. Explain the difference between `Phase 9 (84/100)`, `Phase 10 Regression (100/100)`, and `Holdout (60/60)`.**  
We preserved `phase9_benchmark.json` (`84/100`) as an immutable historical record, fixed root bugs (without editing expected answers), verified `100/100` on regression, and additionally authored a brand-new disjoint 60-question holdout dataset (`H001–H060`) passing `60/60` (`100%`).

**Q99. What happens if an Admin tries to train ML or read private citizen chats?**  
`AdminDashboard` & backend endpoints enforce RBAC privacy separation: non-consented drafts and private chat histories are excluded from Admin queries, and ML datasets filter strictly by explicit `ML_MODEL_TRAINING` consent.

**Q100. What is the purpose of `notification` records being `in_app_only`?**  
Delivers Sakala approaching/overdue deadline reminders directly inside `CitizenDashboard` cleanly without falsely claiming live SMS/email telecom gateway transmission.

**Q101. How does the Global Language Selector remember user language cleanly?**  
First-time sessions default to Kannada (`kn`), persist selections to `localStorage`, apply RTL for `ur`/`ks`, and sync authenticated profile language preferences cleanly via `PUT /api/auth/profile`.

**Q102. What role does `retention_policies` play in Phase 9/10 privacy lifecycle?**  
Defines configurable retention windows across `11` data categories and supports dry-run expiry previews in the Admin Portal without destructively purging records silently.

**Q103. Why use `Rule` matching + `RAG` together for `CitizenAssistant` instead of RAG alone?**  
Structured rules (`rules_catalog.json` + DB `Services`) enable exact arithmetic (`sla_days`, statutory working-day dates, compensation math) while RAG retrieves multi-paragraph procedural acts, eligibility, and citations.

**Q104. Which external tool gaps were noted transparently during testing?**  
`OWASP ZAP` active DAST and accredited human screen-reader (`NVDA`/`JAWS`) audits remain external pre-production gates; however, `Bandit`, `pip-audit`, `npm audit`, Google Chrome Playwright E2E, and automated DOM accessibility checks were installed/executed locally with zero unresolved findings.

**Q105. How does the final project stay faithful to the original approved synopsis?**  
All core synopsis objectives—bilingual/multilingual Citizen Assistant, voice input, grounded RAG, Sakala deadline checks, complaint & RTI automation, Transparency Risk Index, natural-language file-movement querying, and Admin analytics—are implemented and verified, while openly distinguishing synthetic benchmarks and unapproved external government integrations (`docs/final_requirement_audit.md`).
