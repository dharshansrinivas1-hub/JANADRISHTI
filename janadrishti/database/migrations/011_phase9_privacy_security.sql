-- Phase 9: Privacy Requests, Retention Policies & Security Incident Readiness (MySQL 8 utf8mb4)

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
