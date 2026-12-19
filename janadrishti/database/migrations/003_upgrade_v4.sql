-- Janadrishti v4.0 Upgrade Migration (MySQL utf8mb4 / SQLite reference)
-- Preserves existing records while adding Departments, Translation Settings,
-- Data Source Registry, and extended RTI Application Tracking columns.

USE janadrishti_db;

ALTER DATABASE janadrishti_db CHARACTER SET = utf8mb4 COLLATE = utf8mb4_unicode_ci;

ALTER TABLE rti_requests ADD COLUMN acknowledgment_number VARCHAR(100) DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN submitted_at VARCHAR(30) DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN response_deadline VARCHAR(30) DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN response_received TEXT DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN appeal_info TEXT DEFAULT NULL;

CREATE TABLE IF NOT EXISTS departments (
    dept_id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL UNIQUE,
    name_kn VARCHAR(180) DEFAULT NULL,
    head_designation VARCHAR(150) DEFAULT NULL,
    official_portal_url VARCHAR(500) DEFAULT NULL,
    description TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS translation_settings (
    lang_code VARCHAR(16) PRIMARY KEY,
    enabled BOOLEAN DEFAULT TRUE,
    custom_overrides_json TEXT,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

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
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
