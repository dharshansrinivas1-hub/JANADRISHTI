# Analytics Data Provenance, Department Aggregation & DPDP Privacy

## 1. Explicit Source Classifications
Module B strictly isolates four provenance scopes and never merges synthetic demonstration numbers silently with verified official records:
- `VERIFIED_PUBLIC_GOVERNMENT`
- `AUTHORIZED_INTERNAL_GOVERNMENT`
- `CONSENTED_CITIZEN_DATA`
- `SYNTHETIC_DEMONSTRATION`

Every computed `TransparencyIndicator` and persisted `TransparencyScore` stores `source_classification`, `source_dataset_ids_json`, `config_version`, `calculated_at`, and indicator-level inclusion/exclusion counts.

## 2. Pooled Department, District & Service Aggregation
- **Breach Rate, Complaint Density, RTI Share, Digitization Gap:** Numerators and denominators are summed across matching offices inside the bucket before computing the pooled ratio and normalizing (`_pool_group_indicators()`).
- **Processing-Time Variance:** Combined using exact within-group and between-group sum-of-squares pooling across completed observation counts (`variance_sample_size`, `variance_mean_days`, `variance_std_days`) rather than taking an unweighted average of CV percentages.

## 3. Consent-Aware & Privacy-Preserving Controls
- Private citizen drafts (`status = 'Draft'` or `is_anonymized_consented = False`) are excluded unconditionally.
- Consented grievances (`CONSENTED_CITIZEN_DATA`) require active `ConsentRecord.granted = True` for `MODULE_B_ANONYMIZED_ANALYTICS`.
- Withdrawing consent clears `consent_id` and automatically triggers `trigger_safe_recalculation(..., force=True)` so future aggregates exclude the withdrawn record immediately.
- Small-sample privacy thresholds suppress subgroup counts `< 3` and overall cell breakdowns `< 5`.
