-- ==============================================================================
-- JANADRISHTI: AI-POWERED TRANSLATION MANAGEMENT ENHANCEMENT (MySQL utf8mb4)
-- ==============================================================================
ALTER TABLE translation_settings
    ADD COLUMN IF NOT EXISTS pending_overrides_json LONGTEXT NULL;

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
