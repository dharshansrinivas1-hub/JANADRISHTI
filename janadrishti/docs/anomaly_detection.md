# Administrative Anomaly Detection Methodology — Phase 6

## 1. Multi-Method Statistical & ML Architecture ([anomaly.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/anomaly.py))
`run_administrative_anomaly_detection()` evaluates office-service processing cohorts strictly normalized by `(normalized_service_name, period_label)` so fast 7-day certificates are never unfairly compared against 30-day municipal approvals.

Four complementary detectors operate on validated transactions:
1. **Multi-Feature Isolation Forest:** `IsolationForest(n_estimators=150, random_state=20261209)` over `[ratio_to_svc_median, p90_days/svc_p90, breach_rate_pct, iqr_days/svc_median_days, escalation_rate_pct]`.
2. **IQR Outlier Upper Bound:** `Q3 + 1.5 * IQR` against same-service peer duration distributions.
3. **Modified Robust Z-Score (MAD):** `0.6745 * (median_office - median_service) / MAD` (`threshold >= 3.0`), with explicit zero-MAD safe handling (`mad <= 1e-9` returns `0.0` without zero-division exceptions).
4. **90th-Percentile Tail Baseline (`P90_BASELINE`):** Identifies office cohorts whose P90 duration exceeds `max(svc_p90 * 1.35, svc_p90 + 5.0)`.

## 2. Data Quality & Sample-Size Controls
- Transactions with `processing_duration_days is None`, `< 0`, or `completion_date < application_date` are excluded and tallied under `excluded_invalid_records` (verified in benchmark: `6` invalid excluded out of `2,001`). Valid extreme delays are preserved.
- Service peer groups with `< 5` valid records (`_MIN_GROUP_SAMPLES = 5`) are skipped to avoid noisy outlier flags.
- Re-running on unchanged transaction hashes hits the `MLExecutionRun` idempotency cache cleanly unless `force_rerun=True`.

## 3. Non-Accusatory Output Contract
Every persisted [AdministrativeAnomaly](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/models.py#L767-L794) separates observed values (`observed_value`, `baseline_value`, `deviation_magnitude`), statistical hypothesis (`explanation_text`), operational verification step (`recommended_action`), and `limitations`. Outputs use review-oriented framing (`"Unusual Processing Pattern"`, `"Requires Administrative Review"`) and never allege corruption or rank individual officials.
