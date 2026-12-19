# Controlled Governance Query Planner & Grounded Synthesis

## Execution Flow (`assistant_orchestrator.py`)
1. **Dimension & Scope Extraction (`extract_query_dimensions`)**: Extracts office, service, department, and `YYYY-QN` period tokens from the prompt and optional UI filter payload.
2. **User-Isolated Multi-Turn Session State (`update_session_filters`)**: Stores active filter state under key `"{user_id}:{session_id}"`, preventing filter leakage across distinct accounts. Calling `/api/oversight/assistant/reset` or setting `reset_filters=True` clears filters cleanly.
3. **Deterministic Tool Selection (`plan_analytical_tools`)**:
   - Denies PII/schema/credential probes (`RESTRICTED_PRIVACY_BOUNDARY`).
   - Blocks Module C workflow/bottleneck requests from callers lacking clearance (`UNAUTHORIZED_MODULE_C_REQUEST`).
   - Plans safe tool sequences (`get_integrated_assessment`, `get_cross_module_correlations`, `compare_before_after_periods`, `retrieve_verified_procedural_rag`).
4. **RAG Separation**: Procedural law and Sakala deadlines are retrieved strictly via `retrieve_verified_evidence()` into `rag_citations` (`[CITE-1]`, `[CITE-2]`), kept structurally separate from database operational KPIs (`evidence_objects`).
5. **Post-Generation Validation Gate (`validate_grounded_response`)**:
   - Blocks raw SQL keywords (`SELECT ... FROM`, `GROUP BY`, `INNER JOIN`) and internal table names.
   - Verifies `[CITE-N]` tags against actual retrieved RAG chunks via `validate_response_citations()`.
   - Cross-checks emitted figures against numbers observed in tool outputs; falls back cleanly to a verified deterministic narrative if unsupported numbers or monetary savings claims appear.
   - Localizes responses across all 25 UI languages via `_localize_payload`.
