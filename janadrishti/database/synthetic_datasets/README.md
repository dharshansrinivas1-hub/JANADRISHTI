# Synthetic Demonstration & QA Validation Datasets

> [!NOTE]
> **SYNTHETIC_DEMONSTRATION NOTICE:** Every record in this directory is synthetically fabricated for MCA academic demonstration and Phase 2 automated schema/validation testing. None of these files represent live Karnataka government records or real citizen personal data.

## Included Files
- `synthetic_offices.csv`: Additional synthetic Karnataka district/taluk offices for CSV ingestion testing.
- `synthetic_service_transactions.xlsx`: Pseudonymous Sakala service transaction ledger in Excel (`.xlsx`) format.
- `synthetic_workflow_definitions.json`: Approved workflow stage definitions and permitted transition graph.
- `synthetic_workflow_events.json`: Timestamped pseudonymous file-movement event sequence matching `WF-REV-INCOME-SYNTH-V1`.
- `synthetic_validation_edge_cases.csv`: Deliberate malformed/invalid rows (missing mandatory fields, negative duration, unknown office code, duplicate key, formula-injection cell) to demonstrate validation rejection and CSV error reporting.
