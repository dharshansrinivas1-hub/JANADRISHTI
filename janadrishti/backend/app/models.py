from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, Integer, String, Text, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    mobile_number = Column(String(20), unique=True, index=True, nullable=True)
    password = Column(String(255), nullable=False)
    role = Column(String(30), default="CITIZEN")  # ADMIN, CITIZEN, OFFICER
    file_analytics_authorized = Column(Boolean, default=False)
    must_change_password = Column(Boolean, default=False)
    language_preference = Column(String(10), default="en")
    token_valid_after_ts = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    # Relationships
    grievances = relationship("Grievance", back_populates="user", cascade="all, delete-orphan")
    rti_requests = relationship("RtiRequest", back_populates="user", cascade="all, delete-orphan")
    service_applications = relationship("ServiceApplication", back_populates="user", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="user")
    conversations = relationship("Conversation", back_populates="user", cascade="all, delete-orphan")


class Service(Base):
    __tablename__ = "services"

    service_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    service_name = Column(String(255), nullable=False)
    department = Column(String(100), nullable=False)
    sakala_deadline_days = Column(Integer, nullable=False)
    description = Column(Text, nullable=True)

    # Relationships
    grievances = relationship("Grievance", back_populates="service")
    service_applications = relationship("ServiceApplication", back_populates="service")


class ServiceApplication(Base):
    """Dedicated government service applications table (separate from grievances)."""
    __tablename__ = "service_applications"

    application_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="SET NULL"), nullable=True)
    application_number = Column(String(100), nullable=False)
    gsc_number = Column(String(100), nullable=True)
    department = Column(String(150), nullable=False)
    service_name = Column(String(200), nullable=False)
    submission_date = Column(String(20), nullable=False)  # ISO YYYY-MM-DD
    expected_completion_date = Column(String(20), nullable=True)
    recorded_status = Column(String(60), default="Submitted")
    status_verification_source = Column(String(50), default="CITIZEN_REPORTED")  # CITIZEN_REPORTED, OFFICIALLY_VERIFIED, UNKNOWN
    official_tracking_url = Column(String(500), nullable=True)
    office_name = Column(String(180), nullable=True)
    actual_completion_date = Column(String(20), nullable=True)
    related_grievance_id = Column(Integer, nullable=True)
    related_rti_id = Column(Integer, nullable=True)
    deadline_basis = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    timeline_json = Column(Text, default="[]")
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="service_applications")
    service = relationship("Service", back_populates="service_applications")


class Grievance(Base):
    __tablename__ = "grievances"

    grievance_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="SET NULL"), nullable=True)
    subject = Column(String(255), nullable=True)
    complaint_category = Column(String(100), nullable=True)
    department = Column(String(150), nullable=True)
    recipient_authority = Column(String(200), nullable=True)
    document_language = Column(String(60), default="English")
    application_number = Column(String(100), nullable=True)
    grievance_text = Column(Text, nullable=False)
    generated_complaint = Column(Text, nullable=True)
    status = Column(String(50), default="Draft")  # Draft, Submitted, Acknowledged, Under Review, Response Received, Resolved, Escalated, Closed
    acknowledgment_number = Column(String(100), nullable=True)
    submitted_at = Column(String(30), nullable=True)
    escalation_info = Column(Text, nullable=True)
    is_anonymized_consented = Column(Boolean, default=False)
    consent_id = Column(Integer, ForeignKey("consent_records.consent_id", ondelete="SET NULL"), nullable=True)
    application_id = Column(Integer, ForeignKey("service_applications.application_id", ondelete="SET NULL"), nullable=True)
    routing_mechanism = Column(String(60), nullable=True)
    followup_notes = Column(Text, nullable=True)
    supporting_doc_refs = Column(Text, nullable=True)
    resolution_summary = Column(Text, nullable=True)
    status_history_json = Column(Text, default="[]")
    revision_history_json = Column(Text, default="[]")
    source_classification = Column(String(60), default="CONSENTED_CITIZEN_DATA")
    import_id = Column(Integer, ForeignKey("dataset_imports.import_id", ondelete="SET NULL"), nullable=True)
    office_id = Column(Integer, ForeignKey("offices.office_id", ondelete="SET NULL"), nullable=True)
    office_code = Column(String(50), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="grievances")
    service = relationship("Service", back_populates="grievances")


class RtiRequest(Base):
    __tablename__ = "rti_requests"

    rti_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    applicant_name = Column(String(150), nullable=True)
    public_authority = Column(String(200), nullable=True)
    pio_details = Column(String(255), nullable=True)
    subject = Column(String(255), nullable=True)
    information_items_json = Column(Text, nullable=True)
    time_period = Column(String(150), nullable=True)
    file_reference_number = Column(String(100), nullable=True)
    delivery_mode = Column(String(80), default="Electronic / Portal & Email")
    document_language = Column(String(60), default="English")
    generated_rti = Column(Text, nullable=False)
    department = Column(String(100), nullable=False)
    status = Column(String(50), default="Draft")  # Draft, Submitted, Acknowledged, Response Received, First Appeal Filed, Closed
    acknowledgment_number = Column(String(100), nullable=True)
    submitted_at = Column(String(30), nullable=True)
    response_deadline = Column(String(30), nullable=True)
    response_received = Column(Text, nullable=True)
    appeal_info = Column(Text, nullable=True)
    application_id = Column(Integer, ForeignKey("service_applications.application_id", ondelete="SET NULL"), nullable=True)
    response_received_at = Column(String(30), nullable=True)
    partial_response_notes = Column(Text, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    is_first_appeal = Column(Boolean, default=False)
    deadline_rule_verified = Column(Boolean, default=False)
    rti_category = Column(String(60), nullable=True, index=True)  # FILE_STATUS, PROCESSING_DELAY, ADMIN_REASONS, FILE_MOVEMENT, PROCEDURE_INFO, ADMIN_TRANSPARENCY, GENERAL_INFO
    classification_provenance = Column(String(80), nullable=True)  # MANUAL, RULE_BASED_PHASE5, ML_PHASE6
    status_history_json = Column(Text, default="[]")
    revision_history_json = Column(Text, default="[]")
    source_classification = Column(String(60), default="CONSENTED_CITIZEN_DATA")
    import_id = Column(Integer, ForeignKey("dataset_imports.import_id", ondelete="SET NULL"), nullable=True)
    office_id = Column(Integer, ForeignKey("offices.office_id", ondelete="SET NULL"), nullable=True)
    office_code = Column(String(50), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="rti_requests")


class Department(Base):
    """Government department registry managed by System Administrators."""
    __tablename__ = "departments"

    dept_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(150), nullable=False, unique=True)
    name_kn = Column(String(180), nullable=True)
    head_designation = Column(String(150), nullable=True)
    official_portal_url = Column(String(500), nullable=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class TranslationSetting(Base):
    """Admin-managed UI language pack availability and custom translation overrides."""
    __tablename__ = "translation_settings"

    lang_code = Column(String(16), primary_key=True, index=True)
    enabled = Column(Boolean, default=True)
    custom_overrides_json = Column(Text, default="{}")
    pending_overrides_json = Column(Text, default="{}")
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class TranslationRevision(Base):
    """Immutable version history and approval ledger for UI translation changes."""
    __tablename__ = "translation_revisions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    lang_code = Column(String(16), nullable=False, index=True)
    translation_key = Column(String(180), nullable=False, index=True)
    previous_value = Column(Text, nullable=True)
    updated_value = Column(Text, nullable=False)
    source = Column(String(30), nullable=False, default="manual", index=True)  # manual, ai_gemini, ai_bulk, rollback
    approval_status = Column(String(30), nullable=False, default="APPROVED", index=True)  # PENDING_REVIEW, APPROVED, REJECTED, ROLLED_BACK
    quality_issues_json = Column(Text, default="[]")
    ai_notes = Column(Text, nullable=True)
    bulk_job_id = Column(Integer, ForeignKey("translation_bulk_jobs.id", ondelete="SET NULL"), nullable=True, index=True)
    admin_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    approved_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)


class TranslationBulkJob(Base):
    """Tracked batched Gemini UI translation job with cancellation & retry counters."""
    __tablename__ = "translation_bulk_jobs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    job_uuid = Column(String(64), unique=True, index=True, nullable=False)
    mode = Column(String(40), nullable=False, index=True)  # selected_keys, missing_keys, full_pack, improve_existing, new_keys_all_languages
    target_languages_json = Column(Text, default="[]")
    target_keys_json = Column(Text, default="[]")
    status = Column(String(30), nullable=False, default="PENDING", index=True)  # PENDING, RUNNING, COMPLETED, CANCELLED, FAILED, PARTIAL
    total_items = Column(Integer, default=0)
    processed_items = Column(Integer, default=0)
    generated_items = Column(Integer, default=0)
    skipped_approved_items = Column(Integer, default=0)
    failed_items = Column(Integer, default=0)
    batch_size = Column(Integer, default=8)
    overwrite_approved = Column(Boolean, default=False)
    cancel_requested = Column(Boolean, default=False)
    last_error = Column(Text, nullable=True)
    summary_json = Column(Text, default="{}")
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class DataSourceRecord(Base):
    """Registry of verified & demonstration data sources for Admin Data Source Management."""
    __tablename__ = "data_sources"

    source_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(150), unique=True, nullable=False)
    source_type = Column(String(60), nullable=False)  # verified_rag, official_registry, demonstration_seed, authorized_dataset
    department = Column(String(150), nullable=True)
    url_or_path = Column(String(500), nullable=True)
    verification_status = Column(String(60), default="VERIFIED")
    is_active = Column(Boolean, default=True)
    record_count = Column(Integer, default=0)
    description = Column(Text, nullable=True)
    last_synced_at = Column(DateTime(timezone=True), default=utc_now)


class TransparencyIndex(Base):
    __tablename__ = "transparency_index"

    index_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    office_name = Column(String(150), nullable=False)
    service_name = Column(String(150), nullable=False)
    breach_rate = Column(Float, default=0.0)
    complaint_density = Column(Float, default=0.0)
    digitization_gap = Column(Float, default=0.0)
    risk_score = Column(Float, default=0.0)


class TransparencyIndicator(Base):
    """Normalized indicators (0-100, nullable for explicit missing-data handling) + raw Phase 5 calculation evidence."""
    __tablename__ = "transparency_indicators"

    indicator_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    department = Column(String(150), nullable=False)
    district = Column(String(100), nullable=False)
    office_name = Column(String(150), nullable=False)
    office_code = Column(String(50), nullable=True, index=True)
    service_name = Column(String(150), nullable=False)
    service_code = Column(String(60), nullable=True, index=True)
    period_label = Column(String(40), nullable=False, default="2026-Q4", index=True)
    breach_rate_score = Column(Float, nullable=True)
    complaint_density_score = Column(Float, nullable=True)
    rti_pattern_score = Column(Float, nullable=True)
    digitization_gap_score = Column(Float, nullable=True)
    processing_variance_score = Column(Float, nullable=True)
    sample_size = Column(Integer, default=0)
    is_demo_data = Column(Boolean, default=True)
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION", index=True)
    import_id = Column(Integer, ForeignKey("dataset_imports.import_id", ondelete="SET NULL"), nullable=True)
    office_id = Column(Integer, ForeignKey("offices.office_id", ondelete="SET NULL"), nullable=True)
    source_dataset_ids_json = Column(Text, default="[]")
    config_version = Column(String(40), default="v1.0-default")
    breach_numerator = Column(Integer, nullable=True)
    breach_denominator = Column(Integer, nullable=True)
    breach_excluded_count = Column(Integer, default=0)
    breach_raw_rate = Column(Float, nullable=True)
    breach_status = Column(String(40), default="AVAILABLE")
    complaint_numerator = Column(Integer, nullable=True)
    complaint_denominator = Column(Integer, nullable=True)
    complaint_raw_density = Column(Float, nullable=True)
    complaint_status = Column(String(40), default="AVAILABLE")
    rti_numerator = Column(Integer, nullable=True)
    rti_denominator = Column(Integer, nullable=True)
    rti_raw_share = Column(Float, nullable=True)
    rti_status = Column(String(40), default="AVAILABLE")
    digitization_manual_count = Column(Float, nullable=True)
    digitization_partial_count = Column(Integer, nullable=True)
    digitization_total_stages = Column(Integer, nullable=True)
    digitization_raw_gap = Column(Float, nullable=True)
    digitization_status = Column(String(40), default="AVAILABLE")
    variance_raw_cv = Column(Float, nullable=True)
    variance_mean_days = Column(Float, nullable=True)
    variance_std_days = Column(Float, nullable=True)
    variance_iqr_days = Column(Float, nullable=True)
    variance_sample_size = Column(Integer, nullable=True)
    variance_outlier_count = Column(Integer, default=0)
    variance_status = Column(String(40), default="AVAILABLE")
    evidence_coverage_pct = Column(Float, default=100.0)
    calculated_at = Column(DateTime(timezone=True), default=utc_now)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class TransparencyScore(Base):
    """Persisted historical Transparency-Risk Index calculation snapshots."""
    __tablename__ = "transparency_scores"

    score_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    scope_type = Column(String(40), nullable=False)
    scope_name = Column(String(150), nullable=False)
    office_id = Column(Integer, ForeignKey("offices.office_id", ondelete="SET NULL"), nullable=True)
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="SET NULL"), nullable=True)
    period_label = Column(String(40), nullable=False, index=True)
    overall_score = Column(Float, nullable=False)
    risk_classification = Column(String(60), nullable=False)
    weights_json = Column(Text, nullable=False)
    indicator_contributions_json = Column(Text, nullable=False)
    indicator_details_json = Column(Text, default="{}")
    missing_indicators_json = Column(Text, default="[]")
    evidence_coverage_pct = Column(Float, default=100.0)
    sample_size = Column(Integer, default=0)
    confidence_level = Column(String(30), default="High")
    is_provisional = Column(Boolean, default=False)
    config_version = Column(String(40), default="v1.0-default")
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION")
    source_dataset_ids_json = Column(Text, default="[]")
    is_demo_data = Column(Boolean, default=True)
    calculated_at = Column(DateTime(timezone=True), default=utc_now)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    log_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    action = Column(String(100), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    timestamp = Column(DateTime(timezone=True), default=utc_now)

    user = relationship("User", back_populates="audit_logs")


class GovernmentWebsite(Base):
    __tablename__ = "government_websites"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    slug = Column(String(100), unique=True, index=True, nullable=False)
    website_name = Column(String(200), nullable=False)
    verified_url = Column(String(500), nullable=False)
    alternative_names = Column(Text, default="[]")
    kannada_names = Column(Text, default="[]")
    search_keywords = Column(Text, default="[]")
    department = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    available_services = Column(Text, default="[]")
    verification_date = Column(String(30), nullable=False)
    verification_status = Column(String(50), default="VERIFIED_ACTIVE")
    source = Column(String(300), nullable=False)
    is_official = Column(Boolean, default=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class Conversation(Base):
    __tablename__ = "conversations"

    conversation_id = Column(String(64), primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False, default="New Conversation")
    language = Column(String(20), default="en")
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="conversations")
    messages = relationship(
        "ConversationMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ConversationMessage.created_at.asc(), ConversationMessage.message_id.asc()",
    )


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    message_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    conversation_id = Column(
        String(64),
        ForeignKey("conversations.conversation_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    intent = Column(String(64), nullable=True)
    language = Column(String(20), default="en")
    sources_json = Column(Text, nullable=True)
    actions_json = Column(Text, nullable=True)
    followups_json = Column(Text, nullable=True)
    metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    conversation = relationship("Conversation", back_populates="messages")


class FileAnalyticsRecord(Base):
    __tablename__ = "file_analytics_records"

    record_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    application_number = Column(String(64), unique=True, nullable=False)
    service_name = Column(String(150), nullable=False)
    department = Column(String(150), nullable=False)
    district = Column(String(100), nullable=False)
    office_name = Column(String(150), nullable=False)
    current_stage = Column(String(64), nullable=False)
    stage_sequence_json = Column(Text, nullable=False)
    elapsed_days = Column(Integer, default=0)
    sla_days = Column(Integer, default=15)
    status = Column(String(30), default="ON_TIME")
    anomaly_type = Column(String(100), nullable=True)
    is_demo_data = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    jti = Column(String(64), primary_key=True, index=True)
    user_id = Column(Integer, nullable=True)
    revoked_at = Column(DateTime(timezone=True), default=utc_now)
    expires_at = Column(DateTime(timezone=True), nullable=True)


class PasswordResetToken(Base):
    """Hashed, single-use, short-lived password reset credentials (never plaintext)."""
    __tablename__ = "password_reset_tokens"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    token_hash = Column(String(64), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_admin_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    purpose = Column(String(40), nullable=False, default="SELF_RESET")  # SELF_RESET | ADMIN_TEMP_RESET
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


# ==============================================================================
# PHASE 2 — DATABASE & AUTHORIZED DATASET INFRASTRUCTURE MODELS (10 ENTITIES)
# ==============================================================================

class Office(Base):
    __tablename__ = "offices"

    office_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    office_code = Column(String(50), unique=True, index=True, nullable=False)
    office_name = Column(String(200), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.dept_id", ondelete="SET NULL"), nullable=True)
    department_name = Column(String(150), nullable=False)
    district = Column(String(100), nullable=False, index=True)
    jurisdiction = Column(String(150), nullable=True)
    office_type = Column(String(80), nullable=True)
    is_active = Column(Boolean, default=True)
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION")
    created_at = Column(DateTime(timezone=True), default=utc_now)


class DatasetImport(Base):
    __tablename__ = "dataset_imports"

    import_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    import_uuid = Column(String(64), unique=True, index=True, nullable=False)
    dataset_category = Column(String(80), nullable=False, index=True)
    source_classification = Column(String(60), nullable=False)
    dataset_name = Column(String(200), nullable=False)
    source_reference = Column(String(300), nullable=True)
    authorization_note = Column(Text, nullable=True)
    file_name = Column(String(200), nullable=False)
    file_format = Column(String(20), nullable=False)
    file_sha256 = Column(String(64), nullable=False)
    dataset_version = Column(String(40), default="v1.0")
    uploaded_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    validation_status = Column(String(40), default="VALIDATED")
    total_rows = Column(Integer, default=0)
    accepted_count = Column(Integer, default=0)
    rejected_count = Column(Integer, default=0)
    duplicate_count = Column(Integer, default=0)
    pii_redacted_count = Column(Integer, default=0)
    import_status = Column(String(40), default="PREVIEW_READY")
    preview_payload_json = Column(Text, nullable=True)
    rejected_rows_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    committed_at = Column(DateTime(timezone=True), nullable=True)


class ServiceTransaction(Base):
    __tablename__ = "service_transactions"

    transaction_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    application_ref_pseudo = Column(String(100), unique=True, index=True, nullable=False)
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="SET NULL"), nullable=True)
    service_code = Column(String(60), nullable=True, index=True)
    office_id = Column(Integer, ForeignKey("offices.office_id", ondelete="SET NULL"), nullable=True)
    office_code = Column(String(50), nullable=True, index=True)
    application_date = Column(String(20), nullable=False)
    applicable_deadline_days = Column(Integer, nullable=True)
    expected_completion_date = Column(String(20), nullable=True)
    completion_date = Column(String(20), nullable=True)
    application_status = Column(String(50), nullable=False)
    processing_duration_days = Column(Integer, nullable=True)
    sla_breached = Column(Boolean, nullable=True)
    verified_rule_ref = Column(String(120), nullable=True)
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION")
    import_id = Column(Integer, ForeignKey("dataset_imports.import_id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class WorkflowDefinition(Base):
    __tablename__ = "workflow_definitions"

    workflow_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workflow_code = Column(String(80), unique=True, index=True, nullable=False)
    service_id = Column(Integer, ForeignKey("services.service_id", ondelete="SET NULL"), nullable=True)
    service_name = Column(String(200), nullable=False)
    workflow_version = Column(String(40), default="1.0")
    effective_date = Column(String(20), nullable=False)
    superseded_date = Column(String(20), nullable=True)
    mandatory_stages_json = Column(Text, nullable=False, default="[]")
    optional_stages_json = Column(Text, nullable=False, default="[]")
    conditional_stages_json = Column(Text, nullable=False, default="{}")
    parallel_stages_json = Column(Text, nullable=False, default="[]")
    alternative_paths_json = Column(Text, nullable=False, default="[]")
    permitted_transitions_json = Column(Text, nullable=False, default="{}")
    rework_loops_json = Column(Text, nullable=False, default="[]")
    approval_dependencies_json = Column(Text, nullable=False, default="{}")
    discretionary_stages_json = Column(Text, nullable=False, default="[]")
    expected_durations_json = Column(Text, nullable=False, default="{}")
    working_day_rule = Column(String(40), default="CALENDAR_DAYS")
    priority_categories_json = Column(Text, nullable=False, default='["NORMAL","PRIORITY","EMERGENCY","STATUTORY_EXEMPT"]')
    authorized_exceptions_json = Column(Text, nullable=False, default="[]")
    stage_digitization_json = Column(Text, nullable=False, default="{}")
    source_reference = Column(String(255), nullable=True)
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION")
    import_id = Column(Integer, ForeignKey("dataset_imports.import_id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class WorkflowEvent(Base):
    __tablename__ = "workflow_events"

    event_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    event_uid = Column(String(100), nullable=True, index=True)
    file_ref_pseudo = Column(String(100), nullable=False, index=True)
    application_ref_pseudo = Column(String(100), nullable=True, index=True)
    department = Column(String(150), nullable=True)
    service_name = Column(String(150), nullable=True)
    workflow_id = Column(Integer, ForeignKey("workflow_definitions.workflow_id", ondelete="SET NULL"), nullable=True)
    workflow_code = Column(String(80), nullable=False, index=True)
    workflow_version = Column(String(40), default="1.0")
    stage_id = Column(String(100), nullable=False)
    stage_name = Column(String(150), nullable=True)
    stage_order = Column(Integer, nullable=True)
    stage_occurrence = Column(Integer, default=1)
    event_type = Column(String(50), default="STAGE_TRANSITION")
    event_timestamp = Column(String(40), nullable=False)
    entry_timestamp = Column(String(40), nullable=False)
    assignment_timestamp = Column(String(40), nullable=True)
    work_start_timestamp = Column(String(40), nullable=True)
    completion_timestamp = Column(String(40), nullable=True)
    exit_timestamp = Column(String(40), nullable=True)
    officer_role = Column(String(120), nullable=True)
    transfer_to_desk = Column(String(120), nullable=True)
    rework_reason = Column(String(255), nullable=True)
    hold_reason = Column(String(255), nullable=True)
    hold_type = Column(String(60), nullable=True)
    exception_ref = Column(String(120), nullable=True)
    priority_category = Column(String(40), default="NORMAL")
    office_id = Column(Integer, ForeignKey("offices.office_id", ondelete="SET NULL"), nullable=True)
    office_code = Column(String(50), nullable=True)
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION")
    import_id = Column(Integer, ForeignKey("dataset_imports.import_id", ondelete="SET NULL"), nullable=True)
    event_provenance = Column(String(80), default="DATASET_IMPORT")
    created_at = Column(DateTime(timezone=True), default=utc_now)


class ComplaintClassification(Base):
    __tablename__ = "complaint_classifications"

    classification_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    grievance_ref_pseudo = Column(String(100), nullable=False, index=True)
    grievance_id = Column(Integer, ForeignKey("grievances.grievance_id", ondelete="SET NULL"), nullable=True)
    predicted_category = Column(String(120), nullable=False)
    secondary_tags_json = Column(Text, default="[]")
    alternative_categories_json = Column(Text, default="[]")
    confidence_score = Column(Float, nullable=True)
    model_version = Column(String(60), default="pending_phase6")
    review_status = Column(String(40), default="PENDING_REVIEW")  # APPROVED, NEEDS_REVIEW, REVIEWED_CORRECTED, REVIEWED_CONFIRMED
    language = Column(String(20), default="en")
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION", index=True)
    period_label = Column(String(40), nullable=True, index=True)
    human_corrected_category = Column(String(120), nullable=True)
    reviewed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    review_notes = Column(Text, nullable=True)
    classified_at = Column(DateTime(timezone=True), default=utc_now)


class ComplaintCluster(Base):
    __tablename__ = "complaint_clusters"

    cluster_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    cluster_code = Column(String(80), unique=True, index=True, nullable=False)
    cluster_summary = Column(Text, nullable=False)
    grievance_refs_json = Column(Text, nullable=False, default="[]")
    member_count = Column(Integer, default=0)
    clustering_algorithm = Column(String(80), nullable=False)
    model_version = Column(String(60), default="pending_phase6")
    period_label = Column(String(40), nullable=True, index=True)
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION", index=True)
    dominant_categories_json = Column(Text, default="[]")
    service_categories_json = Column(Text, default="[]")
    office_groups_json = Column(Text, default="[]")
    representative_themes_json = Column(Text, default="[]")
    cohesion_score = Column(Float, nullable=True)
    growth_delta_pct = Column(Float, nullable=True)
    is_small_sample_suppressed = Column(Boolean, default=False)
    evaluation_metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class ConsentRecord(Base):
    __tablename__ = "consent_records"

    consent_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    purpose = Column(String(120), nullable=False)
    consent_version = Column(String(30), default="v1.0")
    granted = Column(Boolean, default=True)
    processing_permissions_json = Column(Text, default="{}")
    granted_at = Column(DateTime(timezone=True), default=utc_now)
    withdrawn_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    doc_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    doc_code = Column(String(80), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False)
    issuing_authority = Column(String(200), nullable=False)
    official_source_url = Column(String(500), nullable=True)
    document_category = Column(String(80), default="sakala_rule", index=True)
    department = Column(String(150), nullable=True, index=True)
    service_name = Column(String(180), nullable=True, index=True)
    document_version = Column(String(40), default="1.0")
    publication_date = Column(String(20), nullable=True)
    effective_date = Column(String(20), nullable=True)
    expiry_or_superseded_date = Column(String(20), nullable=True)
    superseded_by_doc_id = Column(Integer, nullable=True)
    verification_status = Column(String(50), default="PENDING_VERIFICATION", index=True)
    document_hash = Column(String(64), nullable=False, index=True)
    language = Column(String(30), default="en")
    uploaded_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    source_classification = Column(String(60), default="VERIFIED_PUBLIC_GOVERNMENT")
    ocr_used = Column(Boolean, default=False)
    ocr_quality_status = Column(String(60), default="NOT_NEEDED")
    ingestion_error = Column(Text, nullable=True)
    chunk_count = Column(Integer, default=0)
    embedding_model = Column(String(80), nullable=True)
    embedding_status = Column(String(40), default="PENDING")
    ingested_at = Column(DateTime(timezone=True), default=utc_now)


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    chunk_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    doc_id = Column(Integer, ForeignKey("knowledge_documents.doc_id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    section_identifier = Column(String(180), nullable=True)
    page_reference = Column(String(40), nullable=True)
    language = Column(String(30), default="en")
    department = Column(String(150), nullable=True, index=True)
    service_name = Column(String(180), nullable=True, index=True)
    document_category = Column(String(80), nullable=True)
    verification_status = Column(String(50), default="PENDING_VERIFICATION", index=True)
    effective_date = Column(String(20), nullable=True)
    token_count = Column(Integer, default=0)
    chunk_text = Column(Text, nullable=False)
    embedding_json = Column(Text, nullable=True)
    embedding_model = Column(String(80), nullable=True)
    embedding_dim = Column(Integer, default=0)
    chunk_hash = Column(String(64), nullable=True, index=True)
    retrieval_metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


# ==============================================================================
# PHASE 4 — HOLIDAY CALENDARS & CITIZEN REMINDERS
# ==============================================================================

class HolidayCalendar(Base):
    """Verified Karnataka & regional public holiday calendar entries for Sakala calculations."""
    __tablename__ = "holiday_calendars"

    holiday_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    holiday_date = Column(String(20), nullable=False, index=True)  # ISO YYYY-MM-DD
    holiday_name = Column(String(200), nullable=False)
    applicable_year = Column(Integer, nullable=False, index=True)
    state_or_region = Column(String(120), nullable=False, default="Karnataka")
    holiday_classification = Column(String(60), default="PUBLIC_GAZETTED")
    official_notification_ref = Column(String(200), nullable=True)
    verification_status = Column(String(50), default="PENDING_VERIFICATION", index=True)
    effective_date = Column(String(20), nullable=True)
    source_doc_id = Column(Integer, ForeignKey("knowledge_documents.doc_id", ondelete="SET NULL"), nullable=True)
    source_title = Column(String(255), nullable=True)
    last_verified_date = Column(String(20), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class CitizenReminder(Base):
    """In-application citizen reminders linking statutory deadlines and personal follow-ups."""
    __tablename__ = "citizen_reminders"

    reminder_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    reminder_type = Column(String(60), nullable=False)  # SERVICE_DEADLINE, OVERDUE_APPLICATION, GRIEVANCE_FOLLOWUP, RTI_RESPONSE_DEADLINE, CITIZEN_CUSTOM
    related_entity_type = Column(String(40), nullable=True)  # application, grievance, rti, custom
    related_entity_id = Column(Integer, nullable=True)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    due_date = Column(String(20), nullable=True, index=True)
    is_statutory_deadline = Column(Boolean, default=False)
    is_dismissed = Column(Boolean, default=False)
    is_completed = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    dismissed_at = Column(DateTime(timezone=True), nullable=True)


# ==============================================================================
# PHASE 5 — DATA-DRIVEN TRANSPARENCY CONFIG, RECALCULATION RUNS & RECOMMENDATIONS
# ==============================================================================

class TransparencyScoringConfig(Base):
    """Versioned indicator weights, normalization profiles, and risk band thresholds."""
    __tablename__ = "transparency_scoring_configs"

    config_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    config_version = Column(String(40), unique=True, nullable=False, index=True)
    weights_json = Column(Text, nullable=False)
    normalization_profile_json = Column(Text, nullable=False)
    risk_thresholds_json = Column(Text, nullable=False)
    min_evidence_coverage_pct = Column(Float, default=55.0)
    min_sample_size = Column(Integer, default=30)
    partial_digital_weight = Column(Float, default=0.5)
    is_active = Column(Boolean, default=True, index=True)
    config_note = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class TransparencyCalculationRun(Base):
    """Idempotent execution audit trail for raw-data indicator recalculations."""
    __tablename__ = "transparency_calculation_runs"

    run_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    run_uuid = Column(String(64), unique=True, nullable=False, index=True)
    input_signature = Column(String(64), nullable=False, index=True)
    trigger_source = Column(String(80), nullable=False)
    period_label = Column(String(40), nullable=False, index=True)
    source_classification = Column(String(60), nullable=False, default="SYNTHETIC_DEMONSTRATION")
    config_version = Column(String(40), nullable=False, default="v1.0-default")
    status = Column(String(40), default="COMPLETED")
    records_evaluated = Column(Integer, default=0)
    groups_computed = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    triggered_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    started_at = Column(DateTime(timezone=True), default=utc_now)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class TransparencyRecommendation(Base):
    """Evidence-backed administrative & digitization upgrade recommendations from Module B."""
    __tablename__ = "transparency_recommendations"

    rec_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    run_id = Column(Integer, ForeignKey("transparency_calculation_runs.run_id", ondelete="SET NULL"), nullable=True)
    office_name = Column(String(150), nullable=False)
    service_name = Column(String(150), nullable=False)
    department = Column(String(150), nullable=False)
    district = Column(String(100), nullable=False)
    period_label = Column(String(40), nullable=False, index=True)
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION")
    title = Column(String(220), nullable=False)
    supporting_indicator = Column(String(80), nullable=False)
    supporting_evidence = Column(Text, nullable=False)
    priority = Column(String(30), nullable=False)
    expected_objective = Column(Text, nullable=False)
    data_limitations = Column(Text, nullable=False)
    cost_comparison_note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


# ==============================================================================
# PHASE 6 — ML MODEL REGISTRY, EXECUTION RUNS & ADMINISTRATIVE ANOMALIES
# ==============================================================================

class MLModelRegistry(Base):
    """Trusted versioned registry of supervised NLP, clustering, and anomaly detection artifacts."""
    __tablename__ = "ml_model_registry"

    model_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    model_code = Column(String(80), unique=True, index=True, nullable=False)
    model_purpose = Column(String(60), nullable=False, index=True)  # COMPLAINT_CLASSIFIER, RTI_CLASSIFIER, CLUSTERING, ANOMALY_DETECTOR
    algorithm = Column(String(80), nullable=False)
    model_version = Column(String(60), nullable=False)
    training_dataset_version = Column(String(80), nullable=False)
    source_classification = Column(String(60), nullable=False, default="SYNTHETIC_DEMONSTRATION")
    feature_config_json = Column(Text, default="{}")
    training_params_json = Column(Text, default="{}")
    evaluation_metrics_json = Column(Text, default="{}")
    confusion_matrix_json = Column(Text, default="{}")
    artifact_path = Column(String(255), nullable=True)
    artifact_sha256 = Column(String(64), nullable=True)
    is_active = Column(Boolean, default=False, index=True)
    review_status = Column(String(40), default="STAGED")  # STAGED, APPROVED, ROLLED_BACK, RETIRED
    consent_policy_note = Column(Text, nullable=True)
    trained_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    trained_at = Column(DateTime(timezone=True), default=utc_now)


class MLExecutionRun(Base):
    """Idempotent audit log of ML training and batch inference runs (prevents concurrent duplicate runs)."""
    __tablename__ = "ml_execution_runs"

    ml_run_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    run_uuid = Column(String(64), unique=True, nullable=False, index=True)
    input_signature = Column(String(64), nullable=False, index=True)
    model_purpose = Column(String(60), nullable=False, index=True)
    source_classification = Column(String(60), nullable=False, default="SYNTHETIC_DEMONSTRATION")
    period_label = Column(String(40), nullable=True)
    status = Column(String(40), default="COMPLETED")  # RUNNING, COMPLETED, FAILED, SKIPPED_IDEMPOTENT
    records_evaluated = Column(Integer, default=0)
    summary_json = Column(Text, default="{}")
    error_message = Column(Text, nullable=True)
    triggered_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    started_at = Column(DateTime(timezone=True), default=utc_now)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class AdministrativeAnomaly(Base):
    """Unsupervised statistical & Isolation Forest anomalies (unusual patterns requiring review, never corruption proof)."""
    __tablename__ = "administrative_anomalies"

    anomaly_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    run_uuid = Column(String(64), nullable=True, index=True)
    anomaly_type = Column(String(80), nullable=False, index=True)  # UNUSUAL_PROCESSING_PATTERN, SPIKE_IN_DELAYS, VARIANCE_OUTLIER, COMPOSITE_MULTIDIM_ANOMALY
    detection_method = Column(String(60), nullable=False)  # ISOLATION_FOREST, IQR, MAD, ROBUST_ZSCORE
    office_name = Column(String(150), nullable=False)
    service_name = Column(String(150), nullable=False)
    department = Column(String(150), nullable=False)
    district = Column(String(100), nullable=False)
    period_label = Column(String(40), nullable=False, index=True)
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION", index=True)
    observed_value = Column(Float, nullable=True)
    baseline_value = Column(Float, nullable=True)
    deviation_magnitude = Column(Float, nullable=True)
    anomaly_score = Column(Float, nullable=True)
    sample_size = Column(Integer, default=0)
    feature_values_json = Column(Text, default="{}")
    explanation_text = Column(Text, nullable=False)
    recommended_action = Column(Text, nullable=False)
    limitations = Column(Text, nullable=False)
    review_status = Column(String(40), default="PENDING_REVIEW")
    model_version = Column(String(60), default="v1.0-stat")
    reviewed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)


# ==============================================================================
# PHASE 7 — FILE-MOVEMENT JOURNEY RECONSTRUCTION, BASELINES & RECOMMENDATIONS
# ==============================================================================

class WorkflowCalculationRun(Base):
    """Idempotent execution audit log for raw workflow event reconstruction and process mining."""
    __tablename__ = "workflow_calculation_runs"

    calc_run_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    run_uuid = Column(String(64), unique=True, nullable=False, index=True)
    input_signature = Column(String(64), nullable=False, index=True)
    source_classification = Column(String(60), nullable=False, default="SYNTHETIC_DEMONSTRATION", index=True)
    period_label = Column(String(40), nullable=True, index=True)
    status = Column(String(40), default="COMPLETED")
    files_reconstructed = Column(Integer, default=0)
    events_processed = Column(Integer, default=0)
    events_excluded_invalid = Column(Integer, default=0)
    summary_json = Column(Text, default="{}")
    triggered_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    started_at = Column(DateTime(timezone=True), default=utc_now)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class ReconstructedFileJourney(Base):
    """Persisted reconstructed file journeys & conformance verdicts derived from raw WorkflowEvent logs."""
    __tablename__ = "reconstructed_file_journeys"

    journey_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    calc_run_id = Column(Integer, ForeignKey("workflow_calculation_runs.calc_run_id", ondelete="SET NULL"), nullable=True)
    file_ref_pseudo = Column(String(100), nullable=False, index=True)
    workflow_code = Column(String(80), nullable=False, index=True)
    workflow_version = Column(String(40), default="1.0")
    service_name = Column(String(150), nullable=False)
    office_code = Column(String(50), nullable=True)
    office_name = Column(String(150), nullable=False)
    department = Column(String(150), nullable=False)
    district = Column(String(100), nullable=False)
    period_label = Column(String(40), nullable=False, index=True)
    source_classification = Column(String(60), nullable=False, default="SYNTHETIC_DEMONSTRATION", index=True)
    priority_category = Column(String(40), default="NORMAL")
    completion_status = Column(String(40), nullable=False)  # COMPLETED, PENDING_IN_STAGE, INCOMPLETE_LOG
    conformance_status = Column(String(40), nullable=False, index=True)  # CONFORMANT, APPROVED_EXCEPTION, POTENTIAL_DEVIATION, INCOMPLETE_EVENT_LOG, INSUFFICIENT_INFORMATION
    total_elapsed_days = Column(Float, default=0.0)
    active_processing_days = Column(Float, nullable=True)
    queue_wait_days = Column(Float, nullable=True)
    hold_days = Column(Float, default=0.0)
    rework_count = Column(Integer, default=0)
    transfer_count = Column(Integer, default=0)
    stage_occurrences_json = Column(Text, default="[]")
    conformance_findings_json = Column(Text, default="{}")
    data_quality_notes = Column(Text, nullable=True)
    calculated_at = Column(DateTime(timezone=True), default=utc_now)


class WorkflowStageBaseline(Base):
    """Comparable stage-level baselines grouping completed vs pending-censored observations separately."""
    __tablename__ = "workflow_stage_baselines"

    baseline_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    calc_run_id = Column(Integer, ForeignKey("workflow_calculation_runs.calc_run_id", ondelete="SET NULL"), nullable=True)
    service_name = Column(String(150), nullable=False, index=True)
    workflow_code = Column(String(80), nullable=False)
    workflow_version = Column(String(40), default="1.0")
    stage_id = Column(String(100), nullable=False, index=True)
    office_type = Column(String(80), nullable=False, default="ALL")
    period_label = Column(String(40), nullable=False, index=True)
    priority_category = Column(String(40), default="NORMAL")
    source_classification = Column(String(60), nullable=False, default="SYNTHETIC_DEMONSTRATION", index=True)
    observation_type = Column(String(30), default="COMPLETED")  # COMPLETED, PENDING_CENSORED
    sample_size = Column(Integer, default=0)
    mean_days = Column(Float, nullable=True)
    median_days = Column(Float, nullable=True)
    min_days = Column(Float, nullable=True)
    max_days = Column(Float, nullable=True)
    std_days = Column(Float, nullable=True)
    p75_days = Column(Float, nullable=True)
    p90_days = Column(Float, nullable=True)
    p95_days = Column(Float, nullable=True)
    iqr_days = Column(Float, nullable=True)
    mad_days = Column(Float, nullable=True)
    is_insufficient_sample = Column(Boolean, default=False)
    pending_count = Column(Integer, default=0)
    throughput_count = Column(Integer, default=0)
    wip_count = Column(Integer, default=0)
    calculated_at = Column(DateTime(timezone=True), default=utc_now)


class WorkflowRecommendation(Base):
    """Structured, evidence-grounded Module C process improvement recommendations."""
    __tablename__ = "workflow_recommendations"

    wf_rec_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    calc_run_id = Column(Integer, ForeignKey("workflow_calculation_runs.calc_run_id", ondelete="SET NULL"), nullable=True)
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION", index=True)
    period_label = Column(String(40), nullable=False, index=True)
    service_name = Column(String(150), nullable=False)
    stage_id = Column(String(100), nullable=False)
    office_scope = Column(String(150), nullable=False)
    recommendation_type = Column(String(80), nullable=False)
    finding_summary = Column(Text, nullable=False)
    measured_evidence = Column(Text, nullable=False)
    expected_objective = Column(Text, nullable=False)
    implementation_dependencies = Column(Text, nullable=False)
    legal_considerations = Column(Text, nullable=False)
    data_limitations = Column(Text, nullable=False)
    priority = Column(String(30), default="Moderate")
    created_at = Column(DateTime(timezone=True), default=utc_now)


# ==============================================================================
# PHASE 8 — INTEGRATED CROSS-MODULE GOVERNANCE INTELLIGENCE & INTERVENTIONS
# ==============================================================================

class GovernanceAssessment(Base):
    """Cached content-signature-validated cross-module assessment (Modules A + B + C)."""
    __tablename__ = "governance_assessments"

    assessment_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    assessment_uuid = Column(String(64), unique=True, nullable=False, index=True)
    input_signature = Column(String(64), nullable=False, index=True)
    office_code = Column(String(50), nullable=True, index=True)
    office_name = Column(String(150), nullable=False)
    service_name = Column(String(150), nullable=False, index=True)
    department = Column(String(150), nullable=False)
    period_label = Column(String(40), nullable=False, index=True)
    source_classification = Column(String(60), nullable=False, default="SYNTHETIC_DEMONSTRATION", index=True)
    workflow_version = Column(String(40), nullable=True)
    authorization_tier = Column(String(40), nullable=False, default="OVERSIGHT_STANDARD")
    available_modules_json = Column(Text, default="[]")
    missing_modules_json = Column(Text, default="[]")
    evidence_coverage_pct = Column(Float, default=0.0)
    compatibility_status = Column(String(40), default="COMPATIBLE")  # COMPATIBLE, PARTIAL_COMPATIBLE, INCOMPATIBLE, INSUFFICIENT_DATA
    findings_json = Column(Text, default="[]")
    correlations_json = Column(Text, default="{}")
    prioritized_score = Column(Float, default=0.0)
    data_quality_warnings_json = Column(Text, default="[]")
    computed_at = Column(DateTime(timezone=True), default=utc_now)


class GovernanceEvidenceSnapshot(Base):
    """Standardized cross-module evidence object with full provenance and authorization metadata."""
    __tablename__ = "governance_evidence_snapshots"

    evidence_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    evidence_uid = Column(String(64), unique=True, nullable=False, index=True)
    assessment_id = Column(Integer, ForeignKey("governance_assessments.assessment_id", ondelete="CASCADE"), nullable=True)
    originating_module = Column(String(30), nullable=False, index=True)  # MODULE_A, MODULE_B, MODULE_C, RAG
    metric_type = Column(String(80), nullable=False)
    office_code = Column(String(50), nullable=True)
    service_name = Column(String(150), nullable=False)
    period_label = Column(String(40), nullable=False)
    value_float = Column(Float, nullable=True)
    value_text = Column(String(200), nullable=True)
    unit = Column(String(40), default="ratio")
    sample_size = Column(Integer, default=0)
    evidence_coverage_pct = Column(Float, default=100.0)
    dataset_version = Column(String(60), default="v1.0")
    source_classification = Column(String(60), nullable=False, default="SYNTHETIC_DEMONSTRATION")
    calculation_method = Column(String(120), nullable=False)
    model_version = Column(String(60), nullable=True)
    workflow_version = Column(String(40), nullable=True)
    source_reference = Column(String(255), nullable=True)
    data_limitations = Column(Text, nullable=True)
    authorization_scope = Column(String(60), nullable=False, default="OVERSIGHT_STANDARD")
    calculated_at = Column(DateTime(timezone=True), default=utc_now)


class GovernanceIntervention(Base):
    """Lightweight administrative decision-support intervention tracker (never implies live government policy implementation)."""
    __tablename__ = "governance_interventions"

    intervention_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    intervention_code = Column(String(64), unique=True, nullable=False, index=True)
    recommendation_ref = Column(String(100), nullable=True)
    associated_findings = Column(Text, nullable=False)
    proposed_intervention = Column(Text, nullable=False)
    affected_office = Column(String(150), nullable=False)
    affected_service = Column(String(150), nullable=False)
    review_status = Column(String(40), default="PROPOSED", index=True)  # PROPOSED, UNDER_REVIEW, APPROVED_FOR_PILOT, IMPLEMENTATION_IN_PROGRESS, IMPLEMENTED, REJECTED, FOLLOW_UP_REQUIRED
    responsible_role = Column(String(120), nullable=False)
    target_review_date = Column(String(20), nullable=True)
    baseline_period = Column(String(40), nullable=True)
    baseline_metrics_json = Column(Text, default="{}")
    followup_period = Column(String(40), nullable=True)
    followup_metrics_json = Column(Text, default="{}")
    review_notes = Column(Text, nullable=True)
    source_classification = Column(String(60), default="SYNTHETIC_DEMONSTRATION")
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class GovernanceReportRecord(Base):
    """Audit log and metadata for generated PDF/DOCX governance intelligence assessments."""
    __tablename__ = "governance_reports"

    report_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    report_uuid = Column(String(64), unique=True, nullable=False, index=True)
    report_type = Column(String(80), nullable=False)
    title = Column(String(255), nullable=False)
    period_label = Column(String(40), nullable=False)
    filters_json = Column(Text, default="{}")
    source_classification = Column(String(60), nullable=False)
    file_format = Column(String(20), nullable=False)  # pdf, docx
    authorization_scope = Column(String(60), nullable=False)
    generated_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    generated_at = Column(DateTime(timezone=True), default=utc_now)


# ==============================================================================
# PHASE 9 — PRIVACY REQUESTS, RETENTION POLICIES & SECURITY INCIDENT READINESS
# ==============================================================================

class PrivacyRequest(Base):
    """Citizen DPDP-oriented personal data export, correction, or erasure request ledger."""
    __tablename__ = "privacy_requests"

    request_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    request_uuid = Column(String(64), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    request_type = Column(String(40), nullable=False, index=True)  # DATA_EXPORT, ACCOUNT_DELETION, DATA_CORRECTION
    status = Column(String(40), default="SUBMITTED", index=True)  # SUBMITTED, UNDER_REVIEW, COMPLETED, RETAINED_BY_POLICY, REJECTED
    details_json = Column(Text, default="{}")
    admin_notes = Column(Text, nullable=True)
    requested_at = Column(DateTime(timezone=True), default=utc_now)
    resolved_at = Column(DateTime(timezone=True), nullable=True)


class RetentionPolicy(Base):
    """Configurable retention schedule supporting dry-run cleanup reports (never auto-deletes during dev)."""
    __tablename__ = "retention_policies"

    policy_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    category_code = Column(String(60), unique=True, nullable=False, index=True)
    category_name = Column(String(150), nullable=False)
    retention_days = Column(Integer, nullable=False, default=90)
    deletion_method = Column(String(80), nullable=False, default="SOFT_ARCHIVE_OR_PURGE")
    policy_basis = Column(Text, nullable=False)
    auto_delete_enabled = Column(Boolean, default=False)
    last_dry_run_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class SecurityIncidentRecord(Base):
    """Security incident readiness & containment tracking log."""
    __tablename__ = "security_incidents"

    incident_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    incident_code = Column(String(64), unique=True, nullable=False, index=True)
    severity = Column(String(20), nullable=False, default="MEDIUM", index=True)  # LOW, MEDIUM, HIGH, CRITICAL
    category = Column(String(80), nullable=False)
    summary = Column(Text, nullable=False)
    affected_scope = Column(String(200), nullable=False)
    status = Column(String(40), default="OPEN", index=True)  # OPEN, CONTAINED, INVESTIGATING, RESOLVED
    containment_actions = Column(Text, nullable=True)
    reported_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
