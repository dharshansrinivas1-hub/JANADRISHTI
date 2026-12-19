"""Add AI translation history, bulk job tracking, and pending review fields.

Revision ID: 009_translation_management_ai
Revises: 008_phase9_privacy_security
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa


revision = "009_translation_management_ai"
down_revision = "008_phase9_privacy_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "translation_settings" in existing_tables:
        cols = {c["name"] for c in inspector.get_columns("translation_settings")}
        if "pending_overrides_json" not in cols:
            op.add_column("translation_settings", sa.Column("pending_overrides_json", sa.Text(), nullable=True, server_default="{}"))

    if "translation_bulk_jobs" not in existing_tables:
        op.create_table(
            "translation_bulk_jobs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("job_uuid", sa.String(length=64), nullable=False, unique=True),
            sa.Column("mode", sa.String(length=40), nullable=False),
            sa.Column("target_languages_json", sa.Text(), nullable=True),
            sa.Column("target_keys_json", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="PENDING"),
            sa.Column("total_items", sa.Integer(), nullable=True, server_default="0"),
            sa.Column("processed_items", sa.Integer(), nullable=True, server_default="0"),
            sa.Column("generated_items", sa.Integer(), nullable=True, server_default="0"),
            sa.Column("skipped_approved_items", sa.Integer(), nullable=True, server_default="0"),
            sa.Column("failed_items", sa.Integer(), nullable=True, server_default="0"),
            sa.Column("batch_size", sa.Integer(), nullable=True, server_default="8"),
            sa.Column("overwrite_approved", sa.Boolean(), nullable=True, server_default=sa.text("0")),
            sa.Column("cancel_requested", sa.Boolean(), nullable=True, server_default=sa.text("0")),
            sa.Column("last_error", sa.Text(), nullable=True),
            sa.Column("summary_json", sa.Text(), nullable=True),
            sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_translation_bulk_jobs_job_uuid", "translation_bulk_jobs", ["job_uuid"], unique=True)
        op.create_index("ix_translation_bulk_jobs_mode", "translation_bulk_jobs", ["mode"])
        op.create_index("ix_translation_bulk_jobs_status", "translation_bulk_jobs", ["status"])

    if "translation_revisions" not in existing_tables:
        op.create_table(
            "translation_revisions",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("lang_code", sa.String(length=16), nullable=False),
            sa.Column("translation_key", sa.String(length=180), nullable=False),
            sa.Column("previous_value", sa.Text(), nullable=True),
            sa.Column("updated_value", sa.Text(), nullable=False),
            sa.Column("source", sa.String(length=30), nullable=False, server_default="manual"),
            sa.Column("approval_status", sa.String(length=30), nullable=False, server_default="APPROVED"),
            sa.Column("quality_issues_json", sa.Text(), nullable=True),
            sa.Column("ai_notes", sa.Text(), nullable=True),
            sa.Column("bulk_job_id", sa.Integer(), sa.ForeignKey("translation_bulk_jobs.id", ondelete="SET NULL"), nullable=True),
            sa.Column("admin_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_translation_revisions_lang_code", "translation_revisions", ["lang_code"])
        op.create_index("ix_translation_revisions_translation_key", "translation_revisions", ["translation_key"])
        op.create_index("ix_translation_revisions_approval_status", "translation_revisions", ["approval_status"])


def downgrade() -> None:
    op.drop_table("translation_revisions")
    op.drop_table("translation_bulk_jobs")
