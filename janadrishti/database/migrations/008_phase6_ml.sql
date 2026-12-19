-- Phase 6 Machine Learning Intelligence, Semantic Clustering & Anomaly Detection (MySQL utf8mb4 compatible)

ALTER TABLE complaint_classifications
    ADD COLUMN IF NOT EXISTS secondary_tags_json TEXT,
    ADD COLUMN IF NOT EXISTS alternative_categories_json TEXT,
    ADD COLUMN IF NOT EXISTS language VARCHAR(20) DEFAULT 'en',
    ADD COLUMN IF NOT EXISTS source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    ADD COLUMN IF NOT EXISTS period_label VARCHAR(40) DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS human_corrected_category VARCHAR(120) DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS reviewed_by INT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS reviewed_at DATETIME DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS review_notes TEXT;

ALTER TABLE complaint_clusters
    ADD COLUMN IF NOT EXISTS period_label VARCHAR(40) DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS source_classification VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION',
    ADD COLUMN IF NOT EXISTS dominant_categories_json TEXT,
    ADD COLUMN IF NOT EXISTS service_categories_json TEXT,
    ADD COLUMN IF NOT EXISTS office_groups_json TEXT,
    ADD COLUMN IF NOT EXISTS representative_themes_json TEXT,
    ADD COLUMN IF NOT EXISTS cohesion_score DOUBLE DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS growth_delta_pct DOUBLE DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS is_small_sample_suppressed BOOLEAN DEFAULT FALSE;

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
    FOREIGN KEY (trained_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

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
    FOREIGN KEY (triggered_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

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
    FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE SET NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
