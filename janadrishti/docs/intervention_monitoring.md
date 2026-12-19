# Governance Intervention Lifecycle & Before/After Monitoring

## Lifecycle State Machine (`governance_interventions`)
Implemented via `POST /api/governance/interventions` and `PATCH /api/governance/interventions/{intervention_id}`:
- Every new intervention begins strictly as `PROPOSED` (never auto-approved as implemented).
- Authorized oversight transitions: `PROPOSED` → `UNDER_REVIEW` → `APPROVED_FOR_PILOT` → `IMPLEMENTED` → `MONITORING` → `VERIFIED_IMPROVEMENT` / `INCONCLUSIVE` / `REJECTED`.

## Before-and-After Period Comparison
When transitioning or running `GET /api/governance/compare?baseline_period=...&followup_period=...`, `compare_before_after_periods()` computes exact metric deltas across two distinct quarters (e.g., `2026-Q3` vs `2026-Q4`) covering `avg_risk_index`, `breach_rate_pct`, `complaint_density`, `digitization_gap_pct`, `workflow_conformance_pct`, and `evidence_coverage_pct`, paired with explicit seasonal/volume confounder caveats.

## Report Generation & Cache Invalidation
- `POST /api/governance/reports/export` renders Unicode-capable PDF and DOCX executive reports (`export_document_pdf`, `export_document_docx`) containing evidence IDs, disclaimers, coverage gaps, and interventions, logged in `governance_reports`.
- Upstream mutations (`datasets.py` staging confirmation, `indicator_pipeline.py` recalculation, `ml.py` batch runs, `workflow.py` recalculation, and `withdraw_citizen_consent`) invoke `invalidate_cross_module_cache()` to flag prior `GovernanceAssessment` snapshots as `STALE_INVALIDATED`.
