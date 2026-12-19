-- Janadrishti Phase 4 Citizen Grievance Assistant Completion Migration (MySQL utf8mb4)
USE janadrishti_db;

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

ALTER TABLE service_applications ADD COLUMN office_name VARCHAR(180) DEFAULT NULL;
ALTER TABLE service_applications ADD COLUMN actual_completion_date VARCHAR(20) DEFAULT NULL;
ALTER TABLE service_applications ADD COLUMN related_grievance_id INT DEFAULT NULL;
ALTER TABLE service_applications ADD COLUMN related_rti_id INT DEFAULT NULL;
ALTER TABLE service_applications ADD COLUMN deadline_basis TEXT DEFAULT NULL;

ALTER TABLE grievances ADD COLUMN consent_id INT DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN application_id INT DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN routing_mechanism VARCHAR(60) DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN followup_notes TEXT DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN supporting_doc_refs TEXT DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN resolution_summary TEXT DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN status_history_json TEXT DEFAULT NULL;
ALTER TABLE grievances ADD COLUMN revision_history_json TEXT DEFAULT NULL;

ALTER TABLE rti_requests ADD COLUMN application_id INT DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN response_received_at VARCHAR(30) DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN partial_response_notes TEXT DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN rejection_reason TEXT DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN is_first_appeal BOOLEAN DEFAULT FALSE;
ALTER TABLE rti_requests ADD COLUMN deadline_rule_verified BOOLEAN DEFAULT FALSE;
ALTER TABLE rti_requests ADD COLUMN status_history_json TEXT DEFAULT NULL;
ALTER TABLE rti_requests ADD COLUMN revision_history_json TEXT DEFAULT NULL;
