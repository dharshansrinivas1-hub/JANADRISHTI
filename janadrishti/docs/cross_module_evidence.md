# Cross-Module Evidence Standardization & Compatibility Policy

## Canonical Evidence Object (`EVD-*`)
Every cross-module metric ingested into an integrated assessment or returned by the Governance Analytics Assistant is normalized by `backend/app/governance/aggregator.py` and optionally persisted to `governance_evidence_snapshots`:

- `evidence_id`: Unique prefix (`EVD-MODA-*`, `EVD-MODB-*`, `EVD-MODC-*`).
- `originating_module`: `MODULE_A_CITIZEN`, `MODULE_B_INDEX_ML`, or `MODULE_C_WORKFLOW`.
- `metric_type`, `value`, `unit`, `sample_size`: Exact computed statistic without silent smoothing or zero substitution.
- `source_classification`: Explicitly preserved (`VERIFIED_PUBLIC_GOVERNMENT`, `AUTHORIZED_INTERNAL_GOVERNMENT`, `CONSENTED_CITIZEN_DATA`, or `SYNTHETIC_DEMONSTRATION`).
- `calculation_method`, `source_reference`, `model_version`, `workflow_version`: Verifiable provenance metadata.
- `authorization_scope` & `data_limitations`: Role gate and honesty caveats.

## Dimension Compatibility Guardrails
Before joining metrics across modules, `assert_strict_compatibility()` validates exact match across:
1. Reporting period (`YYYY-QN`)
2. Source classification (no silent mixing of `SYNTHETIC_DEMONSTRATION` with live government sources)
3. Canonical office & service identifiers
4. Workflow version where applicable

## Evidence Coverage & Provisional Status
`assess_evidence_coverage()` tracks available vs. missing modules against caller permissions:
- **100% Coverage**: All authorized modules contributed validated data.
- **< 100% Coverage (`is_provisional = True`)**: Missing modules are flagged explicitly in `coverage.missing_modules` and `coverage.warnings`; missing indicators never fabricate placeholder metrics.
