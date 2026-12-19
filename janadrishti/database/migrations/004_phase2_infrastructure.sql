-- Janadrishti Phase 2 Upgrade Migration (MySQL utf8mb4)
-- Adds 10 Phase 2 tables + revoked_tokens + provenance columns on grievances, rti_requests, transparency_indicators.
-- Safe and idempotent for existing data; rollback-compatible via Alembic or table/column drop script.

USE janadrishti_db;

ALTER DATABASE janadrishti_db CHARACTER SET = utf8mb4 COLLATE = utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS revoked_tokens (
    jti VARCHAR(64) PRIMARY KEY,
    user_id INT DEFAULT NULL,
    revoked_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    expires_at DATETIME DEFAULT NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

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

CREATE TABLE IF NOT EXISTS knowledge_documents (
    doc_id INT AUTO_INCREMENT PRIMARY KEY,
    doc_code VARCHAR(80) NOT NULL UNIQUE,
    title VARCHAR(255) NOT NULL,
    issuing_authority VARCHAR(200) NOT NULL,
    official_source_url VARCHAR(500) DEFAULT NULL,
    document_version VARCHAR(40) DEFAULT '1.0',
    effective_date VARCHAR(20) DEFAULT NULL,
    verification_status VARCHAR(50) DEFAULT 'VERIFIED',
    document_hash VARCHAR(64) NOT NULL,
    language VARCHAR(30) DEFAULT 'en',
    ingested_at DATETIME DEFAULT CURRENT_TIMESTAMP
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    chunk_id INT AUTO_INCREMENT PRIMARY KEY,
    doc_id INT NOT NULL,
    chunk_index INT NOT NULL,
    section_identifier VARCHAR(120) DEFAULT NULL,
    page_reference VARCHAR(40) DEFAULT NULL,
    language VARCHAR(30) DEFAULT 'en',
    chunk_text MEDIUMTEXT NOT NULL,
    embedding_json LONGTEXT DEFAULT NULL,
    retrieval_metadata_json TEXT DEFAULT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_kc_doc_id (doc_id),
    FOREIGN KEY (doc_id) REFERENCES knowledge_documents(doc_id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Add provenance columns safely (run once on existing v4 databases)
ALTER TABLE grievances ADD COLUMN source_classification VARCHAR(60) DEFAULT 'CONSENTED_CITIZEN_DATA';
ALTER TABLE grievances ADD COLUMN import_id INT DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN office_id INT DEFAULT NULL;

ALTER TABLE rti_requests ADD COLUMN source_classification VARCHAR(60) DEFAULT 'CONSENTED_CITIZEN_DATA';
ALTER TABLE rti_requests ADD COLUMN import_id INT DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN office_id INT DEFAULT NULL;

ALTER TABLE transparency_indicators ADD COLUMN source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION';
ALTER TABLE transparency_indicators ADD COLUMN import_id INT DEFAULT NULL;
ALTER TABLE transparency_indicators ADD COLUMN office_id INT DEFAULT NULL;
