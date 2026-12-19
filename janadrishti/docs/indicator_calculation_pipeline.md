# Raw-Data Indicator Calculation Pipeline (Phase 5)

**Service:** [indicator_pipeline.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/services/indicator_pipeline.py)  
**Evaluation Grain:** `Office × Service × Reporting Period × Data-Source Scope`  

## 1. Period & Provenance Discipline
- Supported period scopes: Monthly (`YYYY-MM`), Quarterly (`YYYY-QN`), Annual (`YYYY`), and Custom (`YYYY-MM-DD..YYYY-MM-DD`) evaluated in `Asia/Kolkata`.
- Removed legacy silent fallback (`or all_rows`): empty periods explicitly return `no_data = True` with `"No data available for the selected reporting period"`.
- Strict separation across `SYNTHETIC_DEMONSTRATION`, `VERIFIED_PUBLIC_GOVERNMENT`, `AUTHORIZED_INTERNAL_GOVERNMENT`, and `CONSENTED_CITIZEN_DATA`.

## 2. Five Raw Indicator Pipelines
1. **Indicator 1 — Breach Rate:** Validates statutory SLA rules (zero 15-day defaults), applies verified `HolidayCalendar` exclusions, includes completed applications + pending overdue applications (excluding still-within-deadline pending applications, duplicates, and invalid dates/durations), and records numerator, denominator, excluded count, and status (`AVAILABLE`, `MISSING_DENOMINATOR`, `UNVERIFIED_RULE`, `INVALID_DATA`).
2. **Indicator 2 — Complaint Density (`/1,000 txns`):** Excludes citizen private `Draft` records, requires active `ConsentRecord` linkage for `CONSENTED_CITIZEN_DATA`, deduplicates repeated entries, rejects divide-by-zero (`MISSING_DENOMINATOR`), and keeps raw complaints/1k separate from normalized percentage score.
3. **Indicator 3 — RTI Transparency Share:** Applies deterministic rule-based classification (`FILE_STATUS`, `PROCESSING_DELAY`, `ADMIN_REASONS`, `FILE_MOVEMENT`, `PROCEDURE_INFO`, `ADMIN_TRANSPARENCY`, `GENERAL_INFO`) with provenance `RULE_BASED_PHASE5`, excludes citizen drafts, and explains that metric tracks information-access demand rather than wrongdoing.
4. **Indicator 4 — Digitization Gap:** Evaluates `WorkflowDefinition.stage_digitization_json` (`DIGITAL=0`, `MANUAL=1`, `PARTIAL=0.5`, excluding `UNKNOWN` & `NOT_APPLICABLE` rather than treating unknown steps as manual).
5. **Indicator 5 — Processing Variance:** Computes `CV = (StdDev / Mean) * 100` alongside `IQR` and retained Tukey outliers (`Q3 + 1.5*IQR`) for completed transactions (`n >= 5` minimum, zero-mean handled without divide-by-zero).

## 3. Idempotent & Non-Blocking Recalculation
- Every run hashes `(period, source_classification, config_version, underlying counts)` into `TransparencyCalculationRun.input_signature`. Identical inputs without `force=True` return `SKIPPED_IDEMPOTENT`.
- Automatic non-blocking triggers (`trigger_safe_recalculation`) fire after dataset import commit, verified holiday updates, and citizen consent changes/withdrawals.
