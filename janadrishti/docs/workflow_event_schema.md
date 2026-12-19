# Raw Workflow Event & Approved Definition Schema — Phase 7

## 1. Extended `workflow_definitions` Schema ([models.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/models.py#L460-L490))
Preserves historical versions (`workflow_version`, `effective_date`, `superseded_date`) so older files are evaluated strictly against rules active at their start date:
- `mandatory_stages_json`, `optional_stages_json`, `conditional_stages_json`
- `parallel_stages_json` (sets of concurrent stages permitted without sequence violation)
- `alternative_paths_json` (approved full alternate paths)
- `permitted_transitions_json` & `rework_loops_json`
- `approval_dependencies_json` & `discretionary_stages_json`
- `expected_durations_json`, `working_day_rule` (`CALENDAR_DAYS` or `KARNATAKA_GOVT_WORKING_DAYS`)
- `priority_categories_json`, `authorized_exceptions_json`, `stage_digitization_json`, `source_reference`, `source_classification`

## 2. Extended `workflow_events` Schema
Tracks event logs without storing citizen PII:
- Identifiers & Provenance: `event_uid`, `file_ref_pseudo`, `application_ref_pseudo`, `workflow_code`, `workflow_version`, `department`, `service_name`, `office_code`, `source_classification`, `event_provenance`, `import_id`
- Stage & Role: `stage_id`, `stage_name`, `stage_order`, `stage_occurrence`, `officer_role` (pseudonymous desk role), `transfer_to_desk`
- Timestamps (`Asia/Kolkata` aware): `event_timestamp`, `entry_timestamp`, `assignment_timestamp` (optional), `work_start_timestamp` (optional), `completion_timestamp` (optional), `exit_timestamp` (nullable for open pending stages)
- Exception & Priority Context: `event_type`, `hold_type` (`CITIZEN_DEPENDENT`, `INTERNAL_REVIEW`, `APPROVED_PAUSE`), `hold_reason`, `rework_reason`, `exception_ref`, `priority_category`

## 3. Ingestion Validation Rules ([dataset_ingestion.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/services/dataset_ingestion.py))
- Rejects missing file IDs, unknown `workflow_code`, invalid timestamps, `exit_timestamp < entry_timestamp`, duplicate `event_uid` or composite event keys, invalid `office_code`, unsupported `event_type`, invalid `priority_category`, missing `authorization_note` on `AUTHORIZED_INTERNAL_GOVERNMENT`, and populated raw PII columns.
- Supports `preserve_deviations=True` during preview/import so genuine skipped or reordered observations are preserved for conformance mining instead of being silently discarded.
