# Janadrishti — Complete Relational Database Dictionary (46 Tables)

**Schema Totals (ORM Introspected):** `46` tables | `754` columns | `51` foreign keys | `147` indexes.
**Engine Compatibility:** SQLite (development/testing) and MySQL 8.0 (`utf8mb4` / `utf8mb4_unicode_ci` DDL verified).

## Table Inventory Summary

| # | Table Name | Domain | Columns | Foreign Keys | Indexes | Primary Key |
|---|---|---|---:|---:|---:|---|
| 1 | `complaint_clusters` | Module B — Transparency Index & ML | 18 | 0 | 4 | `cluster_id` |
| 2 | `data_sources` | Dataset Ingestion & Provenance | 10 | 0 | 1 | `source_id` |
| 3 | `departments` | Core Governance Catalog | 8 | 0 | 2 | `dept_id` |
| 4 | `file_analytics_records` | Module C — Workflow & Process Mining | 14 | 0 | 1 | `record_id` |
| 5 | `governance_assessments` | Platform Support | 20 | 0 | 7 | `assessment_id` |
| 6 | `government_websites` | Platform Support | 15 | 0 | 2 | `id` |
| 7 | `retention_policies` | Platform Support | 9 | 0 | 2 | `policy_id` |
| 8 | `revoked_tokens` | Platform Support | 4 | 0 | 1 | `jti` |
| 9 | `services` | Core Governance Catalog | 5 | 0 | 1 | `service_id` |
| 10 | `translation_settings` | Platform Support | 4 | 0 | 1 | `lang_code` |
| 11 | `transparency_index` | Platform Support | 7 | 0 | 1 | `index_id` |
| 12 | `users` | Core Auth & RBAC | 9 | 0 | 2 | `id` |
| 13 | `administrative_anomalies` | Module B — Transparency Index & ML | 24 | 1 | 5 | `anomaly_id` |
| 14 | `audit_logs` | DPDP Privacy & Security Governance | 4 | 1 | 1 | `log_id` |
| 15 | `citizen_reminders` | Platform Support | 13 | 1 | 3 | `reminder_id` |
| 16 | `consent_records` | DPDP Privacy & Security Governance | 9 | 1 | 2 | `consent_id` |
| 17 | `conversations` | Platform Support | 6 | 1 | 2 | `conversation_id` |
| 18 | `dataset_imports` | Dataset Ingestion & Provenance | 23 | 1 | 3 | `import_id` |
| 19 | `governance_evidence_snapshots` | Platform Support | 22 | 1 | 3 | `evidence_id` |
| 20 | `governance_interventions` | Cross-Module Intelligence | 19 | 1 | 3 | `intervention_id` |
| 21 | `governance_reports` | Platform Support | 11 | 1 | 2 | `report_id` |
| 22 | `knowledge_documents` | Verified Knowledge Base (RAG) | 25 | 1 | 7 | `doc_id` |
| 23 | `ml_execution_runs` | Platform Support | 13 | 1 | 4 | `ml_run_id` |
| 24 | `ml_model_registry` | Module B — Transparency Index & ML | 18 | 1 | 4 | `model_id` |
| 25 | `offices` | Core Governance Catalog | 11 | 1 | 3 | `office_id` |
| 26 | `privacy_requests` | DPDP Privacy & Security Governance | 9 | 1 | 5 | `request_id` |
| 27 | `security_incidents` | DPDP Privacy & Security Governance | 11 | 1 | 4 | `incident_id` |
| 28 | `service_applications` | Module A — Citizen Grievance & RTI | 21 | 2 | 2 | `application_id` |
| 29 | `transparency_calculation_runs` | Platform Support | 14 | 1 | 4 | `run_id` |
| 30 | `transparency_scoring_configs` | Platform Support | 12 | 1 | 3 | `config_id` |
| 31 | `workflow_calculation_runs` | Platform Support | 13 | 1 | 5 | `calc_run_id` |
| 32 | `conversation_messages` | Platform Support | 11 | 1 | 2 | `message_id` |
| 33 | `grievances` | Module A — Citizen Grievance & RTI | 30 | 6 | 3 | `grievance_id` |
| 34 | `holiday_calendars` | Platform Support | 13 | 1 | 4 | `holiday_id` |
| 35 | `knowledge_chunks` | Verified Knowledge Base (RAG) | 19 | 1 | 6 | `chunk_id` |
| 36 | `reconstructed_file_journeys` | Platform Support | 25 | 1 | 6 | `journey_id` |
| 37 | `rti_requests` | Module A — Citizen Grievance & RTI | 35 | 4 | 4 | `rti_id` |
| 38 | `service_transactions` | Dataset Ingestion & Provenance | 17 | 3 | 4 | `transaction_id` |
| 39 | `transparency_indicators` | Module B — Transparency Index & ML | 48 | 2 | 5 | `indicator_id` |
| 40 | `transparency_recommendations` | Platform Support | 16 | 1 | 2 | `rec_id` |
| 41 | `transparency_scores` | Module B — Transparency Index & ML | 21 | 2 | 2 | `score_id` |
| 42 | `workflow_definitions` | Module C — Workflow & Process Mining | 25 | 2 | 2 | `workflow_id` |
| 43 | `workflow_recommendations` | Platform Support | 16 | 1 | 3 | `wf_rec_id` |
| 44 | `workflow_stage_baselines` | Platform Support | 27 | 1 | 5 | `baseline_id` |
| 45 | `complaint_classifications` | Module B — Transparency Index & ML | 17 | 2 | 4 | `classification_id` |
| 46 | `workflow_events` | Module C — Workflow & Process Mining | 33 | 3 | 5 | `event_id` |

## Detailed Table-by-Table Column Specifications

### `complaint_clusters` (Module B — Transparency Index & ML)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `cluster_id` | `INTEGER` | No | PK | Operational |
| `cluster_code` | `VARCHAR(80)` | No | UNIQUE | Operational |
| `cluster_summary` | `TEXT` | No | — | Operational |
| `grievance_refs_json` | `TEXT` | No | — | Operational |
| `member_count` | `INTEGER` | Yes | — | Operational |
| `clustering_algorithm` | `VARCHAR(80)` | No | — | Operational |
| `model_version` | `VARCHAR(60)` | Yes | — | Operational |
| `period_label` | `VARCHAR(40)` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `dominant_categories_json` | `TEXT` | Yes | — | Operational |
| `service_categories_json` | `TEXT` | Yes | — | Operational |
| `office_groups_json` | `TEXT` | Yes | — | Operational |
| `representative_themes_json` | `TEXT` | Yes | — | Operational |
| `cohesion_score` | `FLOAT` | Yes | — | Operational |
| `growth_delta_pct` | `FLOAT` | Yes | — | Operational |
| `is_small_sample_suppressed` | `BOOLEAN` | Yes | — | Operational |
| `evaluation_metadata_json` | `TEXT` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_complaint_clusters_cluster_id` (cluster_id), `ix_complaint_clusters_period_label` (period_label), `ix_complaint_clusters_source_classification` (source_classification), `ix_complaint_clusters_cluster_code` (cluster_code)


### `data_sources` (Dataset Ingestion & Provenance)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `source_id` | `INTEGER` | No | PK | Operational |
| `name` | `VARCHAR(150)` | No | UNIQUE | Operational |
| `source_type` | `VARCHAR(60)` | No | — | Operational |
| `department` | `VARCHAR(150)` | Yes | — | Operational |
| `url_or_path` | `VARCHAR(500)` | Yes | — | Operational |
| `verification_status` | `VARCHAR(60)` | Yes | — | Operational |
| `is_active` | `BOOLEAN` | Yes | — | Operational |
| `record_count` | `INTEGER` | Yes | — | Operational |
| `description` | `TEXT` | Yes | — | Confidential/PII |
| `last_synced_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_data_sources_source_id` (source_id)


### `departments` (Core Governance Catalog)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `dept_id` | `INTEGER` | No | PK | Operational |
| `code` | `VARCHAR(40)` | No | UNIQUE | Operational |
| `name` | `VARCHAR(150)` | No | UNIQUE | Operational |
| `name_kn` | `VARCHAR(180)` | Yes | — | Operational |
| `head_designation` | `VARCHAR(150)` | Yes | — | Operational |
| `official_portal_url` | `VARCHAR(500)` | Yes | — | Operational |
| `description` | `TEXT` | Yes | — | Confidential/PII |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_departments_code` (code), `ix_departments_dept_id` (dept_id)


### `file_analytics_records` (Module C — Workflow & Process Mining)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `record_id` | `INTEGER` | No | PK | Operational |
| `application_number` | `VARCHAR(64)` | No | UNIQUE | Operational |
| `service_name` | `VARCHAR(150)` | No | — | Operational |
| `department` | `VARCHAR(150)` | No | — | Operational |
| `district` | `VARCHAR(100)` | No | — | Operational |
| `office_name` | `VARCHAR(150)` | No | — | Operational |
| `current_stage` | `VARCHAR(64)` | No | — | Operational |
| `stage_sequence_json` | `TEXT` | No | — | Operational |
| `elapsed_days` | `INTEGER` | Yes | — | Operational |
| `sla_days` | `INTEGER` | Yes | — | Operational |
| `status` | `VARCHAR(30)` | Yes | — | Operational |
| `anomaly_type` | `VARCHAR(100)` | Yes | — | Operational |
| `is_demo_data` | `BOOLEAN` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_file_analytics_records_record_id` (record_id)


### `governance_assessments` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `assessment_id` | `INTEGER` | No | PK | Operational |
| `assessment_uuid` | `VARCHAR(64)` | No | UNIQUE | Operational |
| `input_signature` | `VARCHAR(64)` | No | — | Operational |
| `office_code` | `VARCHAR(50)` | Yes | — | Operational |
| `office_name` | `VARCHAR(150)` | No | — | Operational |
| `service_name` | `VARCHAR(150)` | No | — | Operational |
| `department` | `VARCHAR(150)` | No | — | Operational |
| `period_label` | `VARCHAR(40)` | No | — | Operational |
| `source_classification` | `VARCHAR(60)` | No | — | Operational |
| `workflow_version` | `VARCHAR(40)` | Yes | — | Operational |
| `authorization_tier` | `VARCHAR(40)` | No | — | Operational |
| `available_modules_json` | `TEXT` | Yes | — | Operational |
| `missing_modules_json` | `TEXT` | Yes | — | Operational |
| `evidence_coverage_pct` | `FLOAT` | Yes | — | Operational |
| `compatibility_status` | `VARCHAR(40)` | Yes | — | Operational |
| `findings_json` | `TEXT` | Yes | — | Operational |
| `correlations_json` | `TEXT` | Yes | — | Operational |
| `prioritized_score` | `FLOAT` | Yes | — | Operational |
| `data_quality_warnings_json` | `TEXT` | Yes | — | Operational |
| `computed_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_governance_assessments_source_classification` (source_classification), `ix_governance_assessments_office_code` (office_code), `ix_governance_assessments_assessment_uuid` (assessment_uuid), `ix_governance_assessments_period_label` (period_label), `ix_governance_assessments_assessment_id` (assessment_id), `ix_governance_assessments_input_signature` (input_signature), `ix_governance_assessments_service_name` (service_name)


### `government_websites` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `id` | `INTEGER` | No | PK | Operational |
| `slug` | `VARCHAR(100)` | No | UNIQUE | Operational |
| `website_name` | `VARCHAR(200)` | No | — | Operational |
| `verified_url` | `VARCHAR(500)` | No | — | Operational |
| `alternative_names` | `TEXT` | Yes | — | Operational |
| `kannada_names` | `TEXT` | Yes | — | Operational |
| `search_keywords` | `TEXT` | Yes | — | Operational |
| `department` | `VARCHAR(200)` | No | — | Operational |
| `description` | `TEXT` | No | — | Confidential/PII |
| `available_services` | `TEXT` | Yes | — | Operational |
| `verification_date` | `VARCHAR(30)` | No | — | Operational |
| `verification_status` | `VARCHAR(50)` | Yes | — | Operational |
| `source` | `VARCHAR(300)` | No | — | Operational |
| `is_official` | `BOOLEAN` | Yes | — | Operational |
| `updated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_government_websites_id` (id), `ix_government_websites_slug` (slug)


### `retention_policies` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `policy_id` | `INTEGER` | No | PK | Operational |
| `category_code` | `VARCHAR(60)` | No | UNIQUE | Operational |
| `category_name` | `VARCHAR(150)` | No | — | Operational |
| `retention_days` | `INTEGER` | No | — | Operational |
| `deletion_method` | `VARCHAR(80)` | No | — | Operational |
| `policy_basis` | `TEXT` | No | — | Operational |
| `auto_delete_enabled` | `BOOLEAN` | Yes | — | Operational |
| `last_dry_run_at` | `DATETIME` | Yes | — | Operational |
| `updated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_retention_policies_category_code` (category_code), `ix_retention_policies_policy_id` (policy_id)


### `revoked_tokens` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `jti` | `VARCHAR(64)` | No | PK | Operational |
| `user_id` | `INTEGER` | Yes | — | Operational |
| `revoked_at` | `DATETIME` | Yes | — | Operational |
| `expires_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_revoked_tokens_jti` (jti)


### `services` (Core Governance Catalog)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `service_id` | `INTEGER` | No | PK | Operational |
| `service_name` | `VARCHAR(255)` | No | — | Operational |
| `department` | `VARCHAR(100)` | No | — | Operational |
| `sakala_deadline_days` | `INTEGER` | No | — | Operational |
| `description` | `TEXT` | Yes | — | Confidential/PII |

*Indexes:* `ix_services_service_id` (service_id)


### `translation_settings` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `lang_code` | `VARCHAR(16)` | No | PK | Operational |
| `enabled` | `BOOLEAN` | Yes | — | Operational |
| `custom_overrides_json` | `TEXT` | Yes | — | Operational |
| `updated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_translation_settings_lang_code` (lang_code)


### `transparency_index` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `index_id` | `INTEGER` | No | PK | Operational |
| `office_name` | `VARCHAR(150)` | No | — | Operational |
| `service_name` | `VARCHAR(150)` | No | — | Operational |
| `breach_rate` | `FLOAT` | Yes | — | Operational |
| `complaint_density` | `FLOAT` | Yes | — | Operational |
| `digitization_gap` | `FLOAT` | Yes | — | Operational |
| `risk_score` | `FLOAT` | Yes | — | Operational |

*Indexes:* `ix_transparency_index_index_id` (index_id)


### `users` (Core Auth & RBAC)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `id` | `INTEGER` | No | PK | Operational |
| `name` | `VARCHAR(100)` | No | — | Operational |
| `email` | `VARCHAR(100)` | No | UNIQUE | Confidential/PII |
| `password` | `VARCHAR(255)` | No | — | Confidential/PII |
| `role` | `VARCHAR(30)` | Yes | — | Operational |
| `file_analytics_authorized` | `BOOLEAN` | Yes | — | Operational |
| `language_preference` | `VARCHAR(10)` | Yes | — | Operational |
| `token_valid_after_ts` | `FLOAT` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_users_id` (id), `ix_users_email` (email)


### `administrative_anomalies` (Module B — Transparency Index & ML)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `anomaly_id` | `INTEGER` | No | PK | Operational |
| `run_uuid` | `VARCHAR(64)` | Yes | — | Operational |
| `anomaly_type` | `VARCHAR(80)` | No | — | Operational |
| `detection_method` | `VARCHAR(60)` | No | — | Operational |
| `office_name` | `VARCHAR(150)` | No | — | Operational |
| `service_name` | `VARCHAR(150)` | No | — | Operational |
| `department` | `VARCHAR(150)` | No | — | Operational |
| `district` | `VARCHAR(100)` | No | — | Operational |
| `period_label` | `VARCHAR(40)` | No | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `observed_value` | `FLOAT` | Yes | — | Operational |
| `baseline_value` | `FLOAT` | Yes | — | Operational |
| `deviation_magnitude` | `FLOAT` | Yes | — | Operational |
| `anomaly_score` | `FLOAT` | Yes | — | Operational |
| `sample_size` | `INTEGER` | Yes | — | Operational |
| `feature_values_json` | `TEXT` | Yes | — | Operational |
| `explanation_text` | `TEXT` | No | — | Operational |
| `recommended_action` | `TEXT` | No | — | Operational |
| `limitations` | `TEXT` | No | — | Operational |
| `review_status` | `VARCHAR(40)` | Yes | — | Operational |
| `model_version` | `VARCHAR(60)` | Yes | — | Operational |
| `reviewed_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `reviewed_at` | `DATETIME` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_administrative_anomalies_anomaly_type` (anomaly_type), `ix_administrative_anomalies_period_label` (period_label), `ix_administrative_anomalies_run_uuid` (run_uuid), `ix_administrative_anomalies_anomaly_id` (anomaly_id), `ix_administrative_anomalies_source_classification` (source_classification)


### `audit_logs` (DPDP Privacy & Security Governance)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `log_id` | `INTEGER` | No | PK | Operational |
| `action` | `VARCHAR(100)` | No | — | Operational |
| `user_id` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `timestamp` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_audit_logs_log_id` (log_id)


### `citizen_reminders` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `reminder_id` | `INTEGER` | No | PK | Operational |
| `user_id` | `INTEGER` | No | FK -> `users.id` | Operational |
| `reminder_type` | `VARCHAR(60)` | No | — | Operational |
| `related_entity_type` | `VARCHAR(40)` | Yes | — | Operational |
| `related_entity_id` | `INTEGER` | Yes | — | Operational |
| `title` | `VARCHAR(200)` | No | — | Operational |
| `message` | `TEXT` | No | — | Operational |
| `due_date` | `VARCHAR(20)` | Yes | — | Operational |
| `is_statutory_deadline` | `BOOLEAN` | Yes | — | Operational |
| `is_dismissed` | `BOOLEAN` | Yes | — | Operational |
| `is_completed` | `BOOLEAN` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |
| `dismissed_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_citizen_reminders_user_id` (user_id), `ix_citizen_reminders_due_date` (due_date), `ix_citizen_reminders_reminder_id` (reminder_id)


### `consent_records` (DPDP Privacy & Security Governance)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `consent_id` | `INTEGER` | No | PK | Operational |
| `user_id` | `INTEGER` | No | FK -> `users.id` | Operational |
| `purpose` | `VARCHAR(120)` | No | — | Operational |
| `consent_version` | `VARCHAR(30)` | Yes | — | Operational |
| `granted` | `BOOLEAN` | Yes | — | Operational |
| `processing_permissions_json` | `TEXT` | Yes | — | Operational |
| `granted_at` | `DATETIME` | Yes | — | Operational |
| `withdrawn_at` | `DATETIME` | Yes | — | Operational |
| `updated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_consent_records_consent_id` (consent_id), `ix_consent_records_user_id` (user_id)


### `conversations` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `conversation_id` | `VARCHAR(64)` | No | PK | Operational |
| `user_id` | `INTEGER` | No | FK -> `users.id` | Operational |
| `title` | `VARCHAR(255)` | No | — | Operational |
| `language` | `VARCHAR(20)` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |
| `updated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_conversations_user_id` (user_id), `ix_conversations_conversation_id` (conversation_id)


### `dataset_imports` (Dataset Ingestion & Provenance)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `import_id` | `INTEGER` | No | PK | Operational |
| `import_uuid` | `VARCHAR(64)` | No | UNIQUE | Operational |
| `dataset_category` | `VARCHAR(80)` | No | — | Operational |
| `source_classification` | `VARCHAR(60)` | No | — | Operational |
| `dataset_name` | `VARCHAR(200)` | No | — | Operational |
| `source_reference` | `VARCHAR(300)` | Yes | — | Operational |
| `authorization_note` | `TEXT` | Yes | — | Operational |
| `file_name` | `VARCHAR(200)` | No | — | Operational |
| `file_format` | `VARCHAR(20)` | No | — | Operational |
| `file_sha256` | `VARCHAR(64)` | No | — | Operational |
| `dataset_version` | `VARCHAR(40)` | Yes | — | Operational |
| `uploaded_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `validation_status` | `VARCHAR(40)` | Yes | — | Operational |
| `total_rows` | `INTEGER` | Yes | — | Operational |
| `accepted_count` | `INTEGER` | Yes | — | Operational |
| `rejected_count` | `INTEGER` | Yes | — | Operational |
| `duplicate_count` | `INTEGER` | Yes | — | Operational |
| `pii_redacted_count` | `INTEGER` | Yes | — | Operational |
| `import_status` | `VARCHAR(40)` | Yes | — | Operational |
| `preview_payload_json` | `TEXT` | Yes | — | Operational |
| `rejected_rows_json` | `TEXT` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |
| `committed_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_dataset_imports_dataset_category` (dataset_category), `ix_dataset_imports_import_uuid` (import_uuid), `ix_dataset_imports_import_id` (import_id)


### `governance_evidence_snapshots` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `evidence_id` | `INTEGER` | No | PK | Operational |
| `evidence_uid` | `VARCHAR(64)` | No | UNIQUE | Operational |
| `assessment_id` | `INTEGER` | Yes | FK -> `governance_assessments.assessment_id` | Operational |
| `originating_module` | `VARCHAR(30)` | No | — | Operational |
| `metric_type` | `VARCHAR(80)` | No | — | Operational |
| `office_code` | `VARCHAR(50)` | Yes | — | Operational |
| `service_name` | `VARCHAR(150)` | No | — | Operational |
| `period_label` | `VARCHAR(40)` | No | — | Operational |
| `value_float` | `FLOAT` | Yes | — | Operational |
| `value_text` | `VARCHAR(200)` | Yes | — | Operational |
| `unit` | `VARCHAR(40)` | Yes | — | Operational |
| `sample_size` | `INTEGER` | Yes | — | Operational |
| `evidence_coverage_pct` | `FLOAT` | Yes | — | Operational |
| `dataset_version` | `VARCHAR(60)` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | No | — | Operational |
| `calculation_method` | `VARCHAR(120)` | No | — | Operational |
| `model_version` | `VARCHAR(60)` | Yes | — | Operational |
| `workflow_version` | `VARCHAR(40)` | Yes | — | Operational |
| `source_reference` | `VARCHAR(255)` | Yes | — | Operational |
| `data_limitations` | `TEXT` | Yes | — | Operational |
| `authorization_scope` | `VARCHAR(60)` | No | — | Operational |
| `calculated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_governance_evidence_snapshots_evidence_uid` (evidence_uid), `ix_governance_evidence_snapshots_originating_module` (originating_module), `ix_governance_evidence_snapshots_evidence_id` (evidence_id)


### `governance_interventions` (Cross-Module Intelligence)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `intervention_id` | `INTEGER` | No | PK | Operational |
| `intervention_code` | `VARCHAR(64)` | No | UNIQUE | Operational |
| `recommendation_ref` | `VARCHAR(100)` | Yes | — | Operational |
| `associated_findings` | `TEXT` | No | — | Operational |
| `proposed_intervention` | `TEXT` | No | — | Operational |
| `affected_office` | `VARCHAR(150)` | No | — | Operational |
| `affected_service` | `VARCHAR(150)` | No | — | Operational |
| `review_status` | `VARCHAR(40)` | Yes | — | Operational |
| `responsible_role` | `VARCHAR(120)` | No | — | Operational |
| `target_review_date` | `VARCHAR(20)` | Yes | — | Operational |
| `baseline_period` | `VARCHAR(40)` | Yes | — | Operational |
| `baseline_metrics_json` | `TEXT` | Yes | — | Operational |
| `followup_period` | `VARCHAR(40)` | Yes | — | Operational |
| `followup_metrics_json` | `TEXT` | Yes | — | Operational |
| `review_notes` | `TEXT` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `created_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |
| `updated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_governance_interventions_intervention_id` (intervention_id), `ix_governance_interventions_review_status` (review_status), `ix_governance_interventions_intervention_code` (intervention_code)


### `governance_reports` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `report_id` | `INTEGER` | No | PK | Operational |
| `report_uuid` | `VARCHAR(64)` | No | UNIQUE | Operational |
| `report_type` | `VARCHAR(80)` | No | — | Operational |
| `title` | `VARCHAR(255)` | No | — | Operational |
| `period_label` | `VARCHAR(40)` | No | — | Operational |
| `filters_json` | `TEXT` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | No | — | Operational |
| `file_format` | `VARCHAR(20)` | No | — | Operational |
| `authorization_scope` | `VARCHAR(60)` | No | — | Operational |
| `generated_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `generated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_governance_reports_report_uuid` (report_uuid), `ix_governance_reports_report_id` (report_id)


### `knowledge_documents` (Verified Knowledge Base (RAG))

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `doc_id` | `INTEGER` | No | PK | Operational |
| `doc_code` | `VARCHAR(80)` | No | UNIQUE | Operational |
| `title` | `VARCHAR(255)` | No | — | Operational |
| `issuing_authority` | `VARCHAR(200)` | No | — | Operational |
| `official_source_url` | `VARCHAR(500)` | Yes | — | Operational |
| `document_category` | `VARCHAR(80)` | Yes | — | Operational |
| `department` | `VARCHAR(150)` | Yes | — | Operational |
| `service_name` | `VARCHAR(180)` | Yes | — | Operational |
| `document_version` | `VARCHAR(40)` | Yes | — | Operational |
| `publication_date` | `VARCHAR(20)` | Yes | — | Operational |
| `effective_date` | `VARCHAR(20)` | Yes | — | Operational |
| `expiry_or_superseded_date` | `VARCHAR(20)` | Yes | — | Operational |
| `superseded_by_doc_id` | `INTEGER` | Yes | — | Operational |
| `verification_status` | `VARCHAR(50)` | Yes | — | Operational |
| `document_hash` | `VARCHAR(64)` | No | — | Operational |
| `language` | `VARCHAR(30)` | Yes | — | Operational |
| `uploaded_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `ocr_used` | `BOOLEAN` | Yes | — | Operational |
| `ocr_quality_status` | `VARCHAR(60)` | Yes | — | Operational |
| `ingestion_error` | `TEXT` | Yes | — | Operational |
| `chunk_count` | `INTEGER` | Yes | — | Operational |
| `embedding_model` | `VARCHAR(80)` | Yes | — | Operational |
| `embedding_status` | `VARCHAR(40)` | Yes | — | Operational |
| `ingested_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_knowledge_documents_service_name` (service_name), `ix_knowledge_documents_document_category` (document_category), `ix_knowledge_documents_document_hash` (document_hash), `ix_knowledge_documents_department` (department), `ix_knowledge_documents_doc_code` (doc_code), `ix_knowledge_documents_verification_status` (verification_status), `ix_knowledge_documents_doc_id` (doc_id)


### `ml_execution_runs` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `ml_run_id` | `INTEGER` | No | PK | Operational |
| `run_uuid` | `VARCHAR(64)` | No | UNIQUE | Operational |
| `input_signature` | `VARCHAR(64)` | No | — | Operational |
| `model_purpose` | `VARCHAR(60)` | No | — | Operational |
| `source_classification` | `VARCHAR(60)` | No | — | Operational |
| `period_label` | `VARCHAR(40)` | Yes | — | Operational |
| `status` | `VARCHAR(40)` | Yes | — | Operational |
| `records_evaluated` | `INTEGER` | Yes | — | Operational |
| `summary_json` | `TEXT` | Yes | — | Operational |
| `error_message` | `TEXT` | Yes | — | Operational |
| `triggered_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `started_at` | `DATETIME` | Yes | — | Operational |
| `completed_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_ml_execution_runs_input_signature` (input_signature), `ix_ml_execution_runs_run_uuid` (run_uuid), `ix_ml_execution_runs_model_purpose` (model_purpose), `ix_ml_execution_runs_ml_run_id` (ml_run_id)


### `ml_model_registry` (Module B — Transparency Index & ML)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `model_id` | `INTEGER` | No | PK | Operational |
| `model_code` | `VARCHAR(80)` | No | UNIQUE | Operational |
| `model_purpose` | `VARCHAR(60)` | No | — | Operational |
| `algorithm` | `VARCHAR(80)` | No | — | Operational |
| `model_version` | `VARCHAR(60)` | No | — | Operational |
| `training_dataset_version` | `VARCHAR(80)` | No | — | Operational |
| `source_classification` | `VARCHAR(60)` | No | — | Operational |
| `feature_config_json` | `TEXT` | Yes | — | Operational |
| `training_params_json` | `TEXT` | Yes | — | Operational |
| `evaluation_metrics_json` | `TEXT` | Yes | — | Operational |
| `confusion_matrix_json` | `TEXT` | Yes | — | Operational |
| `artifact_path` | `VARCHAR(255)` | Yes | — | Operational |
| `artifact_sha256` | `VARCHAR(64)` | Yes | — | Operational |
| `is_active` | `BOOLEAN` | Yes | — | Operational |
| `review_status` | `VARCHAR(40)` | Yes | — | Operational |
| `consent_policy_note` | `TEXT` | Yes | — | Operational |
| `trained_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `trained_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_ml_model_registry_model_id` (model_id), `ix_ml_model_registry_model_purpose` (model_purpose), `ix_ml_model_registry_is_active` (is_active), `ix_ml_model_registry_model_code` (model_code)


### `offices` (Core Governance Catalog)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `office_id` | `INTEGER` | No | PK | Operational |
| `office_code` | `VARCHAR(50)` | No | UNIQUE | Operational |
| `office_name` | `VARCHAR(200)` | No | — | Operational |
| `department_id` | `INTEGER` | Yes | FK -> `departments.dept_id` | Operational |
| `department_name` | `VARCHAR(150)` | No | — | Operational |
| `district` | `VARCHAR(100)` | No | — | Operational |
| `jurisdiction` | `VARCHAR(150)` | Yes | — | Operational |
| `office_type` | `VARCHAR(80)` | Yes | — | Operational |
| `is_active` | `BOOLEAN` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_offices_office_code` (office_code), `ix_offices_district` (district), `ix_offices_office_id` (office_id)


### `privacy_requests` (DPDP Privacy & Security Governance)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `request_id` | `INTEGER` | No | PK | Operational |
| `request_uuid` | `VARCHAR(64)` | No | UNIQUE | Operational |
| `user_id` | `INTEGER` | No | FK -> `users.id` | Operational |
| `request_type` | `VARCHAR(40)` | No | — | Operational |
| `status` | `VARCHAR(40)` | Yes | — | Operational |
| `details_json` | `TEXT` | Yes | — | Operational |
| `admin_notes` | `TEXT` | Yes | — | Operational |
| `requested_at` | `DATETIME` | Yes | — | Operational |
| `resolved_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_privacy_requests_request_uuid` (request_uuid), `ix_privacy_requests_request_type` (request_type), `ix_privacy_requests_request_id` (request_id), `ix_privacy_requests_user_id` (user_id), `ix_privacy_requests_status` (status)


### `security_incidents` (DPDP Privacy & Security Governance)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `incident_id` | `INTEGER` | No | PK | Operational |
| `incident_code` | `VARCHAR(64)` | No | UNIQUE | Operational |
| `severity` | `VARCHAR(20)` | No | — | Operational |
| `category` | `VARCHAR(80)` | No | — | Operational |
| `summary` | `TEXT` | No | — | Operational |
| `affected_scope` | `VARCHAR(200)` | No | — | Operational |
| `status` | `VARCHAR(40)` | Yes | — | Operational |
| `containment_actions` | `TEXT` | Yes | — | Operational |
| `reported_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |
| `resolved_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_security_incidents_incident_id` (incident_id), `ix_security_incidents_severity` (severity), `ix_security_incidents_status` (status), `ix_security_incidents_incident_code` (incident_code)


### `service_applications` (Module A — Citizen Grievance & RTI)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `application_id` | `INTEGER` | No | PK | Operational |
| `user_id` | `INTEGER` | No | FK -> `users.id` | Operational |
| `service_id` | `INTEGER` | Yes | FK -> `services.service_id` | Operational |
| `application_number` | `VARCHAR(100)` | No | — | Operational |
| `gsc_number` | `VARCHAR(100)` | Yes | — | Operational |
| `department` | `VARCHAR(150)` | No | — | Operational |
| `service_name` | `VARCHAR(200)` | No | — | Operational |
| `submission_date` | `VARCHAR(20)` | No | — | Operational |
| `expected_completion_date` | `VARCHAR(20)` | Yes | — | Operational |
| `recorded_status` | `VARCHAR(60)` | Yes | — | Operational |
| `status_verification_source` | `VARCHAR(50)` | Yes | — | Operational |
| `official_tracking_url` | `VARCHAR(500)` | Yes | — | Operational |
| `office_name` | `VARCHAR(180)` | Yes | — | Operational |
| `actual_completion_date` | `VARCHAR(20)` | Yes | — | Operational |
| `related_grievance_id` | `INTEGER` | Yes | — | Operational |
| `related_rti_id` | `INTEGER` | Yes | — | Operational |
| `deadline_basis` | `TEXT` | Yes | — | Operational |
| `notes` | `TEXT` | Yes | — | Operational |
| `timeline_json` | `TEXT` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |
| `updated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_service_applications_user_id` (user_id), `ix_service_applications_application_id` (application_id)


### `transparency_calculation_runs` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `run_id` | `INTEGER` | No | PK | Operational |
| `run_uuid` | `VARCHAR(64)` | No | UNIQUE | Operational |
| `input_signature` | `VARCHAR(64)` | No | — | Operational |
| `trigger_source` | `VARCHAR(80)` | No | — | Operational |
| `period_label` | `VARCHAR(40)` | No | — | Operational |
| `source_classification` | `VARCHAR(60)` | No | — | Operational |
| `config_version` | `VARCHAR(40)` | No | — | Operational |
| `status` | `VARCHAR(40)` | Yes | — | Operational |
| `records_evaluated` | `INTEGER` | Yes | — | Operational |
| `groups_computed` | `INTEGER` | Yes | — | Operational |
| `error_message` | `TEXT` | Yes | — | Operational |
| `triggered_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `started_at` | `DATETIME` | Yes | — | Operational |
| `completed_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_transparency_calculation_runs_run_id` (run_id), `ix_transparency_calculation_runs_period_label` (period_label), `ix_transparency_calculation_runs_input_signature` (input_signature), `ix_transparency_calculation_runs_run_uuid` (run_uuid)


### `transparency_scoring_configs` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `config_id` | `INTEGER` | No | PK | Operational |
| `config_version` | `VARCHAR(40)` | No | UNIQUE | Operational |
| `weights_json` | `TEXT` | No | — | Operational |
| `normalization_profile_json` | `TEXT` | No | — | Operational |
| `risk_thresholds_json` | `TEXT` | No | — | Operational |
| `min_evidence_coverage_pct` | `FLOAT` | Yes | — | Operational |
| `min_sample_size` | `INTEGER` | Yes | — | Operational |
| `partial_digital_weight` | `FLOAT` | Yes | — | Operational |
| `is_active` | `BOOLEAN` | Yes | — | Operational |
| `config_note` | `TEXT` | Yes | — | Operational |
| `created_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_transparency_scoring_configs_config_id` (config_id), `ix_transparency_scoring_configs_config_version` (config_version), `ix_transparency_scoring_configs_is_active` (is_active)


### `workflow_calculation_runs` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `calc_run_id` | `INTEGER` | No | PK | Operational |
| `run_uuid` | `VARCHAR(64)` | No | UNIQUE | Operational |
| `input_signature` | `VARCHAR(64)` | No | — | Operational |
| `source_classification` | `VARCHAR(60)` | No | — | Operational |
| `period_label` | `VARCHAR(40)` | Yes | — | Operational |
| `status` | `VARCHAR(40)` | Yes | — | Operational |
| `files_reconstructed` | `INTEGER` | Yes | — | Operational |
| `events_processed` | `INTEGER` | Yes | — | Operational |
| `events_excluded_invalid` | `INTEGER` | Yes | — | Operational |
| `summary_json` | `TEXT` | Yes | — | Operational |
| `triggered_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `started_at` | `DATETIME` | Yes | — | Operational |
| `completed_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_workflow_calculation_runs_calc_run_id` (calc_run_id), `ix_workflow_calculation_runs_period_label` (period_label), `ix_workflow_calculation_runs_input_signature` (input_signature), `ix_workflow_calculation_runs_source_classification` (source_classification), `ix_workflow_calculation_runs_run_uuid` (run_uuid)


### `conversation_messages` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `message_id` | `INTEGER` | No | PK | Operational |
| `conversation_id` | `VARCHAR(64)` | No | FK -> `conversations.conversation_id` | Operational |
| `role` | `VARCHAR(20)` | No | — | Operational |
| `content` | `TEXT` | No | — | Operational |
| `intent` | `VARCHAR(64)` | Yes | — | Operational |
| `language` | `VARCHAR(20)` | Yes | — | Operational |
| `sources_json` | `TEXT` | Yes | — | Operational |
| `actions_json` | `TEXT` | Yes | — | Operational |
| `followups_json` | `TEXT` | Yes | — | Operational |
| `metadata_json` | `TEXT` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_conversation_messages_conversation_id` (conversation_id), `ix_conversation_messages_message_id` (message_id)


### `grievances` (Module A — Citizen Grievance & RTI)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `grievance_id` | `INTEGER` | No | PK | Operational |
| `user_id` | `INTEGER` | No | FK -> `users.id` | Operational |
| `service_id` | `INTEGER` | Yes | FK -> `services.service_id` | Operational |
| `subject` | `VARCHAR(255)` | Yes | — | Operational |
| `complaint_category` | `VARCHAR(100)` | Yes | — | Operational |
| `department` | `VARCHAR(150)` | Yes | — | Operational |
| `recipient_authority` | `VARCHAR(200)` | Yes | — | Operational |
| `document_language` | `VARCHAR(60)` | Yes | — | Operational |
| `application_number` | `VARCHAR(100)` | Yes | — | Operational |
| `grievance_text` | `TEXT` | No | — | Confidential/PII |
| `generated_complaint` | `TEXT` | Yes | — | Operational |
| `status` | `VARCHAR(50)` | Yes | — | Operational |
| `acknowledgment_number` | `VARCHAR(100)` | Yes | — | Operational |
| `submitted_at` | `VARCHAR(30)` | Yes | — | Operational |
| `escalation_info` | `TEXT` | Yes | — | Operational |
| `is_anonymized_consented` | `BOOLEAN` | Yes | — | Operational |
| `consent_id` | `INTEGER` | Yes | FK -> `consent_records.consent_id` | Operational |
| `application_id` | `INTEGER` | Yes | FK -> `service_applications.application_id` | Operational |
| `routing_mechanism` | `VARCHAR(60)` | Yes | — | Operational |
| `followup_notes` | `TEXT` | Yes | — | Operational |
| `supporting_doc_refs` | `TEXT` | Yes | — | Operational |
| `resolution_summary` | `TEXT` | Yes | — | Operational |
| `status_history_json` | `TEXT` | Yes | — | Operational |
| `revision_history_json` | `TEXT` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `import_id` | `INTEGER` | Yes | FK -> `dataset_imports.import_id` | Operational |
| `office_id` | `INTEGER` | Yes | FK -> `offices.office_id` | Operational |
| `office_code` | `VARCHAR(50)` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |
| `updated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_grievances_grievance_id` (grievance_id), `ix_grievances_office_code` (office_code), `ix_grievances_user_id` (user_id)


### `holiday_calendars` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `holiday_id` | `INTEGER` | No | PK | Operational |
| `holiday_date` | `VARCHAR(20)` | No | — | Operational |
| `holiday_name` | `VARCHAR(200)` | No | — | Operational |
| `applicable_year` | `INTEGER` | No | — | Operational |
| `state_or_region` | `VARCHAR(120)` | No | — | Operational |
| `holiday_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `official_notification_ref` | `VARCHAR(200)` | Yes | — | Operational |
| `verification_status` | `VARCHAR(50)` | Yes | — | Operational |
| `effective_date` | `VARCHAR(20)` | Yes | — | Operational |
| `source_doc_id` | `INTEGER` | Yes | FK -> `knowledge_documents.doc_id` | Operational |
| `source_title` | `VARCHAR(255)` | Yes | — | Operational |
| `last_verified_date` | `VARCHAR(20)` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_holiday_calendars_applicable_year` (applicable_year), `ix_holiday_calendars_holiday_id` (holiday_id), `ix_holiday_calendars_verification_status` (verification_status), `ix_holiday_calendars_holiday_date` (holiday_date)


### `knowledge_chunks` (Verified Knowledge Base (RAG))

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `chunk_id` | `INTEGER` | No | PK | Operational |
| `doc_id` | `INTEGER` | No | FK -> `knowledge_documents.doc_id` | Operational |
| `chunk_index` | `INTEGER` | No | — | Operational |
| `section_identifier` | `VARCHAR(180)` | Yes | — | Operational |
| `page_reference` | `VARCHAR(40)` | Yes | — | Operational |
| `language` | `VARCHAR(30)` | Yes | — | Operational |
| `department` | `VARCHAR(150)` | Yes | — | Operational |
| `service_name` | `VARCHAR(180)` | Yes | — | Operational |
| `document_category` | `VARCHAR(80)` | Yes | — | Operational |
| `verification_status` | `VARCHAR(50)` | Yes | — | Operational |
| `effective_date` | `VARCHAR(20)` | Yes | — | Operational |
| `token_count` | `INTEGER` | Yes | — | Operational |
| `chunk_text` | `TEXT` | No | — | Operational |
| `embedding_json` | `TEXT` | Yes | — | Operational |
| `embedding_model` | `VARCHAR(80)` | Yes | — | Operational |
| `embedding_dim` | `INTEGER` | Yes | — | Operational |
| `chunk_hash` | `VARCHAR(64)` | Yes | — | Operational |
| `retrieval_metadata_json` | `TEXT` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_knowledge_chunks_service_name` (service_name), `ix_knowledge_chunks_chunk_id` (chunk_id), `ix_knowledge_chunks_department` (department), `ix_knowledge_chunks_chunk_hash` (chunk_hash), `ix_knowledge_chunks_verification_status` (verification_status), `ix_knowledge_chunks_doc_id` (doc_id)


### `reconstructed_file_journeys` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `journey_id` | `INTEGER` | No | PK | Operational |
| `calc_run_id` | `INTEGER` | Yes | FK -> `workflow_calculation_runs.calc_run_id` | Operational |
| `file_ref_pseudo` | `VARCHAR(100)` | No | — | Operational |
| `workflow_code` | `VARCHAR(80)` | No | — | Operational |
| `workflow_version` | `VARCHAR(40)` | Yes | — | Operational |
| `service_name` | `VARCHAR(150)` | No | — | Operational |
| `office_code` | `VARCHAR(50)` | Yes | — | Operational |
| `office_name` | `VARCHAR(150)` | No | — | Operational |
| `department` | `VARCHAR(150)` | No | — | Operational |
| `district` | `VARCHAR(100)` | No | — | Operational |
| `period_label` | `VARCHAR(40)` | No | — | Operational |
| `source_classification` | `VARCHAR(60)` | No | — | Operational |
| `priority_category` | `VARCHAR(40)` | Yes | — | Operational |
| `completion_status` | `VARCHAR(40)` | No | — | Operational |
| `conformance_status` | `VARCHAR(40)` | No | — | Operational |
| `total_elapsed_days` | `FLOAT` | Yes | — | Operational |
| `active_processing_days` | `FLOAT` | Yes | — | Operational |
| `queue_wait_days` | `FLOAT` | Yes | — | Operational |
| `hold_days` | `FLOAT` | Yes | — | Operational |
| `rework_count` | `INTEGER` | Yes | — | Operational |
| `transfer_count` | `INTEGER` | Yes | — | Operational |
| `stage_occurrences_json` | `TEXT` | Yes | — | Operational |
| `conformance_findings_json` | `TEXT` | Yes | — | Operational |
| `data_quality_notes` | `TEXT` | Yes | — | Operational |
| `calculated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_reconstructed_file_journeys_journey_id` (journey_id), `ix_reconstructed_file_journeys_conformance_status` (conformance_status), `ix_reconstructed_file_journeys_workflow_code` (workflow_code), `ix_reconstructed_file_journeys_file_ref_pseudo` (file_ref_pseudo), `ix_reconstructed_file_journeys_source_classification` (source_classification), `ix_reconstructed_file_journeys_period_label` (period_label)


### `rti_requests` (Module A — Citizen Grievance & RTI)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `rti_id` | `INTEGER` | No | PK | Operational |
| `user_id` | `INTEGER` | No | FK -> `users.id` | Operational |
| `applicant_name` | `VARCHAR(150)` | Yes | — | Operational |
| `public_authority` | `VARCHAR(200)` | Yes | — | Operational |
| `pio_details` | `VARCHAR(255)` | Yes | — | Operational |
| `subject` | `VARCHAR(255)` | Yes | — | Operational |
| `information_items_json` | `TEXT` | Yes | — | Operational |
| `time_period` | `VARCHAR(150)` | Yes | — | Operational |
| `file_reference_number` | `VARCHAR(100)` | Yes | — | Operational |
| `delivery_mode` | `VARCHAR(80)` | Yes | — | Operational |
| `document_language` | `VARCHAR(60)` | Yes | — | Operational |
| `generated_rti` | `TEXT` | No | — | Operational |
| `department` | `VARCHAR(100)` | No | — | Operational |
| `status` | `VARCHAR(50)` | Yes | — | Operational |
| `acknowledgment_number` | `VARCHAR(100)` | Yes | — | Operational |
| `submitted_at` | `VARCHAR(30)` | Yes | — | Operational |
| `response_deadline` | `VARCHAR(30)` | Yes | — | Operational |
| `response_received` | `TEXT` | Yes | — | Operational |
| `appeal_info` | `TEXT` | Yes | — | Operational |
| `application_id` | `INTEGER` | Yes | FK -> `service_applications.application_id` | Operational |
| `response_received_at` | `VARCHAR(30)` | Yes | — | Operational |
| `partial_response_notes` | `TEXT` | Yes | — | Operational |
| `rejection_reason` | `TEXT` | Yes | — | Operational |
| `is_first_appeal` | `BOOLEAN` | Yes | — | Operational |
| `deadline_rule_verified` | `BOOLEAN` | Yes | — | Operational |
| `rti_category` | `VARCHAR(60)` | Yes | — | Operational |
| `classification_provenance` | `VARCHAR(80)` | Yes | — | Operational |
| `status_history_json` | `TEXT` | Yes | — | Operational |
| `revision_history_json` | `TEXT` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `import_id` | `INTEGER` | Yes | FK -> `dataset_imports.import_id` | Operational |
| `office_id` | `INTEGER` | Yes | FK -> `offices.office_id` | Operational |
| `office_code` | `VARCHAR(50)` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |
| `updated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_rti_requests_user_id` (user_id), `ix_rti_requests_rti_category` (rti_category), `ix_rti_requests_rti_id` (rti_id), `ix_rti_requests_office_code` (office_code)


### `service_transactions` (Dataset Ingestion & Provenance)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `transaction_id` | `INTEGER` | No | PK | Operational |
| `application_ref_pseudo` | `VARCHAR(100)` | No | UNIQUE | Operational |
| `service_id` | `INTEGER` | Yes | FK -> `services.service_id` | Operational |
| `service_code` | `VARCHAR(60)` | Yes | — | Operational |
| `office_id` | `INTEGER` | Yes | FK -> `offices.office_id` | Operational |
| `office_code` | `VARCHAR(50)` | Yes | — | Operational |
| `application_date` | `VARCHAR(20)` | No | — | Operational |
| `applicable_deadline_days` | `INTEGER` | Yes | — | Operational |
| `expected_completion_date` | `VARCHAR(20)` | Yes | — | Operational |
| `completion_date` | `VARCHAR(20)` | Yes | — | Operational |
| `application_status` | `VARCHAR(50)` | No | — | Operational |
| `processing_duration_days` | `INTEGER` | Yes | — | Operational |
| `sla_breached` | `BOOLEAN` | Yes | — | Operational |
| `verified_rule_ref` | `VARCHAR(120)` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `import_id` | `INTEGER` | Yes | FK -> `dataset_imports.import_id` | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_service_transactions_office_code` (office_code), `ix_service_transactions_transaction_id` (transaction_id), `ix_service_transactions_service_code` (service_code), `ix_service_transactions_application_ref_pseudo` (application_ref_pseudo)


### `transparency_indicators` (Module B — Transparency Index & ML)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `indicator_id` | `INTEGER` | No | PK | Operational |
| `department` | `VARCHAR(150)` | No | — | Operational |
| `district` | `VARCHAR(100)` | No | — | Operational |
| `office_name` | `VARCHAR(150)` | No | — | Operational |
| `office_code` | `VARCHAR(50)` | Yes | — | Operational |
| `service_name` | `VARCHAR(150)` | No | — | Operational |
| `service_code` | `VARCHAR(60)` | Yes | — | Operational |
| `period_label` | `VARCHAR(40)` | No | — | Operational |
| `breach_rate_score` | `FLOAT` | Yes | — | Operational |
| `complaint_density_score` | `FLOAT` | Yes | — | Operational |
| `rti_pattern_score` | `FLOAT` | Yes | — | Operational |
| `digitization_gap_score` | `FLOAT` | Yes | — | Operational |
| `processing_variance_score` | `FLOAT` | Yes | — | Operational |
| `sample_size` | `INTEGER` | Yes | — | Operational |
| `is_demo_data` | `BOOLEAN` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `import_id` | `INTEGER` | Yes | FK -> `dataset_imports.import_id` | Operational |
| `office_id` | `INTEGER` | Yes | FK -> `offices.office_id` | Operational |
| `source_dataset_ids_json` | `TEXT` | Yes | — | Operational |
| `config_version` | `VARCHAR(40)` | Yes | — | Operational |
| `breach_numerator` | `INTEGER` | Yes | — | Operational |
| `breach_denominator` | `INTEGER` | Yes | — | Operational |
| `breach_excluded_count` | `INTEGER` | Yes | — | Operational |
| `breach_raw_rate` | `FLOAT` | Yes | — | Operational |
| `breach_status` | `VARCHAR(40)` | Yes | — | Operational |
| `complaint_numerator` | `INTEGER` | Yes | — | Operational |
| `complaint_denominator` | `INTEGER` | Yes | — | Operational |
| `complaint_raw_density` | `FLOAT` | Yes | — | Operational |
| `complaint_status` | `VARCHAR(40)` | Yes | — | Operational |
| `rti_numerator` | `INTEGER` | Yes | — | Operational |
| `rti_denominator` | `INTEGER` | Yes | — | Operational |
| `rti_raw_share` | `FLOAT` | Yes | — | Operational |
| `rti_status` | `VARCHAR(40)` | Yes | — | Operational |
| `digitization_manual_count` | `FLOAT` | Yes | — | Operational |
| `digitization_partial_count` | `INTEGER` | Yes | — | Operational |
| `digitization_total_stages` | `INTEGER` | Yes | — | Operational |
| `digitization_raw_gap` | `FLOAT` | Yes | — | Operational |
| `digitization_status` | `VARCHAR(40)` | Yes | — | Operational |
| `variance_raw_cv` | `FLOAT` | Yes | — | Operational |
| `variance_mean_days` | `FLOAT` | Yes | — | Operational |
| `variance_std_days` | `FLOAT` | Yes | — | Operational |
| `variance_iqr_days` | `FLOAT` | Yes | — | Operational |
| `variance_sample_size` | `INTEGER` | Yes | — | Operational |
| `variance_outlier_count` | `INTEGER` | Yes | — | Operational |
| `variance_status` | `VARCHAR(40)` | Yes | — | Operational |
| `evidence_coverage_pct` | `FLOAT` | Yes | — | Operational |
| `calculated_at` | `DATETIME` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_transparency_indicators_period_label` (period_label), `ix_transparency_indicators_service_code` (service_code), `ix_transparency_indicators_indicator_id` (indicator_id), `ix_transparency_indicators_source_classification` (source_classification), `ix_transparency_indicators_office_code` (office_code)


### `transparency_recommendations` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `rec_id` | `INTEGER` | No | PK | Operational |
| `run_id` | `INTEGER` | Yes | FK -> `transparency_calculation_runs.run_id` | Operational |
| `office_name` | `VARCHAR(150)` | No | — | Operational |
| `service_name` | `VARCHAR(150)` | No | — | Operational |
| `department` | `VARCHAR(150)` | No | — | Operational |
| `district` | `VARCHAR(100)` | No | — | Operational |
| `period_label` | `VARCHAR(40)` | No | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `title` | `VARCHAR(220)` | No | — | Operational |
| `supporting_indicator` | `VARCHAR(80)` | No | — | Operational |
| `supporting_evidence` | `TEXT` | No | — | Operational |
| `priority` | `VARCHAR(30)` | No | — | Operational |
| `expected_objective` | `TEXT` | No | — | Operational |
| `data_limitations` | `TEXT` | No | — | Operational |
| `cost_comparison_note` | `TEXT` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_transparency_recommendations_rec_id` (rec_id), `ix_transparency_recommendations_period_label` (period_label)


### `transparency_scores` (Module B — Transparency Index & ML)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `score_id` | `INTEGER` | No | PK | Operational |
| `scope_type` | `VARCHAR(40)` | No | — | Operational |
| `scope_name` | `VARCHAR(150)` | No | — | Operational |
| `office_id` | `INTEGER` | Yes | FK -> `offices.office_id` | Operational |
| `service_id` | `INTEGER` | Yes | FK -> `services.service_id` | Operational |
| `period_label` | `VARCHAR(40)` | No | — | Operational |
| `overall_score` | `FLOAT` | No | — | Operational |
| `risk_classification` | `VARCHAR(60)` | No | — | Operational |
| `weights_json` | `TEXT` | No | — | Operational |
| `indicator_contributions_json` | `TEXT` | No | — | Operational |
| `indicator_details_json` | `TEXT` | Yes | — | Operational |
| `missing_indicators_json` | `TEXT` | Yes | — | Operational |
| `evidence_coverage_pct` | `FLOAT` | Yes | — | Operational |
| `sample_size` | `INTEGER` | Yes | — | Operational |
| `confidence_level` | `VARCHAR(30)` | Yes | — | Operational |
| `is_provisional` | `BOOLEAN` | Yes | — | Operational |
| `config_version` | `VARCHAR(40)` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `source_dataset_ids_json` | `TEXT` | Yes | — | Operational |
| `is_demo_data` | `BOOLEAN` | Yes | — | Operational |
| `calculated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_transparency_scores_period_label` (period_label), `ix_transparency_scores_score_id` (score_id)


### `workflow_definitions` (Module C — Workflow & Process Mining)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `workflow_id` | `INTEGER` | No | PK | Operational |
| `workflow_code` | `VARCHAR(80)` | No | UNIQUE | Operational |
| `service_id` | `INTEGER` | Yes | FK -> `services.service_id` | Operational |
| `service_name` | `VARCHAR(200)` | No | — | Operational |
| `workflow_version` | `VARCHAR(40)` | Yes | — | Operational |
| `effective_date` | `VARCHAR(20)` | No | — | Operational |
| `superseded_date` | `VARCHAR(20)` | Yes | — | Operational |
| `mandatory_stages_json` | `TEXT` | No | — | Operational |
| `optional_stages_json` | `TEXT` | No | — | Operational |
| `conditional_stages_json` | `TEXT` | No | — | Operational |
| `parallel_stages_json` | `TEXT` | No | — | Operational |
| `alternative_paths_json` | `TEXT` | No | — | Operational |
| `permitted_transitions_json` | `TEXT` | No | — | Operational |
| `rework_loops_json` | `TEXT` | No | — | Operational |
| `approval_dependencies_json` | `TEXT` | No | — | Operational |
| `discretionary_stages_json` | `TEXT` | No | — | Operational |
| `expected_durations_json` | `TEXT` | No | — | Operational |
| `working_day_rule` | `VARCHAR(40)` | Yes | — | Operational |
| `priority_categories_json` | `TEXT` | No | — | Operational |
| `authorized_exceptions_json` | `TEXT` | No | — | Operational |
| `stage_digitization_json` | `TEXT` | No | — | Operational |
| `source_reference` | `VARCHAR(255)` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `import_id` | `INTEGER` | Yes | FK -> `dataset_imports.import_id` | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_workflow_definitions_workflow_code` (workflow_code), `ix_workflow_definitions_workflow_id` (workflow_id)


### `workflow_recommendations` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `wf_rec_id` | `INTEGER` | No | PK | Operational |
| `calc_run_id` | `INTEGER` | Yes | FK -> `workflow_calculation_runs.calc_run_id` | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `period_label` | `VARCHAR(40)` | No | — | Operational |
| `service_name` | `VARCHAR(150)` | No | — | Operational |
| `stage_id` | `VARCHAR(100)` | No | — | Operational |
| `office_scope` | `VARCHAR(150)` | No | — | Operational |
| `recommendation_type` | `VARCHAR(80)` | No | — | Operational |
| `finding_summary` | `TEXT` | No | — | Operational |
| `measured_evidence` | `TEXT` | No | — | Operational |
| `expected_objective` | `TEXT` | No | — | Operational |
| `implementation_dependencies` | `TEXT` | No | — | Operational |
| `legal_considerations` | `TEXT` | No | — | Operational |
| `data_limitations` | `TEXT` | No | — | Operational |
| `priority` | `VARCHAR(30)` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_workflow_recommendations_period_label` (period_label), `ix_workflow_recommendations_wf_rec_id` (wf_rec_id), `ix_workflow_recommendations_source_classification` (source_classification)


### `workflow_stage_baselines` (Platform Support)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `baseline_id` | `INTEGER` | No | PK | Operational |
| `calc_run_id` | `INTEGER` | Yes | FK -> `workflow_calculation_runs.calc_run_id` | Operational |
| `service_name` | `VARCHAR(150)` | No | — | Operational |
| `workflow_code` | `VARCHAR(80)` | No | — | Operational |
| `workflow_version` | `VARCHAR(40)` | Yes | — | Operational |
| `stage_id` | `VARCHAR(100)` | No | — | Operational |
| `office_type` | `VARCHAR(80)` | No | — | Operational |
| `period_label` | `VARCHAR(40)` | No | — | Operational |
| `priority_category` | `VARCHAR(40)` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | No | — | Operational |
| `observation_type` | `VARCHAR(30)` | Yes | — | Operational |
| `sample_size` | `INTEGER` | Yes | — | Operational |
| `mean_days` | `FLOAT` | Yes | — | Operational |
| `median_days` | `FLOAT` | Yes | — | Operational |
| `min_days` | `FLOAT` | Yes | — | Operational |
| `max_days` | `FLOAT` | Yes | — | Operational |
| `std_days` | `FLOAT` | Yes | — | Operational |
| `p75_days` | `FLOAT` | Yes | — | Operational |
| `p90_days` | `FLOAT` | Yes | — | Operational |
| `p95_days` | `FLOAT` | Yes | — | Operational |
| `iqr_days` | `FLOAT` | Yes | — | Operational |
| `mad_days` | `FLOAT` | Yes | — | Operational |
| `is_insufficient_sample` | `BOOLEAN` | Yes | — | Operational |
| `pending_count` | `INTEGER` | Yes | — | Operational |
| `throughput_count` | `INTEGER` | Yes | — | Operational |
| `wip_count` | `INTEGER` | Yes | — | Operational |
| `calculated_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_workflow_stage_baselines_stage_id` (stage_id), `ix_workflow_stage_baselines_service_name` (service_name), `ix_workflow_stage_baselines_source_classification` (source_classification), `ix_workflow_stage_baselines_period_label` (period_label), `ix_workflow_stage_baselines_baseline_id` (baseline_id)


### `complaint_classifications` (Module B — Transparency Index & ML)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `classification_id` | `INTEGER` | No | PK | Operational |
| `grievance_ref_pseudo` | `VARCHAR(100)` | No | — | Operational |
| `grievance_id` | `INTEGER` | Yes | FK -> `grievances.grievance_id` | Operational |
| `predicted_category` | `VARCHAR(120)` | No | — | Operational |
| `secondary_tags_json` | `TEXT` | Yes | — | Operational |
| `alternative_categories_json` | `TEXT` | Yes | — | Operational |
| `confidence_score` | `FLOAT` | Yes | — | Operational |
| `model_version` | `VARCHAR(60)` | Yes | — | Operational |
| `review_status` | `VARCHAR(40)` | Yes | — | Operational |
| `language` | `VARCHAR(20)` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `period_label` | `VARCHAR(40)` | Yes | — | Operational |
| `human_corrected_category` | `VARCHAR(120)` | Yes | — | Operational |
| `reviewed_by` | `INTEGER` | Yes | FK -> `users.id` | Operational |
| `reviewed_at` | `DATETIME` | Yes | — | Operational |
| `review_notes` | `TEXT` | Yes | — | Operational |
| `classified_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_complaint_classifications_period_label` (period_label), `ix_complaint_classifications_classification_id` (classification_id), `ix_complaint_classifications_source_classification` (source_classification), `ix_complaint_classifications_grievance_ref_pseudo` (grievance_ref_pseudo)


### `workflow_events` (Module C — Workflow & Process Mining)

| Column | Type | Nullable | PK / FK | Sensitivity |
|---|---|---|---|---|
| `event_id` | `INTEGER` | No | PK | Operational |
| `event_uid` | `VARCHAR(100)` | Yes | — | Operational |
| `file_ref_pseudo` | `VARCHAR(100)` | No | — | Operational |
| `application_ref_pseudo` | `VARCHAR(100)` | Yes | — | Operational |
| `department` | `VARCHAR(150)` | Yes | — | Operational |
| `service_name` | `VARCHAR(150)` | Yes | — | Operational |
| `workflow_id` | `INTEGER` | Yes | FK -> `workflow_definitions.workflow_id` | Operational |
| `workflow_code` | `VARCHAR(80)` | No | — | Operational |
| `workflow_version` | `VARCHAR(40)` | Yes | — | Operational |
| `stage_id` | `VARCHAR(100)` | No | — | Operational |
| `stage_name` | `VARCHAR(150)` | Yes | — | Operational |
| `stage_order` | `INTEGER` | Yes | — | Operational |
| `stage_occurrence` | `INTEGER` | Yes | — | Operational |
| `event_type` | `VARCHAR(50)` | Yes | — | Operational |
| `event_timestamp` | `VARCHAR(40)` | No | — | Operational |
| `entry_timestamp` | `VARCHAR(40)` | No | — | Operational |
| `assignment_timestamp` | `VARCHAR(40)` | Yes | — | Operational |
| `work_start_timestamp` | `VARCHAR(40)` | Yes | — | Operational |
| `completion_timestamp` | `VARCHAR(40)` | Yes | — | Operational |
| `exit_timestamp` | `VARCHAR(40)` | Yes | — | Operational |
| `officer_role` | `VARCHAR(120)` | Yes | — | Operational |
| `transfer_to_desk` | `VARCHAR(120)` | Yes | — | Operational |
| `rework_reason` | `VARCHAR(255)` | Yes | — | Operational |
| `hold_reason` | `VARCHAR(255)` | Yes | — | Operational |
| `hold_type` | `VARCHAR(60)` | Yes | — | Operational |
| `exception_ref` | `VARCHAR(120)` | Yes | — | Operational |
| `priority_category` | `VARCHAR(40)` | Yes | — | Operational |
| `office_id` | `INTEGER` | Yes | FK -> `offices.office_id` | Operational |
| `office_code` | `VARCHAR(50)` | Yes | — | Operational |
| `source_classification` | `VARCHAR(60)` | Yes | — | Operational |
| `import_id` | `INTEGER` | Yes | FK -> `dataset_imports.import_id` | Operational |
| `event_provenance` | `VARCHAR(80)` | Yes | — | Operational |
| `created_at` | `DATETIME` | Yes | — | Operational |

*Indexes:* `ix_workflow_events_application_ref_pseudo` (application_ref_pseudo), `ix_workflow_events_file_ref_pseudo` (file_ref_pseudo), `ix_workflow_events_event_uid` (event_uid), `ix_workflow_events_event_id` (event_id), `ix_workflow_events_workflow_code` (workflow_code)

