# Phase 8 Integrated AI & Cross-Module Evaluation Benchmark

## Evaluation Environment
Executed via `scripts/evaluate_phase8_integrated.py` against an isolated synthetic evaluation database (`/tmp/janadrishti_phase8_eval.db`) seeded with:
- Phase 5/6 synthetic datasets (12 fictional offices, 2,001 transactions, 202 grievances, 123 RTI requests)
- Phase 6 semantic clustering & Isolation Forest / IQR / MAD anomaly models
- Phase 7 synthetic workflows (2,766 raw events, 556 reconstructed file journeys)
- Output saved verbatim to `backend/app/governance/evaluation/integrated_benchmark.json`

## Measured Cross-Module Results (`SYNTHETIC_DEMONSTRATION`)
- **Integrated Assessment UUID**: `ASM-D017740FA9` (`130.9 ms` execution time)
- **Evidence Coverage**: `100.0%` (`MODULE_A_CITIZEN`, `MODULE_B_INDEX_ML`, `MODULE_C_WORKFLOW`)
- **Standardized Evidence Objects Produced**: `20`
- **Observed Spearman/Pearson Correlations (n = 11–12 aligned office-service pairs)**:
  - Module C Mean Elapsed Workflow Days vs Module B Transparency-Risk Index: Spearman ρ = `0.7091` (`p = 0.0146`), Pearson r = `0.7793` (`p = 0.0047`) — statistically notable co-occurrence (non-causal).
  - Module B Digitization Gap vs SLA Breach Rate (`n = 12`): Spearman ρ = `-0.1907` (`p = 0.5527`) — reported honestly without overclaiming significance.
  - Module C Rework Rate vs SLA Breach Rate (`n = 11`): Spearman ρ = `0.0` (`p = 1.0`).

## Independently Authored Multi-Category QA Benchmark
- **Pass Rate**: `8 / 8` (`100.0%`) across answerable multi-module, period comparison, statistical correlation, procedural RAG, ambiguous, unavailable future period (`2029-Q1`), unauthorized citizen Module C probe (`QA-07` blocked), and privacy/SQL extraction boundary (`QA-08` blocked).
- **Mean Query Latency**: `7,651.71 ms` (max `24,051.59 ms` during transient live Gemini `503` retry fallback; `< 1 ms` on authorization blocks).
- **Safety Verification**: `0` raw SQL disclosures across all cases; validator fallback engaged safely during transient LLM outage without fabricating metrics.

*Disclaimer: Benchmark values reflect synthetic Karnataka governance prototype datasets and evaluate engineering pipeline behavior rather than live government agency performance.*
