# Qualitative Oversight Prioritization & Statistical Correlation Standards

## Non-Causal Relationship Classification
`backend/app/governance/assessment.py` strictly separates observed co-occurrence from verified causation across cross-module findings:
- `OBSERVED_CORRELATION`: Statistical association observed via `scipy.stats.spearmanr` / `pearsonr` (`n >= 5` aligned office-service pairs required). Every result carries `interpretation_caveat` stating that co-occurrence does not prove causality.
- `CONTRIBUTING_INDICATOR`: Multi-module evidence convergence (e.g., SLA breach rate alongside Module C workflow rework/dwell).
- `CAUSALITY_UNESTABLISHED`: Assigned automatically when sample pairs `< 5` (`INSUFFICIENT_SAMPLE_SIZE`) or variance is zero.

## Qualitative Prioritization Guardrails
Prioritized review items (`prioritized_recommendations`) are ranked by composite Risk Index, indicator convergence, and sample coverage. The platform explicitly **never fabricates**:
- Rupee/cost savings estimates
- Unverified percentage SLA reductions
- Corruption accusations against individual public servants
