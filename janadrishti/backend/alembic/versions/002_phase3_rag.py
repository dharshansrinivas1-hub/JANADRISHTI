"""Phase 3 Verified RAG Knowledge Document & Chunk extensions

Revision ID: 002_phase3_rag
Revises: 001_phase2_infra
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "002_phase3_rag"
down_revision = "001_phase2_infra"
branch_labels = None
depends_on = None


def _col_exists(inspector, table: str, col: str) -> bool:
    if table not in inspector.get_table_names():
        return False
    return col in {c["name"] for c in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    doc_cols = [
        ("document_category", sa.Column("document_category", sa.String(length=80), server_default="sakala_rule")),
        ("department", sa.Column("department", sa.String(length=150), nullable=True)),
        ("service_name", sa.Column("service_name", sa.String(length=180), nullable=True)),
        ("publication_date", sa.Column("publication_date", sa.String(length=20), nullable=True)),
        ("expiry_or_superseded_date", sa.Column("expiry_or_superseded_date", sa.String(length=20), nullable=True)),
        ("superseded_by_doc_id", sa.Column("superseded_by_doc_id", sa.Integer(), nullable=True)),
        ("uploaded_by", sa.Column("uploaded_by", sa.Integer(), nullable=True)),
        ("source_classification", sa.Column("source_classification", sa.String(length=60), server_default="VERIFIED_PUBLIC_GOVERNMENT")),
        ("ocr_used", sa.Column("ocr_used", sa.Boolean(), server_default=sa.false())),
        ("ocr_quality_status", sa.Column("ocr_quality_status", sa.String(length=60), server_default="NOT_NEEDED")),
        ("ingestion_error", sa.Column("ingestion_error", sa.Text(), nullable=True)),
        ("chunk_count", sa.Column("chunk_count", sa.Integer(), server_default="0")),
        ("embedding_model", sa.Column("embedding_model", sa.String(length=80), nullable=True)),
        ("embedding_status", sa.Column("embedding_status", sa.String(length=40), server_default="PENDING")),
    ]
    with op.batch_alter_table("knowledge_documents") as batch_op:
        for name, col in doc_cols:
            if not _col_exists(inspector, "knowledge_documents", name):
                batch_op.add_column(col)

    chunk_cols = [
        ("department", sa.Column("department", sa.String(length=150), nullable=True)),
        ("service_name", sa.Column("service_name", sa.String(length=180), nullable=True)),
        ("document_category", sa.Column("document_category", sa.String(length=80), nullable=True)),
        ("verification_status", sa.Column("verification_status", sa.String(length=50), server_default="PENDING_VERIFICATION")),
        ("effective_date", sa.Column("effective_date", sa.String(length=20), nullable=True)),
        ("token_count", sa.Column("token_count", sa.Integer(), server_default="0")),
        ("embedding_model", sa.Column("embedding_model", sa.String(length=80), nullable=True)),
        ("embedding_dim", sa.Column("embedding_dim", sa.Integer(), server_default="0")),
        ("chunk_hash", sa.Column("chunk_hash", sa.String(length=64), nullable=True)),
    ]
    with op.batch_alter_table("knowledge_chunks") as batch_op:
        for name, col in chunk_cols:
            if not _col_exists(inspector, "knowledge_chunks", name):
                batch_op.add_column(col)


def downgrade() -> None:
    with op.batch_alter_table("knowledge_chunks") as batch_op:
        for col in ["chunk_hash", "embedding_dim", "embedding_model", "token_count", "effective_date", "verification_status", "document_category", "service_name", "department"]:
            try:
                batch_op.drop_column(col)
            except Exception:
                pass
    with op.batch_alter_table("knowledge_documents") as batch_op:
        for col in ["embedding_status", "embedding_model", "chunk_count", "ingestion_error", "ocr_quality_status", "ocr_used", "source_classification", "uploaded_by", "superseded_by_doc_id", "expiry_or_superseded_date", "publication_date", "service_name", "department", "document_category"]:
            try:
                batch_op.drop_column(col)
            except Exception:
                pass
