"""Phase 8 Integrated GenAI Governance Intelligence & Cross-Module Interventions

Revision ID: 007_phase8_integrated
Revises: 006_phase7_workflow
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "007_phase8_integrated"
down_revision = "006_phase7_workflow"
branch_labels = None
depends_on = None


def _table_exists(inspector, name: str) -> bool:
    return name in inspector.get_table_names()


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if not _table_exists(inspector, "governance_assessments"):
        op.create_table(
            "governance_assessments",
            sa.Column("assessment_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("assessment_uuid", sa.String(length=64), nullable=False, unique=True),
            sa.Column("input_signature", sa.String(length=64), nullable=False),
            sa.Column("office_code", sa.String(length=50), nullable=True),
            sa.Column("office_name", sa.String(length=150), nullable=False),
            sa.Column("service_name", sa.String(length=150), nullable=False),
            sa.Column("department", sa.String(length=150), nullable=False),
            sa.Column("period_label", sa.String(length=40), nullable=False),
            sa.Column("source_classification", sa.String(length=60), nullable=False),
            sa.Column("workflow_version", sa.String(length=40), nullable=True),
            sa.Column("authorization_tier", sa.String(length=40), nullable=False),
            sa.Column("available_modules_json", sa.Text(), nullable=True),
            sa.Column("missing_modules_json", sa.Text(), nullable=True),
            sa.Column("evidence_coverage_pct", sa.Float(), server_default="0"),
            sa.Column("compatibility_status", sa.String(length=40), server_default="COMPATIBLE"),
            sa.Column("findings_json", sa.Text(), nullable=True),
            sa.Column("correlations_json", sa.Text(), nullable=True),
            sa.Column("prioritized_score", sa.Float(), server_default="0"),
            sa.Column("data_quality_warnings_json", sa.Text(), nullable=True),
            sa.Column("computed_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists(inspector, "governance_evidence_snapshots"):
        op.create_table(
            "governance_evidence_snapshots",
            sa.Column("evidence_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("evidence_uid", sa.String(length=64), nullable=False, unique=True),
            sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("governance_assessments.assessment_id", ondelete="CASCADE"), nullable=True),
            sa.Column("originating_module", sa.String(length=30), nullable=False),
            sa.Column("metric_type", sa.String(length=80), nullable=False),
            sa.Column("office_code", sa.String(length=50), nullable=True),
            sa.Column("service_name", sa.String(length=150), nullable=False),
            sa.Column("period_label", sa.String(length=40), nullable=False),
            sa.Column("value_float", sa.Float(), nullable=True),
            sa.Column("value_text", sa.String(length=200), nullable=True),
            sa.Column("unit", sa.String(length=40), server_default="ratio"),
            sa.Column("sample_size", sa.Integer(), server_default="0"),
            sa.Column("evidence_coverage_pct", sa.Float(), server_default="100"),
            sa.Column("dataset_version", sa.String(length=60), server_default="v1.0"),
            sa.Column("source_classification", sa.String(length=60), nullable=False),
            sa.Column("calculation_method", sa.String(length=120), nullable=False),
            sa.Column("model_version", sa.String(length=60), nullable=True),
            sa.Column("workflow_version", sa.String(length=40), nullable=True),
            sa.Column("source_reference", sa.String(length=255), nullable=True),
            sa.Column("data_limitations", sa.Text(), nullable=True),
            sa.Column("authorization_scope", sa.String(length=60), nullable=False),
            sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists(inspector, "governance_interventions"):
        op.create_table(
            "governance_interventions",
            sa.Column("intervention_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("intervention_code", sa.String(length=64), nullable=False, unique=True),
            sa.Column("recommendation_ref", sa.String(length=100), nullable=True),
            sa.Column("associated_findings", sa.Text(), nullable=False),
            sa.Column("proposed_intervention", sa.Text(), nullable=False),
            sa.Column("affected_office", sa.String(length=150), nullable=False),
            sa.Column("affected_service", sa.String(length=150), nullable=False),
            sa.Column("review_status", sa.String(length=40), server_default="PROPOSED"),
            sa.Column("responsible_role", sa.String(length=120), nullable=False),
            sa.Column("target_review_date", sa.String(length=20), nullable=True),
            sa.Column("baseline_period", sa.String(length=40), nullable=True),
            sa.Column("baseline_metrics_json", sa.Text(), nullable=True),
            sa.Column("followup_period", sa.String(length=40), nullable=True),
            sa.Column("followup_metrics_json", sa.Text(), nullable=True),
            sa.Column("review_notes", sa.Text(), nullable=True),
            sa.Column("source_classification", sa.String(length=60), nullable=True),
            sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists(inspector, "governance_reports"):
        op.create_table(
            "governance_reports",
            sa.Column("report_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("report_uuid", sa.String(length=64), nullable=False, unique=True),
            sa.Column("report_type", sa.String(length=80), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("period_label", sa.String(length=40), nullable=False),
            sa.Column("filters_json", sa.Text(), nullable=True),
            sa.Column("source_classification", sa.String(length=60), nullable=False),
            sa.Column("file_format", sa.String(length=20), nullable=False),
            sa.Column("authorization_scope", sa.String(length=60), nullable=False),
            sa.Column("generated_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    op.drop_table("governance_reports")
    op.drop_table("governance_interventions")
    op.drop_table("governance_evidence_snapshots")
    op.drop_table("governance_assessments")
