-- Phase 5 Data-Driven Transparency Intelligence Pipeline Migration (MySQL utf8mb4 compatible)

ALTER TABLE grievances
    ADD COLUMN IF NOT EXISTS office_code VARCHAR(50) DEFAULT NULL;

ALTER TABLE rti_requests
    ADD COLUMN IF NOT EXISTS rti_category VARCHAR(60) DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS classification_provenance VARCHAR(80) DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS office_code VARCHAR(50) DEFAULT NULL;

ALTER TABLE workflow_definitions
    ADD COLUMN IF NOT EXISTS stage_digitization_json TEXT;

ALTER TABLE transparency_indicators
    ADD COLUMN IF NOT EXISTS office_code VARCHAR(50) DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS service_code VARCHAR(60) DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS source_dataset_ids_json TEXT,
    ADD COLUMN IF NOT EXISTS config_version VARCHAR(40) DEFAULT 'v1.0-default',
    ADD COLUMN IF NOT EXISTS breach_numerator INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS breach_denominator INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS breach_excluded_count INT DEFAULT 0,
    ADD COLUMN IF NOT EXISTS breach_raw_rate DOUBLE DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS breach_status VARCHAR(40) DEFAULT 'AVAILABLE',
    ADD COLUMN IF NOT EXISTS complaint_numerator INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS complaint_denominator INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS complaint_raw_density DOUBLE DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS complaint_status VARCHAR(40) DEFAULT 'AVAILABLE',
    ADD COLUMN IF NOT EXISTS rti_numerator INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS rti_denominator INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS rti_raw_share DOUBLE DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS rti_status VARCHAR(40) DEFAULT 'AVAILABLE',
    ADD COLUMN IF NOT EXISTS digitization_manual_count DOUBLE DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS digitization_partial_count INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS digitization_total_stages INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS digitization_raw_gap DOUBLE DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS digitization_status VARCHAR(40) DEFAULT 'AVAILABLE',
    ADD COLUMN IF NOT EXISTS variance_raw_cv DOUBLE DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS variance_mean_days DOUBLE DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS variance_std_days DOUBLE DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS variance_iqr_days DOUBLE DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS variance_sample_size INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS variance_outlier_count INT DEFAULT 0,
    ADD COLUMN IF NOT EXISTS variance_status VARCHAR(40) DEFAULT 'AVAILABLE',
    ADD COLUMN IF NOT EXISTS evidence_coverage_pct DOUBLE DEFAULT 100.0,
    ADD COLUMN IF NOT EXISTS calculated_at DATETIME DEFAULT CURRENT_TIMESTAMP;

ALTER TABLE transparency_scores
    ADD COLUMN IF NOT EXISTS office_id INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS service_id INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS indicator_details_json TEXT,
    ADD COLUMN IF NOT EXISTS evidence_coverage_pct DOUBLE DEFAULT 100.0,
    ADD COLUMN IF NOT EXISTS sample_size INT DEFAULT 0,
    ADD COLUMN IF NOT EXISTS is_provisional BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS config_version VARCHAR(40) DEFAULT 'v1.0-default',
    ADD COLUMN IF NOT EXISTS source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    ADD COLUMN IF NOT EXISTS source_dataset_ids_json TEXT;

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
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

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
    FOREIGN KEY (triggered_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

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
    FOREIGN KEY (run_id) REFERENCES transparency_calculation_runs(run_id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
