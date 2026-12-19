# Janadrishti — Final File-Movement & Workflow Evaluation Report (Module C)

**Provenance Boundary:** Module C metrics evaluate strictly **synthetic 20-scenario workflow logs** (`12` fictional offices, `6` versioned workflows, `556` synthetic files, `2,766` raw workflow events) rather than live Karnataka eOffice or Seva Sindhu desk telemetry. Access is restricted by RBAC to `OVERSIGHT_OFFICER` / authorized `file_analytics_authorized=True` accounts.

## 1. Phase 7 Synthetic Workflow Benchmark Summary ([workflow_benchmark_summary.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/workflow/evaluation/workflow_benchmark_summary.json))
- **Event Hygiene Filtering:** Out of `2,766` generated raw events, `2,758` validated cleanly and `8` corrupted entries were deterministically excluded (`4` `DUPLICATE_EVENT_UID`, `4` `NEGATIVE_DURATION_EXIT_BEFORE_ENTRY`).
- **Known-Answer Process Mining & Conformance Performance:**

| Detection Metric | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| **Mandatory Stage Omission** | 8 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| **Reordered Stage Detection** | 8 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| **Approved Exception Recognition** | 8 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| **Pending Open Stage Detection** | 12 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| **Incomplete Event Log Classification** | 6 | 0 | 0 | 1.0000 | 1.0000 | 1.0000 |
| **Rework Identification** | 22 | 4 | 0 | 0.8462 | 1.0000 | 0.9167 |

- **Additional Fidelity Checks:** Valid parallel stages conformant rate `1.0000`, valid optional omission rate `0.9896`, historical workflow v1 match rate `1.0000`, duration calculation MAE = `0.0 days`, `18` unique discovered process variants.
- **Identified Service Bottlenecks (Synthetic):**
  1. `Khata Transfer -> RI_INSPECTION` (`n=197`, median `6.35 d`, P90 `23.33 d`, expected `6.0 d`, rework `4.06%`, `52.7%` of total elapsed time across `2026-Q3` & `2026-Q4`).
  2. `Income Certificate -> VA_VERIFY` (recurring stage bottleneck).

## 2. Phase 8/10 Methodological Corrections Verified
1. **FIFO Queue Grouping Key Refinement:** `backend/app/workflow/reconstruction.py` groups FIFO comparisons by `(service_name, workflow_code, workflow_version, office_name, stage_id, priority_category)` so unrelated offices/services/priorities are never falsely flagged as FIFO queue jumps.
2. **Rework Classification Distinction:** Separates legitimate/approved stage revisits vs unusual repeated loops via `rework_classification`.
3. **Small-Cohort Screening Guardrail:** Raised `MIN_IF_SAMPLES = 20` (`analytics_engine.py`) so small offices fall back to interpretable statistical percentiles rather than unstable Isolation Forest fits.
4. **Honest Missing-Timestamp Reporting:** Active desk processing duration remains `None` (`Unavailable`) whenever upstream event telemetry lacks `work_start_timestamp` instead of synthesizing desk-level staff efficiency ratios.
