# Module C Security, Authorization & Privacy Safeguards — Phase 7

## 1. Dual Authorization Boundary
Every endpoint in [workflow.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/routers/workflow.py) and `/api/analytics/file-movement`, `/api/analytics/bottlenecks` depends strictly on `get_file_analytics_user`:
- Citizens (`CITIZEN`) receive **HTTP 403**.
- System Administrators and Oversight Officers lacking `file_analytics_authorized = True` receive **HTTP 403**.
- `_validate_module_c_source()` rejects non-workflow source classifications (`CONSENTED_CITIZEN_DATA`) with **HTTP 403**.

## 2. Dataset Provenance, Desk Safeguards & PII Minimization
- `AUTHORIZED_INTERNAL_GOVERNMENT` uploads require explicit `authorization_note` (`stage_dataset_import`), rejecting populated raw PII columns and redacting inline phone/Aadhaar/email tokens from `hold_reason` & `rework_reason`.
- Desk analytics (`analyze_discretionary_and_desks`) operate strictly on pseudonymous role tags (`Desk-RI-Field`, etc.), apply `< 3` small-sample suppression, never generate public officer rankings or corruption scores, and never leak individual file references into Module B citizen-facing transparency views.
- External Gemini LLM calls are never sent restricted internal `WorkflowEvent` logs or staff identities; Governance Assistant responses derive strictly from backend aggregate outputs without raw SQL exposure.
