-- Janadrishti v3.0 Schema Upgrade Migration (MySQL / SQLite reference)
-- Preserves existing records while adding Service Applications, Transparency Indicators/Scores,
-- and extended Complaint / RTI draft metadata columns.

USE janadrishti_db;

ALTER TABLE grievances ADD COLUMN subject VARCHAR(255) DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN complaint_category VARCHAR(100) DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN department VARCHAR(150) DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN recipient_authority VARCHAR(200) DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN document_language VARCHAR(60) DEFAULT 'English';
ALTER TABLE grievances ADD COLUMN application_number VARCHAR(100) DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN submitted_at VARCHAR(30) DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN escalation_info TEXT DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP;

ALTER TABLE rti_requests ADD COLUMN applicant_name VARCHAR(150) DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN public_authority VARCHAR(200) DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN pio_details VARCHAR(255) DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN subject VARCHAR(255) DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN information_items_json TEXT DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN time_period VARCHAR(150) DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN file_reference_number VARCHAR(100) DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN delivery_mode VARCHAR(80) DEFAULT 'Electronic / Portal & Email';
ALTER TABLE rti_requests ADD COLUMN document_language VARCHAR(60) DEFAULT 'English';
ALTER TABLE rti_requests ADD COLUMN updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP;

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
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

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
