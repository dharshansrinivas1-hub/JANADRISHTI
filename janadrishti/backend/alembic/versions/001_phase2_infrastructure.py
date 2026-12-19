"""Phase 2 database and dataset infrastructure

Revision ID: 001_phase2_infra
Revises:
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "001_phase2_infra"
down_revision = None
branch_labels = None
depends_on = None


def _table_exists(inspector, name: str) -> bool:
    return name in inspector.get_table_names()


def _col_exists(inspector, table: str, col: str) -> bool:
    if not _table_exists(inspector, table):
        return False
    return col in {c["name"] for c in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if not _table_exists(inspector, "offices"):
        op.create_table(
            "offices",
            sa.Column("office_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("office_code", sa.String(length=50), nullable=False),
            sa.Column("office_name", sa.String(length=200), nullable=False),
            sa.Column("department_id", sa.Integer(), nullable=True),
            sa.Column("department_name", sa.String(length=150), nullable=False),
            sa.Column("district", sa.String(length=100), nullable=False),
            sa.Column("jurisdiction", sa.String(length=150), nullable=True),
            sa.Column("office_type", sa.String(length=80), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=True),
            sa.Column("source_classification", sa.String(length=60), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("office_id"),
            sa.UniqueConstraint("office_code"),
        )
        op.create_index("ix_offices_district", "offices", ["district"])

    if not _table_exists(inspector, "dataset_imports"):
        op.create_table(
            "dataset_imports",
            sa.Column("import_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("import_uuid", sa.String(length=64), nullable=False),
            sa.Column("dataset_category", sa.String(length=80), nullable=False),
            sa.Column("source_classification", sa.String(length=60), nullable=False),
            sa.Column("dataset_name", sa.String(length=200), nullable=False),
            sa.Column("source_reference", sa.String(length=300), nullable=True),
            sa.Column("authorization_note", sa.Text(), nullable=True),
            sa.Column("file_name", sa.String(length=200), nullable=False),
            sa.Column("file_format", sa.String(length=20), nullable=False),
            sa.Column("file_sha256", sa.String(length=64), nullable=False),
            sa.Column("dataset_version", sa.String(length=40), nullable=True),
            sa.Column("uploaded_by", sa.Integer(), nullable=True),
            sa.Column("validation_status", sa.String(length=40), nullable=True),
            sa.Column("total_rows", sa.Integer(), nullable=True),
            sa.Column("accepted_count", sa.Integer(), nullable=True),
            sa.Column("rejected_count", sa.Integer(), nullable=True),
            sa.Column("duplicate_count", sa.Integer(), nullable=True),
            sa.Column("pii_redacted_count", sa.Integer(), nullable=True),
            sa.Column("import_status", sa.String(length=40), nullable=True),
            sa.Column("preview_payload_json", sa.Text(), nullable=True),
            sa.Column("rejected_rows_json", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("import_id"),
            sa.UniqueConstraint("import_uuid"),
        )

    if not _table_exists(inspector, "service_transactions"):
        op.create_table(
            "service_transactions",
            sa.Column("transaction_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("application_ref_pseudo", sa.String(length=100), nullable=False),
            sa.Column("service_id", sa.Integer(), nullable=True),
            sa.Column("service_code", sa.String(length=60), nullable=True),
            sa.Column("office_id", sa.Integer(), nullable=True),
            sa.Column("office_code", sa.String(length=50), nullable=True),
            sa.Column("application_date", sa.String(length=20), nullable=False),
            sa.Column("applicable_deadline_days", sa.Integer(), nullable=True),
            sa.Column("expected_completion_date", sa.String(length=20), nullable=True),
            sa.Column("completion_date", sa.String(length=20), nullable=True),
            sa.Column("application_status", sa.String(length=50), nullable=False),
            sa.Column("processing_duration_days", sa.Integer(), nullable=True),
            sa.Column("sla_breached", sa.Boolean(), nullable=True),
            sa.Column("verified_rule_ref", sa.String(length=120), nullable=True),
            sa.Column("source_classification", sa.String(length=60), nullable=True),
            sa.Column("import_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("transaction_id"),
            sa.UniqueConstraint("application_ref_pseudo"),
        )

    if not _table_exists(inspector, "workflow_definitions"):
        op.create_table(
            "workflow_definitions",
            sa.Column("workflow_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("workflow_code", sa.String(length=80), nullable=False),
            sa.Column("service_id", sa.Integer(), nullable=True),
            sa.Column("service_name", sa.String(length=200), nullable=False),
            sa.Column("workflow_version", sa.String(length=40), nullable=True),
            sa.Column("effective_date", sa.String(length=20), nullable=False),
            sa.Column("mandatory_stages_json", sa.Text(), nullable=False),
            sa.Column("optional_stages_json", sa.Text(), nullable=False),
            sa.Column("permitted_transitions_json", sa.Text(), nullable=False),
            sa.Column("expected_durations_json", sa.Text(), nullable=False),
            sa.Column("authorized_exceptions_json", sa.Text(), nullable=False),
            sa.Column("source_classification", sa.String(length=60), nullable=True),
            sa.Column("import_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("workflow_id"),
            sa.UniqueConstraint("workflow_code"),
        )

    if not _table_exists(inspector, "workflow_events"):
        op.create_table(
            "workflow_events",
            sa.Column("event_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("file_ref_pseudo", sa.String(length=100), nullable=False),
            sa.Column("workflow_id", sa.Integer(), nullable=True),
            sa.Column("workflow_code", sa.String(length=80), nullable=False),
            sa.Column("stage_id", sa.String(length=100), nullable=False),
            sa.Column("stage_order", sa.Integer(), nullable=True),
            sa.Column("event_timestamp", sa.String(length=40), nullable=False),
            sa.Column("entry_timestamp", sa.String(length=40), nullable=False),
            sa.Column("exit_timestamp", sa.String(length=40), nullable=True),
            sa.Column("officer_role", sa.String(length=120), nullable=True),
            sa.Column("exception_ref", sa.String(length=120), nullable=True),
            sa.Column("office_id", sa.Integer(), nullable=True),
            sa.Column("office_code", sa.String(length=50), nullable=True),
            sa.Column("source_classification", sa.String(length=60), nullable=True),
            sa.Column("import_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("event_id"),
        )

    if not _table_exists(inspector, "complaint_classifications"):
        op.create_table(
            "complaint_classifications",
            sa.Column("classification_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("grievance_ref_pseudo", sa.String(length=100), nullable=False),
            sa.Column("grievance_id", sa.Integer(), nullable=True),
            sa.Column("predicted_category", sa.String(length=120), nullable=False),
            sa.Column("confidence_score", sa.Float(), nullable=True),
            sa.Column("model_version", sa.String(length=60), nullable=True),
            sa.Column("review_status", sa.String(length=40), nullable=True),
            sa.Column("classified_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("classification_id"),
        )

    if not _table_exists(inspector, "complaint_clusters"):
        op.create_table(
            "complaint_clusters",
            sa.Column("cluster_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("cluster_code", sa.String(length=80), nullable=False),
            sa.Column("cluster_summary", sa.Text(), nullable=False),
            sa.Column("grievance_refs_json", sa.Text(), nullable=False),
            sa.Column("member_count", sa.Integer(), nullable=True),
            sa.Column("clustering_algorithm", sa.String(length=80), nullable=False),
            sa.Column("model_version", sa.String(length=60), nullable=True),
            sa.Column("evaluation_metadata_json", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("cluster_id"),
            sa.UniqueConstraint("cluster_code"),
        )

    if not _table_exists(inspector, "consent_records"):
        op.create_table(
            "consent_records",
            sa.Column("consent_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("purpose", sa.String(length=120), nullable=False),
            sa.Column("consent_version", sa.String(length=30), nullable=True),
            sa.Column("granted", sa.Boolean(), nullable=True),
            sa.Column("processing_permissions_json", sa.Text(), nullable=True),
            sa.Column("granted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("consent_id"),
        )

    if not _table_exists(inspector, "knowledge_documents"):
        op.create_table(
            "knowledge_documents",
            sa.Column("doc_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("doc_code", sa.String(length=80), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("issuing_authority", sa.String(length=200), nullable=False),
            sa.Column("official_source_url", sa.String(length=500), nullable=True),
            sa.Column("document_version", sa.String(length=40), nullable=True),
            sa.Column("effective_date", sa.String(length=20), nullable=True),
            sa.Column("verification_status", sa.String(length=50), nullable=True),
            sa.Column("document_hash", sa.String(length=64), nullable=False),
            sa.Column("language", sa.String(length=30), nullable=True),
            sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("doc_id"),
            sa.UniqueConstraint("doc_code"),
        )

    if not _table_exists(inspector, "knowledge_chunks"):
        op.create_table(
            "knowledge_chunks",
            sa.Column("chunk_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("doc_id", sa.Integer(), nullable=False),
            sa.Column("chunk_index", sa.Integer(), nullable=False),
            sa.Column("section_identifier", sa.String(length=120), nullable=True),
            sa.Column("page_reference", sa.String(length=40), nullable=True),
            sa.Column("language", sa.String(length=30), nullable=True),
            sa.Column("chunk_text", sa.Text(), nullable=False),
            sa.Column("embedding_json", sa.Text(), nullable=True),
            sa.Column("retrieval_metadata_json", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("chunk_id"),
        )

    for tbl, default_src in [
        ("grievances", "CONSENTED_CITIZEN_DATA"),
        ("rti_requests", "CONSENTED_CITIZEN_DATA"),
        ("transparency_indicators", "SYNTHETIC_DEMONSTRATION"),
    ]:
        if _table_exists(inspector, tbl):
            with op.batch_alter_table(tbl) as batch_op:
                if not _col_exists(inspector, tbl, "source_classification"):
                    batch_op.add_column(sa.Column("source_classification", sa.String(length=60), server_default=default_src))
                if not _col_exists(inspector, tbl, "import_id"):
                    batch_op.add_column(sa.Column("import_id", sa.Integer(), nullable=True))
                if not _col_exists(inspector, tbl, "office_id"):
                    batch_op.add_column(sa.Column("office_id", sa.Integer(), nullable=True))


def downgrade() -> None:
    for tbl in ["transparency_indicators", "rti_requests", "grievances"]:
        with op.batch_alter_table(tbl) as batch_op:
            for col in ["office_id", "import_id", "source_classification"]:
                try:
                    batch_op.drop_column(col)
                except Exception:
                    pass

    for tbl in [
        "knowledge_chunks",
        "knowledge_documents",
        "consent_records",
        "complaint_clusters",
        "complaint_classifications",
        "workflow_events",
        "workflow_definitions",
        "service_transactions",
        "dataset_imports",
        "offices",
    ]:
        try:
            op.drop_table(tbl)
        except Exception:
            pass
