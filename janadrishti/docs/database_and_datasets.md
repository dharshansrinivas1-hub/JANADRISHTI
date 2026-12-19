# Janadrishti — Database Architecture, MySQL Compatibility & Dataset Ingestion Guide

## 1. Persistence Strategy & Backup Guarantees
- **Primary Schema Standard:** MySQL 8.0+ (`CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci`) defined in [database/schema.sql](file:///Users/darshansrinivas/Desktop/Main/janadrishti/database/schema.sql) and incremental SQL upgrades in [database/migrations/004_phase2_infrastructure.sql](file:///Users/darshansrinivas/Desktop/Main/janadrishti/database/migrations/004_phase2_infrastructure.sql).
- **Local Development & Recovery Engine:** SQLite (`backend/janadrishti.db`, resolved relative to `BACKEND_DIR` in `app/config.py`).
- **Alembic Migrations:** Configured via [backend/alembic.ini](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/alembic.ini), [backend/alembic/env.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/alembic/env.py), and revision [001_phase2_infrastructure.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/alembic/versions/001_phase2_infrastructure.py) using `render_as_batch=True` for safe SQLite/MySQL portability.
- **SQLite → MySQL Migration Utility:** [scripts/migrate_sqlite_to_mysql.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/scripts/migrate_sqlite_to_mysql.py) validates metadata compatibility (`27` ORM tables, foreign keys, primary keys, indexes), tests rollback behavior, preserves all rows and password hashes without storing credentials in code, and verifies record count parity (`--dry-run` or live `--target-mysql`).
- **Preserved Backups:**
  - `backups/janadrishti_baseline_2026-12-09.db` (Phase 1 baseline, `17` tables)
  - `backups/janadrishti_pre_phase2_2026-12-09.db` (Pre-Phase 2 snapshot, `17` tables)

---

## 2. Database Schema Overview (`27` Relational Tables)

### Core Platform Tables (`17` Preserved Entities)
1. `users` — Role-separated accounts (`CITIZEN`, `OVERSIGHT_OFFICER`, `ADMIN`), `file_analytics_authorized`, `token_valid_after_ts`.
2. `services` — Official Sakala service definitions & statutory SLA days.
3. `service_applications` — Citizen-tracked application submissions (distinct from complaints/grievances).
4. `grievances` — Multilingual citizen grievances with provenance (`source_classification`, `import_id`, `office_id`).
5. `rti_requests` — RTI Act 2005 requests with provenance (`source_classification`, `import_id`, `office_id`).
6. `departments` — Government departments registry (`REV`, `MUNI`, `TRANS`, `FCS`, `ENERGY`).
7. `translation_settings` — 25-language enable/disable toggles and live override dictionaries.
8. `data_sources` — High-level registry of catalog and dataset feeds.
9. `transparency_index` — Legacy summary office-service risk index rows.
10. `transparency_indicators` — Five-indicator Module B observations with `source_classification`, `import_id`, `office_id`.
11. `transparency_scores` — Persisted weighted index calculations and explanations.
12. `audit_logs` — Security and administrative action audit trail.
13. `government_websites` — Verified Karnataka & Central government portal directory (`22+` official portals).
14. `conversations` — Citizen AI Assistant persistent conversation sessions.
15. `conversation_messages` — Individual messages with sanitized metadata, sources, and validated actions.
16. `file_analytics_records` — Module C restricted file-movement stage dataset (`is_demo_data` explicitly flagged).
17. `revoked_tokens` — Server-side JWT `jti` revocation blocklist.

### Phase 2 Infrastructure Tables (`10` New Entities)
18. `offices` — Standardized government office registry (`office_code`, `office_name`, `department_id`, `district`, `jurisdiction`, `office_type`, `source_classification`).
19. `dataset_imports` — Audit log & staging payload store (`import_uuid`, `dataset_category`, `source_classification`, `file_sha256`, `dataset_version`, `accepted_count`, `rejected_count`, `duplicate_count`, `pii_redacted_count`, `import_status`, `preview_payload_json`, `rejected_rows_json`, `committed_at`).
20. `service_transactions` — Pseudonymous service transaction ledger (`application_ref_pseudo`, `service_id`, `office_id`, `application_date`, `applicable_deadline_days`, `completion_date`, `processing_duration_days`, `sla_breached`, `verified_rule_ref`, `source_classification`, `import_id`).
21. `workflow_definitions` — Approved stage rules (`workflow_code`, `mandatory_stages_json`, `optional_stages_json`, `permitted_transitions_json`, `expected_durations_json`, `authorized_exceptions_json`).
22. `workflow_events` — Timestamped file-movement events (`file_ref_pseudo`, `workflow_id`, `stage_id`, `event_timestamp`, `entry_timestamp`, `exit_timestamp`, `officer_role`, `exception_ref`, `office_id`, `import_id`).
23. `complaint_classifications` — Phase 6 ML classification output storage (`grievance_ref_pseudo`, `predicted_category`, `confidence_score`, `model_version`, `review_status`).
24. `complaint_clusters` — Phase 6 ML cluster storage (`cluster_code`, `cluster_summary`, `grievance_refs_json`, `clustering_algorithm`, `model_version`, `evaluation_metadata_json`).
25. `consent_records` — DPDP Act 2023 citizen consent ledger (`user_id`, `purpose`, `consent_version`, `granted`, `processing_permissions_json`, `granted_at`, `withdrawn_at`).
26. `knowledge_documents` — Verified document metadata for Phase 3 RAG (`doc_code`, `title`, `issuing_authority`, `official_source_url`, `document_version`, `effective_date`, `document_hash`, `verification_status`).
27. `knowledge_chunks` — Searchable extracted sections (`doc_id`, `chunk_index`, `section_identifier`, `page_reference`, `language`, `chunk_text`, `embedding_json`, `retrieval_metadata_json`).

---

## 3. Authorized Dataset Ingestion Workflow

### Supported Formats & Templates (`8` Categories × `3` Formats)
- Formats: **CSV** (`.csv`, UTF-8), **Excel** (`.xlsx`), and **JSON** (`.json`) bounded at `<= 5 MB` and `<= 5,000` rows per upload.
- Categories:
  1. `government_offices`
  2. `service_transactions`
  3. `sakala_statistics`
  4. `grievance_records`
  5. `rti_records`
  6. `digitization_coverage`
  7. `workflow_definitions`
  8. `file_movement_events`

### Source Provenance Classifications (`4` Mandatory Tags)
- `VERIFIED_PUBLIC_GOVERNMENT` — Verified public government datasets (Sakala / open portals)
- `AUTHORIZED_INTERNAL_GOVERNMENT` — Requires explicit `authorization_note` clearance reference
- `CONSENTED_CITIZEN_DATA` — DPDP-consented anonymized citizen records
- `SYNTHETIC_DEMONSTRATION` — Clearly isolated academic test/demo datasets

### Strict Two-Step Validation & Commit Lifecycle
1. **Stage & Validate (`POST /api/admin/datasets/preview`):** Parses uploaded file, computes SHA-256 hash, validates required headers, foreign keys (`office_code`, `service_code`, `workflow_code`), ISO dates/timestamps (`completion_date >= application_date`, `exit_timestamp >= entry_timestamp`), non-negative durations, `0–100` indicator bounds, workflow transition validity, duplicate detection, and PII redaction/blocking. Writes `DatasetImport(import_status='PREVIEW_READY')` **without modifying target tables**.
2. **Explicit Confirmation (`POST /api/admin/datasets/imports/{import_id}/confirm`):** Commits validated rows inside a nested SQLAlchemy transaction (`db.begin_nested()`), stamping `import_id` and `source_classification` provenance on every record and logging to `audit_logs`. Any commit failure rolls back atomically and records `FAILED_ROLLED_BACK`.
3. **Validation Reporting (`GET /api/admin/datasets/imports/{import_id}/report`):** Exports a UTF-8 CSV report listing rejected row numbers and detailed reasons with spreadsheet formula-injection neutralization (`neutralize_formula_cell`).

---

## 4. Synthetic Sample Datasets (`database/synthetic_datasets/`)
All sample datasets in `database/synthetic_datasets/` are clearly marked `SYNTHETIC_DEMONSTRATION` and include valid CSV/XLSX/JSON files plus `synthetic_validation_edge_cases.csv` for demonstrating duplicate, negative duration, unknown FK, invalid date, and formula-injection blocking.
