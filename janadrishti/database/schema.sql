-- Janadrishti: GenAI for Governance Transparency in Karnataka
-- Database Schema Design for MySQL / MariaDB (v3.0)

CREATE DATABASE IF NOT EXISTS janadrishti_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE janadrishti_db;

-- 1. Users Table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    role VARCHAR(30) DEFAULT 'CITIZEN',
    file_analytics_authorized BOOLEAN DEFAULT FALSE,
    language_preference VARCHAR(10) DEFAULT 'en',
    token_valid_after_ts DOUBLE DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 2. Services Table (Sakala Database)
CREATE TABLE IF NOT EXISTS services (
    service_id INT AUTO_INCREMENT PRIMARY KEY,
    service_name VARCHAR(255) NOT NULL,
    department VARCHAR(100) NOT NULL,
    sakala_deadline_days INT NOT NULL,
    description TEXT
);

-- 3. Grievances Table
CREATE TABLE IF NOT EXISTS grievances (
    grievance_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    service_id INT DEFAULT NULL,
    subject VARCHAR(255) DEFAULT NULL,
    complaint_category VARCHAR(100) DEFAULT NULL,
    department VARCHAR(150) DEFAULT NULL,
    recipient_authority VARCHAR(200) DEFAULT NULL,
    document_language VARCHAR(60) DEFAULT 'English',
    application_number VARCHAR(100) DEFAULT NULL,
    grievance_text TEXT NOT NULL,
    generated_complaint TEXT,
    status VARCHAR(50) DEFAULT 'Draft',
    acknowledgment_number VARCHAR(100) DEFAULT NULL,
    submitted_at VARCHAR(30) DEFAULT NULL,
    escalation_info TEXT DEFAULT NULL,
    is_anonymized_consented BOOLEAN DEFAULT FALSE,
    source_classification VARCHAR(60) DEFAULT 'CONSENTED_CITIZEN_DATA',
    import_id INT DEFAULT NULL,
    office_id INT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (service_id) REFERENCES services(service_id) ON DELETE SET NULL
);

-- 4. RTI Requests Table
CREATE TABLE IF NOT EXISTS rti_requests (
    rti_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    applicant_name VARCHAR(150) DEFAULT NULL,
    public_authority VARCHAR(200) DEFAULT NULL,
    pio_details VARCHAR(255) DEFAULT NULL,
    subject VARCHAR(255) DEFAULT NULL,
    information_items_json TEXT DEFAULT NULL,
    time_period VARCHAR(150) DEFAULT NULL,
    file_reference_number VARCHAR(100) DEFAULT NULL,
    delivery_mode VARCHAR(80) DEFAULT 'Electronic / Portal & Email',
    document_language VARCHAR(60) DEFAULT 'English',
    generated_rti TEXT NOT NULL,
    department VARCHAR(100) NOT NULL,
    status VARCHAR(50) DEFAULT 'Draft',
    acknowledgment_number VARCHAR(100) DEFAULT NULL,
    submitted_at VARCHAR(30) DEFAULT NULL,
    response_deadline VARCHAR(30) DEFAULT NULL,
    response_received TEXT DEFAULT NULL,
    appeal_info TEXT DEFAULT NULL,
    source_classification VARCHAR(60) DEFAULT 'CONSENTED_CITIZEN_DATA',
    import_id INT DEFAULT NULL,
    office_id INT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- 5. Transparency Index Table
CREATE TABLE IF NOT EXISTS transparency_index (
    index_id INT AUTO_INCREMENT PRIMARY KEY,
    office_name VARCHAR(150) NOT NULL,
    service_name VARCHAR(150) NOT NULL,
    breach_rate DOUBLE DEFAULT 0.0,
    complaint_density DOUBLE DEFAULT 0.0,
    digitization_gap DOUBLE DEFAULT 0.0,
    risk_score DOUBLE DEFAULT 0.0
);

-- 6. Audit Logs Table
CREATE TABLE IF NOT EXISTS audit_logs (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    action VARCHAR(100) NOT NULL,
    user_id INT DEFAULT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- 7. Verified Government Website Registry Table
CREATE TABLE IF NOT EXISTS government_websites (
    id INT AUTO_INCREMENT PRIMARY KEY,
    slug VARCHAR(100) NOT NULL UNIQUE,
    website_name VARCHAR(200) NOT NULL,
    verified_url VARCHAR(500) NOT NULL,
    alternative_names TEXT,
    kannada_names TEXT,
    search_keywords TEXT,
    department VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    available_services TEXT,
    verification_date VARCHAR(30) NOT NULL,
    verification_status VARCHAR(50) DEFAULT 'VERIFIED_ACTIVE',
    source VARCHAR(300) NOT NULL,
    is_official BOOLEAN DEFAULT TRUE,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- 8. Conversational Memory Tables
CREATE TABLE IF NOT EXISTS conversations (
    conversation_id VARCHAR(64) PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(255) NOT NULL DEFAULT 'New Conversation',
    language VARCHAR(20) DEFAULT 'en',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS conversation_messages (
    message_id INT AUTO_INCREMENT PRIMARY KEY,
    conversation_id VARCHAR(64) NOT NULL,
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    intent VARCHAR(64) DEFAULT NULL,
    language VARCHAR(20) DEFAULT 'en',
    sources_json TEXT,
    actions_json TEXT,
    followups_json TEXT,
    metadata_json TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
);

-- 9. Authorized File-Movement Analytics Table (Module C)
CREATE TABLE IF NOT EXISTS file_analytics_records (
    record_id INT AUTO_INCREMENT PRIMARY KEY,
    application_number VARCHAR(64) NOT NULL UNIQUE,
    service_name VARCHAR(150) NOT NULL,
    department VARCHAR(150) NOT NULL,
    district VARCHAR(100) NOT NULL,
    office_name VARCHAR(150) NOT NULL,
    current_stage VARCHAR(64) NOT NULL,
    stage_sequence_json TEXT NOT NULL,
    elapsed_days INT DEFAULT 0,
    sla_days INT DEFAULT 15,
    status VARCHAR(30) DEFAULT 'ON_TIME',
    anomaly_type VARCHAR(100) DEFAULT NULL,
    is_demo_data BOOLEAN DEFAULT TRUE,
    source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    import_id INT DEFAULT NULL,
    office_id INT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 10. Citizen Government Service Application Tracker Table
CREATE TABLE IF NOT EXISTS service_applications (
    application_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    service_id INT DEFAULT NULL,
    application_number VARCHAR(100) NOT NULL,
    gsc_number VARCHAR(100) DEFAULT NULL,
    department VARCHAR(150) NOT NULL,
    service_name VARCHAR(200) NOT NULL,
    submission_date VARCHAR(20) NOT NULL,
    expected_completion_date VARCHAR(20) DEFAULT NULL,
    recorded_status VARCHAR(60) DEFAULT 'Submitted',
    status_verification_source VARCHAR(50) DEFAULT 'CITIZEN_REPORTED',
    official_tracking_url VARCHAR(500) DEFAULT NULL,
    notes TEXT,
    timeline_json TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (service_id) REFERENCES services(service_id) ON DELETE SET NULL
);

-- 11. Module B Transparency Indicators Table
CREATE TABLE IF NOT EXISTS transparency_indicators (
    indicator_id INT AUTO_INCREMENT PRIMARY KEY,
    department VARCHAR(150) NOT NULL,
    district VARCHAR(100) NOT NULL,
    office_name VARCHAR(150) NOT NULL,
    service_name VARCHAR(150) NOT NULL,
    period_label VARCHAR(40) NOT NULL DEFAULT '2026-Q4',
    breach_rate_score DOUBLE DEFAULT NULL,
    complaint_density_score DOUBLE DEFAULT NULL,
    rti_pattern_score DOUBLE DEFAULT NULL,
    digitization_gap_score DOUBLE DEFAULT NULL,
    processing_variance_score DOUBLE DEFAULT NULL,
    sample_size INT DEFAULT 0,
    is_demo_data BOOLEAN DEFAULT TRUE,
    source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    import_id INT DEFAULT NULL,
    office_id INT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 12. Module B Calculated Transparency-Risk Scores Table
CREATE TABLE IF NOT EXISTS transparency_scores (
    score_id INT AUTO_INCREMENT PRIMARY KEY,
    scope_type VARCHAR(40) NOT NULL,
    scope_name VARCHAR(150) NOT NULL,
    period_label VARCHAR(40) NOT NULL,
    overall_score DOUBLE NOT NULL,
    risk_classification VARCHAR(60) NOT NULL,
    weights_json TEXT NOT NULL,
    indicator_contributions_json TEXT NOT NULL,
    missing_indicators_json TEXT,
    confidence_level VARCHAR(30) DEFAULT 'High',
    is_demo_data BOOLEAN DEFAULT TRUE,
    calculated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 13. Government Departments Registry Table
CREATE TABLE IF NOT EXISTS departments (
    dept_id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL UNIQUE,
    name_kn VARCHAR(180) DEFAULT NULL,
    head_designation VARCHAR(150) DEFAULT NULL,
    official_portal_url VARCHAR(500) DEFAULT NULL,
    description TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 14. Language & Translation Pack Settings Table
CREATE TABLE IF NOT EXISTS translation_settings (
    lang_code VARCHAR(16) PRIMARY KEY,
    enabled BOOLEAN DEFAULT TRUE,
    custom_overrides_json TEXT,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- 15. Admin Data Source Registry Table
CREATE TABLE IF NOT EXISTS data_sources (
    source_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL UNIQUE,
    source_type VARCHAR(60) NOT NULL,
    department VARCHAR(150) DEFAULT NULL,
    url_or_path VARCHAR(500) DEFAULT NULL,
    verification_status VARCHAR(60) DEFAULT 'VERIFIED',
    is_active BOOLEAN DEFAULT TRUE,
    record_count INT DEFAULT 0,
    description TEXT,
    last_synced_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 16. JWT Revoked Tokens Table
CREATE TABLE IF NOT EXISTS revoked_tokens (
    jti VARCHAR(64) PRIMARY KEY,
    user_id INT DEFAULT NULL,
    revoked_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    expires_at DATETIME DEFAULT NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 17. Government Offices Registry Table (Phase 2)
CREATE TABLE IF NOT EXISTS offices (
    office_id INT AUTO_INCREMENT PRIMARY KEY,
    office_code VARCHAR(50) NOT NULL UNIQUE,
    office_name VARCHAR(200) NOT NULL,
    department_id INT DEFAULT NULL,
    department_name VARCHAR(150) NOT NULL,
    district VARCHAR(100) NOT NULL,
    jurisdiction VARCHAR(150) DEFAULT NULL,
    office_type VARCHAR(80) DEFAULT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_offices_district (district),
    FOREIGN KEY (department_id) REFERENCES departments(dept_id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 18. Dataset Imports Audit & Staging Table (Phase 2)
CREATE TABLE IF NOT EXISTS dataset_imports (
    import_id INT AUTO_INCREMENT PRIMARY KEY,
    import_uuid VARCHAR(64) NOT NULL UNIQUE,
    dataset_category VARCHAR(80) NOT NULL,
    source_classification VARCHAR(60) NOT NULL,
    dataset_name VARCHAR(200) NOT NULL,
    source_reference VARCHAR(300) DEFAULT NULL,
    authorization_note TEXT,
    file_name VARCHAR(200) NOT NULL,
    file_format VARCHAR(20) NOT NULL,
    file_sha256 VARCHAR(64) NOT NULL,
    dataset_version VARCHAR(40) DEFAULT 'v1.0',
    uploaded_by INT DEFAULT NULL,
    validation_status VARCHAR(40) DEFAULT 'VALIDATED',
    total_rows INT DEFAULT 0,
    accepted_count INT DEFAULT 0,
    rejected_count INT DEFAULT 0,
    duplicate_count INT DEFAULT 0,
    pii_redacted_count INT DEFAULT 0,
    import_status VARCHAR(40) DEFAULT 'PREVIEW_READY',
    preview_payload_json MEDIUMTEXT,
    rejected_rows_json MEDIUMTEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    committed_at DATETIME DEFAULT NULL,
    INDEX idx_dataset_imports_category (dataset_category),
    FOREIGN KEY (uploaded_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 19. Service Transactions Table (Phase 2 — Module B raw foundation)
CREATE TABLE IF NOT EXISTS service_transactions (
    transaction_id INT AUTO_INCREMENT PRIMARY KEY,
    application_ref_pseudo VARCHAR(100) NOT NULL UNIQUE,
    service_id INT DEFAULT NULL,
    service_code VARCHAR(60) DEFAULT NULL,
    office_id INT DEFAULT NULL,
    office_code VARCHAR(50) DEFAULT NULL,
    application_date VARCHAR(20) NOT NULL,
    applicable_deadline_days INT DEFAULT NULL,
    expected_completion_date VARCHAR(20) DEFAULT NULL,
    completion_date VARCHAR(20) DEFAULT NULL,
    application_status VARCHAR(50) NOT NULL,
    processing_duration_days INT DEFAULT NULL,
    sla_breached BOOLEAN DEFAULT NULL,
    verified_rule_ref VARCHAR(120) DEFAULT NULL,
    source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    import_id INT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_st_service_code (service_code),
    INDEX idx_st_office_code (office_code),
    FOREIGN KEY (service_id) REFERENCES services(service_id) ON DELETE SET NULL,
    FOREIGN KEY (office_id) REFERENCES offices(office_id) ON DELETE SET NULL,
    FOREIGN KEY (import_id) REFERENCES dataset_imports(import_id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 20. Approved Workflow Definitions Table (Phase 2 — Module C preparation)
CREATE TABLE IF NOT EXISTS workflow_definitions (
    workflow_id INT AUTO_INCREMENT PRIMARY KEY,
    workflow_code VARCHAR(80) NOT NULL UNIQUE,
    service_id INT DEFAULT NULL,
    service_name VARCHAR(200) NOT NULL,
    workflow_version VARCHAR(40) DEFAULT '1.0',
    effective_date VARCHAR(20) NOT NULL,
    mandatory_stages_json TEXT NOT NULL,
    optional_stages_json TEXT NOT NULL,
    permitted_transitions_json TEXT NOT NULL,
    expected_durations_json TEXT NOT NULL,
    authorized_exceptions_json TEXT NOT NULL,
    source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    import_id INT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (service_id) REFERENCES services(service_id) ON DELETE SET NULL,
    FOREIGN KEY (import_id) REFERENCES dataset_imports(import_id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 21. Timestamped Workflow Events Table (Phase 2 — Module C preparation)
CREATE TABLE IF NOT EXISTS workflow_events (
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    file_ref_pseudo VARCHAR(100) NOT NULL,
    workflow_id INT DEFAULT NULL,
    workflow_code VARCHAR(80) NOT NULL,
    stage_id VARCHAR(100) NOT NULL,
    stage_order INT DEFAULT NULL,
    event_timestamp VARCHAR(40) NOT NULL,
    entry_timestamp VARCHAR(40) NOT NULL,
    exit_timestamp VARCHAR(40) DEFAULT NULL,
    officer_role VARCHAR(120) DEFAULT NULL,
    exception_ref VARCHAR(120) DEFAULT NULL,
    office_id INT DEFAULT NULL,
    office_code VARCHAR(50) DEFAULT NULL,
    source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    import_id INT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_we_file_ref (file_ref_pseudo),
    INDEX idx_we_workflow_code (workflow_code),
    FOREIGN KEY (workflow_id) REFERENCES workflow_definitions(workflow_id) ON DELETE SET NULL,
    FOREIGN KEY (office_id) REFERENCES offices(office_id) ON DELETE SET NULL,
    FOREIGN KEY (import_id) REFERENCES dataset_imports(import_id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 22. Complaint Classifications Table (Phase 2 — Phase 6 ML preparation)
CREATE TABLE IF NOT EXISTS complaint_classifications (
    classification_id INT AUTO_INCREMENT PRIMARY KEY,
    grievance_ref_pseudo VARCHAR(100) NOT NULL,
    grievance_id INT DEFAULT NULL,
    predicted_category VARCHAR(120) NOT NULL,
    confidence_score DOUBLE DEFAULT NULL,
    model_version VARCHAR(60) DEFAULT 'pending_phase6',
    review_status VARCHAR(40) DEFAULT 'PENDING_REVIEW',
    classified_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_cc_grievance_ref (grievance_ref_pseudo),
    FOREIGN KEY (grievance_id) REFERENCES grievances(grievance_id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 23. Complaint Clusters Table (Phase 2 — Phase 6 ML preparation)
CREATE TABLE IF NOT EXISTS complaint_clusters (
    cluster_id INT AUTO_INCREMENT PRIMARY KEY,
    cluster_code VARCHAR(80) NOT NULL UNIQUE,
    cluster_summary TEXT NOT NULL,
    grievance_refs_json TEXT NOT NULL,
    member_count INT DEFAULT 0,
    clustering_algorithm VARCHAR(80) NOT NULL,
    model_version VARCHAR(60) DEFAULT 'pending_phase6',
    evaluation_metadata_json TEXT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 24. Citizen Consent Records Table (Phase 2 — DPDP consent ledger)
CREATE TABLE IF NOT EXISTS consent_records (
    consent_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    purpose VARCHAR(120) NOT NULL,
    consent_version VARCHAR(30) DEFAULT 'v1.0',
    granted BOOLEAN DEFAULT TRUE,
    processing_permissions_json TEXT,
    granted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    withdrawn_at DATETIME DEFAULT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_consent_user (user_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 25. Verified Knowledge Documents Table (Phase 2 & Phase 3 Verified RAG)
CREATE TABLE IF NOT EXISTS knowledge_documents (
    doc_id INT AUTO_INCREMENT PRIMARY KEY,
    doc_code VARCHAR(80) NOT NULL UNIQUE,
    title VARCHAR(255) NOT NULL,
    issuing_authority VARCHAR(200) NOT NULL,
    official_source_url VARCHAR(500) DEFAULT NULL,
    document_category VARCHAR(80) DEFAULT 'sakala_rule',
    department VARCHAR(150) DEFAULT NULL,
    service_name VARCHAR(180) DEFAULT NULL,
    document_version VARCHAR(40) DEFAULT '1.0',
    publication_date VARCHAR(20) DEFAULT NULL,
    effective_date VARCHAR(20) DEFAULT NULL,
    expiry_or_superseded_date VARCHAR(20) DEFAULT NULL,
    superseded_by_doc_id INT DEFAULT NULL,
    verification_status VARCHAR(50) DEFAULT 'PENDING_VERIFICATION',
    document_hash VARCHAR(64) NOT NULL,
    language VARCHAR(30) DEFAULT 'en',
    uploaded_by INT DEFAULT NULL,
    source_classification VARCHAR(60) DEFAULT 'VERIFIED_PUBLIC_GOVERNMENT',
    ocr_used BOOLEAN DEFAULT FALSE,
    ocr_quality_status VARCHAR(60) DEFAULT 'NOT_NEEDED',
    ingestion_error TEXT DEFAULT NULL,
    chunk_count INT DEFAULT 0,
    embedding_model VARCHAR(80) DEFAULT NULL,
    embedding_status VARCHAR(40) DEFAULT 'PENDING',
    ingested_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_kd_status (verification_status),
    INDEX idx_kd_hash (document_hash),
    FOREIGN KEY (uploaded_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 26. Searchable Knowledge Chunks Table (Phase 2 & Phase 3 Hybrid RAG)
CREATE TABLE IF NOT EXISTS knowledge_chunks (
    chunk_id INT AUTO_INCREMENT PRIMARY KEY,
    doc_id INT NOT NULL,
    chunk_index INT NOT NULL,
    section_identifier VARCHAR(180) DEFAULT NULL,
    page_reference VARCHAR(40) DEFAULT NULL,
    language VARCHAR(30) DEFAULT 'en',
    department VARCHAR(150) DEFAULT NULL,
    service_name VARCHAR(180) DEFAULT NULL,
    document_category VARCHAR(80) DEFAULT NULL,
    verification_status VARCHAR(50) DEFAULT 'PENDING_VERIFICATION',
    effective_date VARCHAR(20) DEFAULT NULL,
    token_count INT DEFAULT 0,
    chunk_text MEDIUMTEXT NOT NULL,
    embedding_json LONGTEXT DEFAULT NULL,
    embedding_model VARCHAR(80) DEFAULT NULL,
    embedding_dim INT DEFAULT 0,
    chunk_hash VARCHAR(64) DEFAULT NULL,
    retrieval_metadata_json TEXT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_kc_doc_id (doc_id),
    INDEX idx_kc_status (verification_status),
    FOREIGN KEY (doc_id) REFERENCES knowledge_documents(doc_id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 27. Verified Government Holiday Calendar Table (Phase 4)
CREATE TABLE IF NOT EXISTS holiday_calendars (
    holiday_id INT AUTO_INCREMENT PRIMARY KEY,
    holiday_date VARCHAR(20) NOT NULL,
    holiday_name VARCHAR(200) NOT NULL,
    applicable_year INT NOT NULL,
    state_or_region VARCHAR(120) NOT NULL DEFAULT 'Karnataka',
    holiday_classification VARCHAR(60) DEFAULT 'PUBLIC_GAZETTED',
    official_notification_ref VARCHAR(200) DEFAULT NULL,
    verification_status VARCHAR(50) DEFAULT 'PENDING_VERIFICATION',
    effective_date VARCHAR(20) DEFAULT NULL,
    source_doc_id INT DEFAULT NULL,
    source_title VARCHAR(255) DEFAULT NULL,
    last_verified_date VARCHAR(20) DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_hc_date (holiday_date),
    INDEX idx_hc_year (applicable_year),
    INDEX idx_hc_status (verification_status),
    FOREIGN KEY (source_doc_id) REFERENCES knowledge_documents(doc_id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 28. Citizen Reminders & Follow-up Notifications Table (Phase 4)
CREATE TABLE IF NOT EXISTS citizen_reminders (
    reminder_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    reminder_type VARCHAR(60) NOT NULL,
    related_entity_type VARCHAR(40) DEFAULT NULL,
    related_entity_id INT DEFAULT NULL,
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    due_date VARCHAR(20) DEFAULT NULL,
    is_statutory_deadline BOOLEAN DEFAULT FALSE,
    is_dismissed BOOLEAN DEFAULT FALSE,
    is_completed BOOLEAN DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    dismissed_at DATETIME DEFAULT NULL,
    INDEX idx_cr_user (user_id),
    INDEX idx_cr_due (due_date),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 29. Versioned Transparency Scoring & Normalization Configurations (Phase 5)
CREATE TABLE IF NOT EXISTS transparency_scoring_configs (
    config_id INT AUTO_INCREMENT PRIMARY KEY,
    config_version VARCHAR(40) NOT NULL UNIQUE,
    weights_json TEXT NOT NULL,
    normalization_profile_json TEXT NOT NULL,
    risk_thresholds_json TEXT NOT NULL,
    min_evidence_coverage_pct DOUBLE DEFAULT 55.0,
    min_sample_size INT DEFAULT 30,
    partial_digital_weight DOUBLE DEFAULT 0.5,
    is_active BOOLEAN DEFAULT TRUE,
    config_note TEXT DEFAULT NULL,
    created_by INT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_tsc_active (is_active),
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 30. Transparency Calculation Runs Audit History (Phase 5)
CREATE TABLE IF NOT EXISTS transparency_calculation_runs (
    run_id INT AUTO_INCREMENT PRIMARY KEY,
    run_uuid VARCHAR(64) NOT NULL UNIQUE,
    input_signature VARCHAR(64) NOT NULL,
    trigger_source VARCHAR(80) NOT NULL,
    period_label VARCHAR(40) NOT NULL,
    source_classification VARCHAR(60) NOT NULL DEFAULT 'SYNTHETIC_DEMONSTRATION',
    config_version VARCHAR(40) NOT NULL DEFAULT 'v1.0-default',
    status VARCHAR(40) DEFAULT 'COMPLETED',
    records_evaluated INT DEFAULT 0,
    groups_computed INT DEFAULT 0,
    error_message TEXT DEFAULT NULL,
    triggered_by INT DEFAULT NULL,
    started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    completed_at DATETIME DEFAULT NULL,
    INDEX idx_tcr_sig (input_signature),
    INDEX idx_tcr_period (period_label),
    FOREIGN KEY (triggered_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 31. Evidence-Backed Transparency Upgrade Recommendations (Phase 5)
CREATE TABLE IF NOT EXISTS transparency_recommendations (
    rec_id INT AUTO_INCREMENT PRIMARY KEY,
    run_id INT DEFAULT NULL,
    office_name VARCHAR(150) NOT NULL,
    service_name VARCHAR(150) NOT NULL,
    department VARCHAR(150) NOT NULL,
    district VARCHAR(100) NOT NULL,
    period_label VARCHAR(40) NOT NULL,
    source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    title VARCHAR(220) NOT NULL,
    supporting_indicator VARCHAR(80) NOT NULL,
    supporting_evidence TEXT NOT NULL,
    priority VARCHAR(30) NOT NULL,
    expected_objective TEXT NOT NULL,
    data_limitations TEXT NOT NULL,
    cost_comparison_note TEXT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_trec_period (period_label),
    FOREIGN KEY (run_id) REFERENCES transparency_calculation_runs(run_id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 32. Trusted ML Model Registry (Phase 6)
CREATE TABLE IF NOT EXISTS ml_model_registry (
    model_id INT AUTO_INCREMENT PRIMARY KEY,
    model_code VARCHAR(80) NOT NULL UNIQUE,
    model_purpose VARCHAR(60) NOT NULL,
    algorithm VARCHAR(80) NOT NULL,
    model_version VARCHAR(60) NOT NULL,
    training_dataset_version VARCHAR(80) NOT NULL,
    source_classification VARCHAR(60) NOT NULL DEFAULT 'SYNTHETIC_DEMONSTRATION',
    feature_config_json TEXT,
    training_params_json TEXT,
    evaluation_metrics_json TEXT,
    confusion_matrix_json TEXT,
    artifact_path VARCHAR(255) DEFAULT NULL,
    artifact_sha256 VARCHAR(64) DEFAULT NULL,
    is_active BOOLEAN DEFAULT FALSE,
    review_status VARCHAR(40) DEFAULT 'STAGED',
    consent_policy_note TEXT,
    trained_by INT DEFAULT NULL,
    trained_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_mlr_purpose (model_purpose),
    INDEX idx_mlr_active (is_active),
    FOREIGN KEY (trained_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 33. ML Training & Inference Execution Runs (Phase 6)
CREATE TABLE IF NOT EXISTS ml_execution_runs (
    ml_run_id INT AUTO_INCREMENT PRIMARY KEY,
    run_uuid VARCHAR(64) NOT NULL UNIQUE,
    input_signature VARCHAR(64) NOT NULL,
    model_purpose VARCHAR(60) NOT NULL,
    source_classification VARCHAR(60) NOT NULL DEFAULT 'SYNTHETIC_DEMONSTRATION',
    period_label VARCHAR(40) DEFAULT NULL,
    status VARCHAR(40) DEFAULT 'COMPLETED',
    records_evaluated INT DEFAULT 0,
    summary_json TEXT,
    error_message TEXT DEFAULT NULL,
    triggered_by INT DEFAULT NULL,
    started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    completed_at DATETIME DEFAULT NULL,
    INDEX idx_mer_sig (input_signature),
    INDEX idx_mer_purpose (model_purpose),
    FOREIGN KEY (triggered_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 34. Unsupervised & Statistical Administrative Anomalies (Phase 6)
CREATE TABLE IF NOT EXISTS administrative_anomalies (
    anomaly_id INT AUTO_INCREMENT PRIMARY KEY,
    run_uuid VARCHAR(64) DEFAULT NULL,
    anomaly_type VARCHAR(80) NOT NULL,
    detection_method VARCHAR(60) NOT NULL,
    office_name VARCHAR(150) NOT NULL,
    service_name VARCHAR(150) NOT NULL,
    department VARCHAR(150) NOT NULL,
    district VARCHAR(100) NOT NULL,
    period_label VARCHAR(40) NOT NULL,
    source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    observed_value DOUBLE DEFAULT NULL,
    baseline_value DOUBLE DEFAULT NULL,
    deviation_magnitude DOUBLE DEFAULT NULL,
    anomaly_score DOUBLE DEFAULT NULL,
    sample_size INT DEFAULT 0,
    feature_values_json TEXT,
    explanation_text TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    limitations TEXT NOT NULL,
    review_status VARCHAR(40) DEFAULT 'PENDING_REVIEW',
    model_version VARCHAR(60) DEFAULT 'v1.0-stat',
    reviewed_by INT DEFAULT NULL,
    reviewed_at DATETIME DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_aa_period (period_label),
    INDEX idx_aa_type (anomaly_type),
    FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 35. Phase 7 Workflow Calculation Runs
CREATE TABLE IF NOT EXISTS workflow_calculation_runs (
    calc_run_id INT AUTO_INCREMENT PRIMARY KEY,
    run_uuid VARCHAR(64) NOT NULL UNIQUE,
    input_signature VARCHAR(64) NOT NULL,
    source_classification VARCHAR(60) NOT NULL DEFAULT 'SYNTHETIC_DEMONSTRATION',
    period_label VARCHAR(40) DEFAULT NULL,
    status VARCHAR(40) DEFAULT 'COMPLETED',
    files_reconstructed INT DEFAULT 0,
    events_processed INT DEFAULT 0,
    events_excluded_invalid INT DEFAULT 0,
    summary_json TEXT,
    triggered_by INT DEFAULT NULL,
    started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    completed_at DATETIME DEFAULT NULL,
    INDEX idx_wcr_sig (input_signature),
    INDEX idx_wcr_src (source_classification),
    FOREIGN KEY (triggered_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 36. Phase 7 Reconstructed File Journeys
CREATE TABLE IF NOT EXISTS reconstructed_file_journeys (
    journey_id INT AUTO_INCREMENT PRIMARY KEY,
    calc_run_id INT DEFAULT NULL,
    file_ref_pseudo VARCHAR(100) NOT NULL,
    workflow_code VARCHAR(80) NOT NULL,
    workflow_version VARCHAR(40) DEFAULT '1.0',
    service_name VARCHAR(150) NOT NULL,
    office_code VARCHAR(50) DEFAULT NULL,
    office_name VARCHAR(150) NOT NULL,
    department VARCHAR(150) NOT NULL,
    district VARCHAR(100) NOT NULL,
    period_label VARCHAR(40) NOT NULL,
    source_classification VARCHAR(60) NOT NULL DEFAULT 'SYNTHETIC_DEMONSTRATION',
    priority_category VARCHAR(40) DEFAULT 'NORMAL',
    completion_status VARCHAR(40) NOT NULL,
    conformance_status VARCHAR(40) NOT NULL,
    total_elapsed_days DOUBLE DEFAULT 0.0,
    active_processing_days DOUBLE DEFAULT NULL,
    queue_wait_days DOUBLE DEFAULT NULL,
    hold_days DOUBLE DEFAULT 0.0,
    rework_count INT DEFAULT 0,
    transfer_count INT DEFAULT 0,
    stage_occurrences_json TEXT,
    conformance_findings_json TEXT,
    data_quality_notes TEXT DEFAULT NULL,
    calculated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_rfj_file (file_ref_pseudo),
    INDEX idx_rfj_wf (workflow_code),
    INDEX idx_rfj_period (period_label),
    INDEX idx_rfj_conf (conformance_status),
    FOREIGN KEY (calc_run_id) REFERENCES workflow_calculation_runs(calc_run_id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 37. Phase 7 Workflow Stage Baselines
CREATE TABLE IF NOT EXISTS workflow_stage_baselines (
    baseline_id INT AUTO_INCREMENT PRIMARY KEY,
    calc_run_id INT DEFAULT NULL,
    service_name VARCHAR(150) NOT NULL,
    workflow_code VARCHAR(80) NOT NULL,
    workflow_version VARCHAR(40) DEFAULT '1.0',
    stage_id VARCHAR(100) NOT NULL,
    office_type VARCHAR(80) NOT NULL DEFAULT 'ALL',
    period_label VARCHAR(40) NOT NULL,
    priority_category VARCHAR(40) DEFAULT 'NORMAL',
    source_classification VARCHAR(60) NOT NULL DEFAULT 'SYNTHETIC_DEMONSTRATION',
    observation_type VARCHAR(30) DEFAULT 'COMPLETED',
    sample_size INT DEFAULT 0,
    mean_days DOUBLE DEFAULT NULL,
    median_days DOUBLE DEFAULT NULL,
    min_days DOUBLE DEFAULT NULL,
    max_days DOUBLE DEFAULT NULL,
    std_days DOUBLE DEFAULT NULL,
    p75_days DOUBLE DEFAULT NULL,
    p90_days DOUBLE DEFAULT NULL,
    p95_days DOUBLE DEFAULT NULL,
    iqr_days DOUBLE DEFAULT NULL,
    mad_days DOUBLE DEFAULT NULL,
    is_insufficient_sample BOOLEAN DEFAULT FALSE,
    pending_count INT DEFAULT 0,
    throughput_count INT DEFAULT 0,
    wip_count INT DEFAULT 0,
    calculated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_wsb_svc (service_name),
    INDEX idx_wsb_stage (stage_id),
    INDEX idx_wsb_period (period_label),
    FOREIGN KEY (calc_run_id) REFERENCES workflow_calculation_runs(calc_run_id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 38. Phase 7 Structured Workflow Recommendations
CREATE TABLE IF NOT EXISTS workflow_recommendations (
    wf_rec_id INT AUTO_INCREMENT PRIMARY KEY,
    calc_run_id INT DEFAULT NULL,
    source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    period_label VARCHAR(40) NOT NULL,
    service_name VARCHAR(150) NOT NULL,
    stage_id VARCHAR(100) NOT NULL,
    office_scope VARCHAR(150) NOT NULL,
    recommendation_type VARCHAR(80) NOT NULL,
    finding_summary TEXT NOT NULL,
    measured_evidence TEXT NOT NULL,
    expected_objective TEXT NOT NULL,
    implementation_dependencies TEXT NOT NULL,
    legal_considerations TEXT NOT NULL,
    data_limitations TEXT NOT NULL,
    priority VARCHAR(30) DEFAULT 'Moderate',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_wrec_period (period_label),
    FOREIGN KEY (calc_run_id) REFERENCES workflow_calculation_runs(calc_run_id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 39. Phase 8 Integrated Cross-Module Assessments
CREATE TABLE IF NOT EXISTS governance_assessments (
    assessment_id INT AUTO_INCREMENT PRIMARY KEY,
    assessment_uuid VARCHAR(64) NOT NULL UNIQUE,
    input_signature VARCHAR(64) NOT NULL,
    office_code VARCHAR(50) DEFAULT NULL,
    office_name VARCHAR(150) NOT NULL,
    service_name VARCHAR(150) NOT NULL,
    department VARCHAR(150) NOT NULL,
    period_label VARCHAR(40) NOT NULL,
    source_classification VARCHAR(60) NOT NULL DEFAULT 'SYNTHETIC_DEMONSTRATION',
    workflow_version VARCHAR(40) DEFAULT NULL,
    authorization_tier VARCHAR(40) NOT NULL DEFAULT 'OVERSIGHT_STANDARD',
    available_modules_json TEXT,
    missing_modules_json TEXT,
    evidence_coverage_pct DOUBLE DEFAULT 0.0,
    compatibility_status VARCHAR(40) DEFAULT 'COMPATIBLE',
    findings_json TEXT,
    correlations_json TEXT,
    prioritized_score DOUBLE DEFAULT 0.0,
    data_quality_warnings_json TEXT,
    computed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ga_sig (input_signature),
    INDEX idx_ga_period (period_label),
    INDEX idx_ga_src (source_classification)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 40. Phase 8 Standardized Evidence Snapshots
CREATE TABLE IF NOT EXISTS governance_evidence_snapshots (
    evidence_id INT AUTO_INCREMENT PRIMARY KEY,
    evidence_uid VARCHAR(64) NOT NULL UNIQUE,
    assessment_id INT DEFAULT NULL,
    originating_module VARCHAR(30) NOT NULL,
    metric_type VARCHAR(80) NOT NULL,
    office_code VARCHAR(50) DEFAULT NULL,
    service_name VARCHAR(150) NOT NULL,
    period_label VARCHAR(40) NOT NULL,
    value_float DOUBLE DEFAULT NULL,
    value_text VARCHAR(200) DEFAULT NULL,
    unit VARCHAR(40) DEFAULT 'ratio',
    sample_size INT DEFAULT 0,
    evidence_coverage_pct DOUBLE DEFAULT 100.0,
    dataset_version VARCHAR(60) DEFAULT 'v1.0',
    source_classification VARCHAR(60) NOT NULL DEFAULT 'SYNTHETIC_DEMONSTRATION',
    calculation_method VARCHAR(120) NOT NULL,
    model_version VARCHAR(60) DEFAULT NULL,
    workflow_version VARCHAR(40) DEFAULT NULL,
    source_reference VARCHAR(255) DEFAULT NULL,
    data_limitations TEXT,
    authorization_scope VARCHAR(60) NOT NULL DEFAULT 'OVERSIGHT_STANDARD',
    calculated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ges_mod (originating_module),
    FOREIGN KEY (assessment_id) REFERENCES governance_assessments(assessment_id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 41. Phase 8 Governance Intervention Tracker
CREATE TABLE IF NOT EXISTS governance_interventions (
    intervention_id INT AUTO_INCREMENT PRIMARY KEY,
    intervention_code VARCHAR(64) NOT NULL UNIQUE,
    recommendation_ref VARCHAR(100) DEFAULT NULL,
    associated_findings TEXT NOT NULL,
    proposed_intervention TEXT NOT NULL,
    affected_office VARCHAR(150) NOT NULL,
    affected_service VARCHAR(150) NOT NULL,
    review_status VARCHAR(40) DEFAULT 'PROPOSED',
    responsible_role VARCHAR(120) NOT NULL,
    target_review_date VARCHAR(20) DEFAULT NULL,
    baseline_period VARCHAR(40) DEFAULT NULL,
    baseline_metrics_json TEXT,
    followup_period VARCHAR(40) DEFAULT NULL,
    followup_metrics_json TEXT,
    review_notes TEXT DEFAULT NULL,
    source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    created_by INT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_gi_status (review_status),
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 42. Phase 8 Authorized Governance Report Metadata
CREATE TABLE IF NOT EXISTS governance_reports (
    report_id INT AUTO_INCREMENT PRIMARY KEY,
    report_uuid VARCHAR(64) NOT NULL UNIQUE,
    report_type VARCHAR(80) NOT NULL,
    title VARCHAR(255) NOT NULL,
    period_label VARCHAR(40) NOT NULL,
    filters_json TEXT,
    source_classification VARCHAR(60) NOT NULL,
    file_format VARCHAR(20) NOT NULL,
    authorization_scope VARCHAR(60) NOT NULL,
    generated_by INT DEFAULT NULL,
    generated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (generated_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- ==============================================================================
-- PHASE 9 — PRIVACY REQUESTS, RETENTION POLICIES & SECURITY INCIDENT READINESS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS privacy_requests (
    request_id INT AUTO_INCREMENT PRIMARY KEY,
    request_uuid VARCHAR(64) NOT NULL UNIQUE,
    user_id INT NOT NULL,
    request_type VARCHAR(40) NOT NULL,
    status VARCHAR(40) DEFAULT 'SUBMITTED',
    details_json LONGTEXT,
    admin_notes TEXT NULL,
    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP NULL,
    INDEX idx_priv_req_user (user_id),
    INDEX idx_priv_req_type (request_type),
    INDEX idx_priv_req_status (status),
    CONSTRAINT fk_priv_req_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS retention_policies (
    policy_id INT AUTO_INCREMENT PRIMARY KEY,
    category_code VARCHAR(60) NOT NULL UNIQUE,
    category_name VARCHAR(150) NOT NULL,
    retention_days INT NOT NULL DEFAULT 90,
    deletion_method VARCHAR(80) NOT NULL DEFAULT 'SOFT_ARCHIVE_OR_PURGE',
    policy_basis TEXT NOT NULL,
    auto_delete_enabled BOOLEAN DEFAULT FALSE,
    last_dry_run_at TIMESTAMP NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS security_incidents (
    incident_id INT AUTO_INCREMENT PRIMARY KEY,
    incident_code VARCHAR(64) NOT NULL UNIQUE,
    severity VARCHAR(20) NOT NULL DEFAULT 'MEDIUM',
    category VARCHAR(80) NOT NULL,
    summary TEXT NOT NULL,
    affected_scope VARCHAR(200) NOT NULL,
    status VARCHAR(40) DEFAULT 'OPEN',
    containment_actions TEXT NULL,
    reported_by INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP NULL,
    INDEX idx_sec_inc_sev (severity),
    INDEX idx_sec_inc_status (status),
    CONSTRAINT fk_sec_inc_reporter FOREIGN KEY (reported_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ==============================================================================
-- AI-POWERED TRANSLATION MANAGEMENT ENHANCEMENT (HISTORY & BULK JOBS)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS translation_bulk_jobs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    job_uuid VARCHAR(64) NOT NULL UNIQUE,
    mode VARCHAR(40) NOT NULL,
    target_languages_json LONGTEXT,
    target_keys_json LONGTEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    total_items INT DEFAULT 0,
    processed_items INT DEFAULT 0,
    generated_items INT DEFAULT 0,
    skipped_approved_items INT DEFAULT 0,
    failed_items INT DEFAULT 0,
    batch_size INT DEFAULT 8,
    overwrite_approved BOOLEAN DEFAULT FALSE,
    cancel_requested BOOLEAN DEFAULT FALSE,
    last_error TEXT NULL,
    summary_json LONGTEXT,
    created_by INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP NULL,
    INDEX idx_tbj_mode (mode),
    INDEX idx_tbj_status (status),
    INDEX idx_tbj_created_by (created_by),
    CONSTRAINT fk_tbj_user FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS translation_revisions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    lang_code VARCHAR(16) NOT NULL,
    translation_key VARCHAR(180) NOT NULL,
    previous_value TEXT NULL,
    updated_value TEXT NOT NULL,
    source VARCHAR(30) NOT NULL DEFAULT 'manual',
    approval_status VARCHAR(30) NOT NULL DEFAULT 'APPROVED',
    quality_issues_json LONGTEXT,
    ai_notes TEXT NULL,
    bulk_job_id INT NULL,
    admin_id INT NULL,
    approved_by INT NULL,
    approved_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_tr_lang (lang_code),
    INDEX idx_tr_key (translation_key),
    INDEX idx_tr_status (approval_status),
    INDEX idx_tr_job (bulk_job_id),
    CONSTRAINT fk_tr_job FOREIGN KEY (bulk_job_id) REFERENCES translation_bulk_jobs(id) ON DELETE SET NULL,
    CONSTRAINT fk_tr_admin FOREIGN KEY (admin_id) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT fk_tr_approver FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
