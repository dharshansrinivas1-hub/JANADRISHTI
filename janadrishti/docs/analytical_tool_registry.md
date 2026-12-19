# Analytical Tool Registry

All analytical tools exposed to the Governance Analytics Assistant are strictly typed, read-only, authorization-gated callables registered in `ANALYTICAL_TOOL_REGISTRY` (`backend/app/governance/assistant_orchestrator.py`). Zero arbitrary SQL execution or dynamic schema introspection tools exist.

| Tool Name | Required Permission | Allowed Arguments | Output Provenance |
| :--- | :--- | :--- | :--- |
| `get_integrated_assessment` | `can_access_module_b` (with Module C conditioned on `can_access_module_c`) | `office`, `service`, `department`, `period`, `source_classification` | Standardized `EVD-*` evidence objects, coverage %, findings, qualitative priorities |
| `get_cross_module_correlations` | `can_access_module_b` | `department`, `period`, `source_classification` | Spearman ρ, Pearson r, p-values (`n >= 5` guardrail + causality caveat) |
| `compare_before_after_periods` | `can_access_module_b` | `baseline_period`, `followup_period`, `office`, `service`, `department`, `source_classification` | Explicit period KPI deltas + coverage comparison + confounder caveat |
| `retrieve_verified_procedural_rag` | `public_allowed` (Verified RAG docs only) | `query`, `department`, `service_name`, `language` | Verified Sakala/RTI/Grievance rules with `[CITE-N]` source attribution |

Oversight clients can inspect authorized tools dynamically via `GET /api/governance/tools`.
