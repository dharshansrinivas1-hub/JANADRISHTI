# Data-Driven Bottleneck Detection & Multi-Dimensional Heatmaps — Phase 7

## 1. Stage Baselines & Censoring Separation
`compute_comparable_stage_baselines()` ([analytics_engine.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/workflow/analytics_engine.py#L121-L184)) separates `COMPLETED` stage durations from `PENDING_CENSORED` open items and groups by `(service_name, workflow_code, workflow_version, stage_id, office_type, period_label, priority_category)`. Cohorts under `MIN_BASELINE_SAMPLES = 5` are marked `is_insufficient_sample = True`, and `p95_days` is suppressed unless `n >= 20`.

## 2. Multi-Factor Bottleneck Identification
`detect_stage_bottlenecks_and_anomalies()` ensures a stage is never flagged merely for being longer than an intake desk. A stage or office cohort requires elevated comparable deviation (`median > expected * 1.35`, elevated `p90_days` with duration share `>= 35%`, or `>= 25%` open pending queue ratio), distinguishing:
- `SERVICE_WIDE_RECURRING_BOTTLENECK` (`>= 2` delayed reporting periods)
- `PERSISTENT_STAGE_BOTTLENECK`
- `OFFICE_LEVEL_BOTTLENECK` (office median exceeding peer stage median by `>= max(1.45x, +4.0d)`)
- Individual Statistical Outliers (`IQR`, `Modified Z-Score` with `MAD == 0` guard, `P90`, and `IsolationForest` fitted strictly when `n >= 10`).

## 3. Workflow Heatmaps & Discretionary Insights
`build_workflow_heatmaps()` calculates live `Office x Stage`, `Service x Stage`, `Period x Stage`, and `Pseudonymous Desk x Stage` grids displaying `None` (`Unavailable`) rather than silent zero-filling and suppressing cells with `sample_size < 3`.
