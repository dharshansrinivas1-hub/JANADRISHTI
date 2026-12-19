-- Janadrishti v2.0 Schema Upgrade Migration (MySQL / SQLite compatible notes)
-- Note: SQLite / FastAPI startup runs automatic idempotent schema creation & column checks via
-- Base.metadata.create_all() and ensure_schema_upgrades(). Use this script when upgrading an existing MySQL instance.

USE janadrishti_db;

ALTER TABLE users ADD COLUMN file_analytics_authorized BOOLEAN DEFAULT FALSE;
ALTER TABLE grievances ADD COLUMN acknowledgment_number VARCHAR(100) DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN is_anonymized_consented BOOLEAN DEFAULT FALSE;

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
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
