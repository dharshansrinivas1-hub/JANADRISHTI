# Workflow Conformance Checking, Skipped & Reordered Steps — Phase 7

## 1. Version-Pinned Rule Matching
`select_applicable_workflow()` ([reconstruction.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/workflow/reconstruction.py#L97-L120)) matches each file's explicit `workflow_version` or the `WorkflowDefinition` whose `[effective_date, superseded_date)` window covers the file's entry timestamp. Historical `v1.0` files are never retrospectively penalized against `v2.0` rules.

## 2. Conformance Classifications
Every reconstructed journey receives one deterministic status:
- `CONFORMANT`: Mandatory steps satisfied, transitions permitted or explained by parallel/alternative path rules.
- `APPROVED_EXCEPTION`: Explicit `exception_ref` documented against an authorized workflow exception code.
- `POTENTIAL_DEVIATION`: Mandatory stage omitted on a sufficiently complete log, unapproved reordered mandatory step, disallowed transition, or approval dependency violation.
- `INCOMPLETE_EVENT_LOG`: Log terminates early with too few events to assert confirmed mandatory omission.
- `INSUFFICIENT_INFORMATION`: No matching `WorkflowDefinition` exists.

## 3. Distinction Between Valid Variants & Deviations
- **Parallel Processing:** Overlapping timestamps across pairs defined in `parallel_stages_json` classify cleanly as `CONFORMANT`.
- **Alternative & Conditional Stages:** Stages satisfied via `alternative_paths_json` or excluded via priority rules in `conditional_stages_json` never raise false skipped-step alerts.
- **Reordered vs Rework:** Authorized `rework_loops_json` transitions count under `rework_count` rather than disallowed reordering.
