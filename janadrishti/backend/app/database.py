import re
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import settings

# Adjust sqlite database URL for relative path checks
connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL, connect_args=connect_args
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _add_missing_columns(conn, existing_cols: set, table_name: str, specs: list[tuple[str, str]]):
    if not _IDENT_RE.match(table_name):
        raise ValueError(f"Unsafe table identifier: {table_name}")
    for col_name, col_def in specs:
        if not _IDENT_RE.match(col_name):
            raise ValueError(f"Unsafe column identifier: {col_name}")
        if col_name not in existing_cols:
            conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}"))


def ensure_schema_upgrades(target_engine=None):
    """Safely add new optional columns to existing tables without destructive migrations."""
    eng = target_engine or engine
    inspector = inspect(eng)
    existing_tables = inspector.get_table_names()

    with eng.begin() as conn:
        if "users" in existing_tables:
            u_cols = {c["name"] for c in inspector.get_columns("users")}
            _add_missing_columns(conn, u_cols, "users", [
                ("file_analytics_authorized", "BOOLEAN DEFAULT 0"),
                ("token_valid_after_ts", "FLOAT"),
                ("mobile_number", "VARCHAR(20)"),
                ("must_change_password", "BOOLEAN DEFAULT 0"),
            ])
            conn.execute(
                text(
                    "UPDATE users SET file_analytics_authorized = 1 "
                    "WHERE email = 'officer@sakala.gov.in' AND role = 'OFFICER'"
                )
            )
            # Audit before enforcing unique case-insensitive email index (never delete or merge automatically)
            dup_rows = conn.execute(
                text(
                    "SELECT LOWER(TRIM(email)) AS norm, COUNT(*) AS cnt "
                    "FROM users GROUP BY LOWER(TRIM(email)) HAVING COUNT(*) > 1"
                )
            ).fetchall()
            if not dup_rows:
                dialect_name = eng.dialect.name
                if dialect_name == "sqlite":
                    conn.execute(
                        text(
                            "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email_normalized "
                            "ON users (LOWER(TRIM(email)))"
                        )
                    )
                    conn.execute(
                        text(
                            "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_mobile_number "
                            "ON users (mobile_number) WHERE mobile_number IS NOT NULL"
                        )
                    )
                else:
                    idx_names = {idx.get("name") for idx in inspector.get_indexes("users")}
                    if "uq_users_mobile_number" not in idx_names:
                        conn.execute(text("CREATE UNIQUE INDEX uq_users_mobile_number ON users (mobile_number)"))

        if "grievances" in existing_tables:
            g_cols = {c["name"] for c in inspector.get_columns("grievances")}
            _add_missing_columns(conn, g_cols, "grievances", [
                ("acknowledgment_number", "VARCHAR(100)"),
                ("is_anonymized_consented", "BOOLEAN DEFAULT 0"),
                ("subject", "VARCHAR(255)"),
                ("complaint_category", "VARCHAR(100)"),
                ("department", "VARCHAR(150)"),
                ("recipient_authority", "VARCHAR(200)"),
                ("document_language", "VARCHAR(60) DEFAULT 'English'"),
                ("application_number", "VARCHAR(100)"),
                ("submitted_at", "VARCHAR(30)"),
                ("escalation_info", "TEXT"),
                ("consent_id", "INTEGER"),
                ("application_id", "INTEGER"),
                ("routing_mechanism", "VARCHAR(60)"),
                ("followup_notes", "TEXT"),
                ("supporting_doc_refs", "TEXT"),
                ("resolution_summary", "TEXT"),
                ("status_history_json", "TEXT DEFAULT '[]'"),
                ("revision_history_json", "TEXT DEFAULT '[]'"),
                ("source_classification", "VARCHAR(60) DEFAULT 'CONSENTED_CITIZEN_DATA'"),
                ("import_id", "INTEGER"),
                ("office_id", "INTEGER"),
                ("office_code", "VARCHAR(50)"),
                ("updated_at", "DATETIME"),
            ])

        if "rti_requests" in existing_tables:
            r_cols = {c["name"] for c in inspector.get_columns("rti_requests")}
            _add_missing_columns(conn, r_cols, "rti_requests", [
                ("applicant_name", "VARCHAR(150)"),
                ("public_authority", "VARCHAR(200)"),
                ("pio_details", "VARCHAR(255)"),
                ("subject", "VARCHAR(255)"),
                ("information_items_json", "TEXT"),
                ("time_period", "VARCHAR(150)"),
                ("file_reference_number", "VARCHAR(100)"),
                ("delivery_mode", "VARCHAR(80) DEFAULT 'Electronic / Portal & Email'"),
                ("document_language", "VARCHAR(60) DEFAULT 'English'"),
                ("acknowledgment_number", "VARCHAR(100)"),
                ("submitted_at", "VARCHAR(30)"),
                ("response_deadline", "VARCHAR(30)"),
                ("response_received", "TEXT"),
                ("appeal_info", "TEXT"),
                ("application_id", "INTEGER"),
                ("response_received_at", "VARCHAR(30)"),
                ("partial_response_notes", "TEXT"),
                ("rejection_reason", "TEXT"),
                ("is_first_appeal", "BOOLEAN DEFAULT 0"),
                ("deadline_rule_verified", "BOOLEAN DEFAULT 0"),
                ("rti_category", "VARCHAR(60)"),
                ("classification_provenance", "VARCHAR(80)"),
                ("status_history_json", "TEXT DEFAULT '[]'"),
                ("revision_history_json", "TEXT DEFAULT '[]'"),
                ("source_classification", "VARCHAR(60) DEFAULT 'CONSENTED_CITIZEN_DATA'"),
                ("import_id", "INTEGER"),
                ("office_id", "INTEGER"),
                ("office_code", "VARCHAR(50)"),
                ("updated_at", "DATETIME"),
            ])

        if "service_applications" in existing_tables:
            sa_cols = {c["name"] for c in inspector.get_columns("service_applications")}
            _add_missing_columns(conn, sa_cols, "service_applications", [
                ("office_name", "VARCHAR(180)"),
                ("actual_completion_date", "VARCHAR(20)"),
                ("related_grievance_id", "INTEGER"),
                ("related_rti_id", "INTEGER"),
                ("deadline_basis", "TEXT"),
            ])

        if "workflow_definitions" in existing_tables:
            wd_cols = {c["name"] for c in inspector.get_columns("workflow_definitions")}
            _add_missing_columns(conn, wd_cols, "workflow_definitions", [
                ("stage_digitization_json", "TEXT DEFAULT '{}'"),
            ])

        if "transparency_indicators" in existing_tables:
            ti_cols = {c["name"] for c in inspector.get_columns("transparency_indicators")}
            _add_missing_columns(conn, ti_cols, "transparency_indicators", [
                ("source_classification", "VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION'"),
                ("import_id", "INTEGER"),
                ("office_id", "INTEGER"),
                ("office_code", "VARCHAR(50)"),
                ("service_code", "VARCHAR(60)"),
                ("source_dataset_ids_json", "TEXT DEFAULT '[]'"),
                ("config_version", "VARCHAR(40) DEFAULT 'v1.0-default'"),
                ("breach_numerator", "INTEGER"),
                ("breach_denominator", "INTEGER"),
                ("breach_excluded_count", "INTEGER DEFAULT 0"),
                ("breach_raw_rate", "FLOAT"),
                ("breach_status", "VARCHAR(40) DEFAULT 'AVAILABLE'"),
                ("complaint_numerator", "INTEGER"),
                ("complaint_denominator", "INTEGER"),
                ("complaint_raw_density", "FLOAT"),
                ("complaint_status", "VARCHAR(40) DEFAULT 'AVAILABLE'"),
                ("rti_numerator", "INTEGER"),
                ("rti_denominator", "INTEGER"),
                ("rti_raw_share", "FLOAT"),
                ("rti_status", "VARCHAR(40) DEFAULT 'AVAILABLE'"),
                ("digitization_manual_count", "FLOAT"),
                ("digitization_partial_count", "INTEGER"),
                ("digitization_total_stages", "INTEGER"),
                ("digitization_raw_gap", "FLOAT"),
                ("digitization_status", "VARCHAR(40) DEFAULT 'AVAILABLE'"),
                ("variance_raw_cv", "FLOAT"),
                ("variance_mean_days", "FLOAT"),
                ("variance_std_days", "FLOAT"),
                ("variance_iqr_days", "FLOAT"),
                ("variance_sample_size", "INTEGER"),
                ("variance_outlier_count", "INTEGER DEFAULT 0"),
                ("variance_status", "VARCHAR(40) DEFAULT 'AVAILABLE'"),
                ("evidence_coverage_pct", "FLOAT DEFAULT 100.0"),
                ("calculated_at", "DATETIME"),
            ])

        if "transparency_scores" in existing_tables:
            ts_cols = {c["name"] for c in inspector.get_columns("transparency_scores")}
            _add_missing_columns(conn, ts_cols, "transparency_scores", [
                ("office_id", "INTEGER"),
                ("service_id", "INTEGER"),
                ("indicator_details_json", "TEXT DEFAULT '{}'"),
                ("evidence_coverage_pct", "FLOAT DEFAULT 100.0"),
                ("sample_size", "INTEGER DEFAULT 0"),
                ("is_provisional", "BOOLEAN DEFAULT 0"),
                ("config_version", "VARCHAR(40) DEFAULT 'v1.0-default'"),
                ("source_classification", "VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION'"),
                ("source_dataset_ids_json", "TEXT DEFAULT '[]'"),
            ])

        if "complaint_classifications" in existing_tables:
            cc_cols = {c["name"] for c in inspector.get_columns("complaint_classifications")}
            _add_missing_columns(conn, cc_cols, "complaint_classifications", [
                ("secondary_tags_json", "TEXT DEFAULT '[]'"),
                ("alternative_categories_json", "TEXT DEFAULT '[]'"),
                ("language", "VARCHAR(20) DEFAULT 'en'"),
                ("source_classification", "VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION'"),
                ("period_label", "VARCHAR(40)"),
                ("human_corrected_category", "VARCHAR(120)"),
                ("reviewed_by", "INTEGER"),
                ("reviewed_at", "DATETIME"),
                ("review_notes", "TEXT"),
            ])

        if "complaint_clusters" in existing_tables:
            cl_cols = {c["name"] for c in inspector.get_columns("complaint_clusters")}
            _add_missing_columns(conn, cl_cols, "complaint_clusters", [
                ("period_label", "VARCHAR(40)"),
                ("source_classification", "VARCHAR(60) DEFAULT 'SYNTHETIC_DEMONSTRATION'"),
                ("dominant_categories_json", "TEXT DEFAULT '[]'"),
                ("service_categories_json", "TEXT DEFAULT '[]'"),
                ("office_groups_json", "TEXT DEFAULT '[]'"),
                ("representative_themes_json", "TEXT DEFAULT '[]'"),
                ("cohesion_score", "FLOAT"),
                ("growth_delta_pct", "FLOAT"),
                ("is_small_sample_suppressed", "BOOLEAN DEFAULT 0"),
            ])

        if "knowledge_documents" in existing_tables:
            kd_cols = {c["name"] for c in inspector.get_columns("knowledge_documents")}
            _add_missing_columns(conn, kd_cols, "knowledge_documents", [
                ("document_category", "VARCHAR(80) DEFAULT 'sakala_rule'"),
                ("department", "VARCHAR(150)"),
                ("service_name", "VARCHAR(180)"),
                ("publication_date", "VARCHAR(20)"),
                ("expiry_or_superseded_date", "VARCHAR(20)"),
                ("superseded_by_doc_id", "INTEGER"),
                ("uploaded_by", "INTEGER"),
                ("source_classification", "VARCHAR(60) DEFAULT 'VERIFIED_PUBLIC_GOVERNMENT'"),
                ("ocr_used", "BOOLEAN DEFAULT 0"),
                ("ocr_quality_status", "VARCHAR(60) DEFAULT 'NOT_NEEDED'"),
                ("ingestion_error", "TEXT"),
                ("chunk_count", "INTEGER DEFAULT 0"),
                ("embedding_model", "VARCHAR(80)"),
                ("embedding_status", "VARCHAR(40) DEFAULT 'PENDING'"),
            ])

        if "knowledge_chunks" in existing_tables:
            kc_cols = {c["name"] for c in inspector.get_columns("knowledge_chunks")}
            _add_missing_columns(conn, kc_cols, "knowledge_chunks", [
                ("department", "VARCHAR(150)"),
                ("service_name", "VARCHAR(180)"),
                ("document_category", "VARCHAR(80)"),
                ("verification_status", "VARCHAR(50) DEFAULT 'PENDING_VERIFICATION'"),
                ("effective_date", "VARCHAR(20)"),
                ("token_count", "INTEGER DEFAULT 0"),
                ("embedding_model", "VARCHAR(80)"),
                ("embedding_dim", "INTEGER DEFAULT 0"),
                ("chunk_hash", "VARCHAR(64)"),
            ])

        if "workflow_definitions" in existing_tables:
            wd_cols = {c["name"] for c in inspector.get_columns("workflow_definitions")}
            _add_missing_columns(conn, wd_cols, "workflow_definitions", [
                ("superseded_date", "VARCHAR(20)"),
                ("conditional_stages_json", "TEXT DEFAULT '{}'"),
                ("parallel_stages_json", "TEXT DEFAULT '[]'"),
                ("alternative_paths_json", "TEXT DEFAULT '[]'"),
                ("rework_loops_json", "TEXT DEFAULT '[]'"),
                ("approval_dependencies_json", "TEXT DEFAULT '{}'"),
                ("discretionary_stages_json", "TEXT DEFAULT '[]'"),
                ("working_day_rule", "VARCHAR(40) DEFAULT 'CALENDAR_DAYS'"),
                ("priority_categories_json", "TEXT DEFAULT '[\"NORMAL\",\"PRIORITY\",\"EMERGENCY\",\"STATUTORY_EXEMPT\"]'"),
                ("source_reference", "VARCHAR(255)"),
            ])

        if "workflow_events" in existing_tables:
            we_cols = {c["name"] for c in inspector.get_columns("workflow_events")}
            _add_missing_columns(conn, we_cols, "workflow_events", [
                ("event_uid", "VARCHAR(100)"),
                ("application_ref_pseudo", "VARCHAR(100)"),
                ("department", "VARCHAR(150)"),
                ("service_name", "VARCHAR(150)"),
                ("workflow_version", "VARCHAR(40) DEFAULT '1.0'"),
                ("stage_name", "VARCHAR(150)"),
                ("stage_occurrence", "INTEGER DEFAULT 1"),
                ("event_type", "VARCHAR(50) DEFAULT 'STAGE_TRANSITION'"),
                ("assignment_timestamp", "VARCHAR(40)"),
                ("work_start_timestamp", "VARCHAR(40)"),
                ("completion_timestamp", "VARCHAR(40)"),
                ("transfer_to_desk", "VARCHAR(120)"),
                ("rework_reason", "VARCHAR(255)"),
                ("hold_reason", "VARCHAR(255)"),
                ("hold_type", "VARCHAR(60)"),
                ("priority_category", "VARCHAR(40) DEFAULT 'NORMAL'"),
                ("event_provenance", "VARCHAR(80) DEFAULT 'DATASET_IMPORT'"),
            ])

        if "translation_settings" in existing_tables:
            ts_pref_cols = {c["name"] for c in inspector.get_columns("translation_settings")}
            _add_missing_columns(conn, ts_pref_cols, "translation_settings", [
                ("pending_overrides_json", "TEXT DEFAULT '{}'"),
            ])

        if "conversation_messages" in existing_tables:
            _sanitize_legacy_conversation_records(conn)


_LEGACY_SQL_RE = re.compile(r"\bSELECT\b[\s\S]{1,200}\bFROM\b[\s\S]{0,120}", re.IGNORECASE)
_LEGACY_SECRET_RE = re.compile(r"(AIza[0-9A-Za-z\-_]{20,}|mysql\+?pymysql://[^\s\"']+|\b(?:citizen123|officer123|admin123)\b)")


def _sanitize_legacy_conversation_records(conn) -> None:
    """Safely scrub any legacy saved conversation text containing raw SQL or exposed demo defaults."""
    rows = conn.execute(text("SELECT message_id, content, metadata_json FROM conversation_messages")).fetchall()
    for mid, content, meta_json in rows:
        new_content = content
        new_meta = meta_json
        changed = False
        if content and (_LEGACY_SQL_RE.search(content) or _LEGACY_SECRET_RE.search(content)):
            new_content = _LEGACY_SECRET_RE.sub("[Redacted credential]", _LEGACY_SQL_RE.sub("[Redacted internal query]", content))
            changed = changed or (new_content != content)
        if meta_json and (_LEGACY_SQL_RE.search(meta_json) or _LEGACY_SECRET_RE.search(meta_json)):
            new_meta = _LEGACY_SECRET_RE.sub("[Redacted]", _LEGACY_SQL_RE.sub("[Redacted]", meta_json))
            changed = changed or (new_meta != meta_json)
        if changed:
            conn.execute(
                text("UPDATE conversation_messages SET content = :c, metadata_json = :m WHERE message_id = :mid"),
                {"c": new_content, "m": new_meta, "mid": mid},
            )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
