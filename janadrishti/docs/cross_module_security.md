# Cross-Module Security, Role Isolation & Privacy Governance

## Role-Tier Matrix (`backend/app/governance/authorization.py`)
| Caller Profile | Resolved Tier | Accessible Scopes & Endpoints | Explicitly Denied |
| :--- | :--- | :--- | :--- |
| Citizen (`CITIZEN`) | `PUBLIC_CITIZEN` | `/api/governance/citizen-public-summary` (`VERIFIED_PUBLIC_GOVERNMENT` aggregates only, cells `>= 5`) | All Module C workflows/desks, `/api/governance/assessment`, `/api/governance/interventions`, private drafts, synthetic admin scores |
| Ordinary Admin (`ADMIN`, no clearance) | `ADMIN_MONITORING` | `/api/governance/admin-monitoring` (job freshness, RAG counts, ML status, report counts) | Confidential Module C internal file movements, desk distributions, `/api/governance/assessment`, citizen complaint narratives |
| Oversight Officer (`file_analytics_authorized=False`) | `OVERSIGHT_STANDARD` | Module A consented aggregates, Module B Index/ML/Diagnostics | Module C internal workflows & bottleneck queries |
| Authorized Oversight Officer (`file_analytics_authorized=True`) | `OVERSIGHT_MODULE_C` | Full Module A + B + C unified assessments, correlations, interventions, PDF/DOCX exports | Individual citizen PII, passwords, raw SQL/schemas, unconsented personal complaints |

## Protections Enforced
- **Cache Key Scoping (`build_cache_key`)**: Persisted and computed cache keys bind `authorization_tier`, `source_classification`, dimensions, and content hash.
- **Session Isolation**: Assistant sessions are keyed strictly by `"{user_id}:{session_id}"`, preventing filter reuse across roles/users.
- **Consent Withdrawal**: `ConsentRecord.granted == False` immediately removes citizen grievances from future aggregations and triggers `invalidate_cross_module_cache()`.
- **Output Guardrails**: Regex SQL/internal-table scrubbing (`FORBIDDEN_SQL_OR_INTERNAL_PATTERNS`) + numeric verification against tool evidence.
