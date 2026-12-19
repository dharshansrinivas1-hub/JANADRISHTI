"""Phase 5 Data-Driven Transparency Intelligence Pipeline extensions

Revision ID: 004_phase5_transparency
Revises: 003_phase4_citizen
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "004_phase5_transparency"
down_revision = "003_phase4_citizen"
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

    if not _col_exists(inspector, "grievances", "office_code"):
        op.add_column("grievances", sa.Column("office_code", sa.String(length=50), nullable=True))

    rti_new = [
        ("rti_category", sa.Column("rti_category", sa.String(length=60), nullable=True)),
        ("classification_provenance", sa.Column("classification_provenance", sa.String(length=80), nullable=True)),
        ("office_code", sa.Column("office_code", sa.String(length=50), nullable=True)),
    ]
    for cname, col in rti_new:
        if not _col_exists(inspector, "rti_requests", cname):
            op.add_column("rti_requests", col)

    if not _col_exists(inspector, "workflow_definitions", "stage_digitization_json"):
        op.add_column("workflow_definitions", sa.Column("stage_digitization_json", sa.Text(), nullable=True))

    ti_new = [
        ("office_code", sa.Column("office_code", sa.String(length=50), nullable=True)),
        ("service_code", sa.Column("service_code", sa.String(length=60), nullable=True)),
        ("source_dataset_ids_json", sa.Column("source_dataset_ids_json", sa.Text(), nullable=True)),
        ("config_version", sa.Column("config_version", sa.String(length=40), nullable=True)),
        ("breach_numerator", sa.Column("breach_numerator", sa.Integer(), nullable=True)),
        ("breach_denominator", sa.Column("breach_denominator", sa.Integer(), nullable=True)),
        ("breach_excluded_count", sa.Column("breach_excluded_count", sa.Integer(), nullable=True)),
        ("breach_raw_rate", sa.Column("breach_raw_rate", sa.Float(), nullable=True)),
        ("breach_status", sa.Column("breach_status", sa.String(length=40), nullable=True)),
        ("complaint_numerator", sa.Column("complaint_numerator", sa.Integer(), nullable=True)),
        ("complaint_denominator", sa.Column("complaint_denominator", sa.Integer(), nullable=True)),
        ("complaint_raw_density", sa.Column("complaint_raw_density", sa.Float(), nullable=True)),
        ("complaint_status", sa.Column("complaint_status", sa.String(length=40), nullable=True)),
        ("rti_numerator", sa.Column("rti_numerator", sa.Integer(), nullable=True)),
        ("rti_denominator", sa.Column("rti_denominator", sa.Integer(), nullable=True)),
        ("rti_raw_share", sa.Column("rti_raw_share", sa.Float(), nullable=True)),
        ("rti_status", sa.Column("rti_status", sa.String(length=40), nullable=True)),
        ("digitization_manual_count", sa.Column("digitization_manual_count", sa.Float(), nullable=True)),
        ("digitization_partial_count", sa.Column("digitization_partial_count", sa.Integer(), nullable=True)),
        ("digitization_total_stages", sa.Column("digitization_total_stages", sa.Integer(), nullable=True)),
        ("digitization_raw_gap", sa.Column("digitization_raw_gap", sa.Float(), nullable=True)),
        ("digitization_status", sa.Column("digitization_status", sa.String(length=40), nullable=True)),
        ("variance_raw_cv", sa.Column("variance_raw_cv", sa.Float(), nullable=True)),
        ("variance_mean_days", sa.Column("variance_mean_days", sa.Float(), nullable=True)),
        ("variance_std_days", sa.Column("variance_std_days", sa.Float(), nullable=True)),
        ("variance_iqr_days", sa.Column("variance_iqr_days", sa.Float(), nullable=True)),
        ("variance_sample_size", sa.Column("variance_sample_size", sa.Integer(), nullable=True)),
        ("variance_outlier_count", sa.Column("variance_outlier_count", sa.Integer(), nullable=True)),
        ("variance_status", sa.Column("variance_status", sa.String(length=40), nullable=True)),
        ("evidence_coverage_pct", sa.Column("evidence_coverage_pct", sa.Float(), nullable=True)),
        ("calculated_at", sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=True)),
    ]
    for cname, col in ti_new:
        if not _col_exists(inspector, "transparency_indicators", cname):
            op.add_column("transparency_indicators", col)

    ts_new = [
        ("office_id", sa.Column("office_id", sa.Integer(), nullable=True)),
        ("service_id", sa.Column("service_id", sa.Integer(), nullable=True)),
        ("indicator_details_json", sa.Column("indicator_details_json", sa.Text(), nullable=True)),
        ("evidence_coverage_pct", sa.Column("evidence_coverage_pct", sa.Float(), nullable=True)),
        ("sample_size", sa.Column("sample_size", sa.Integer(), nullable=True)),
        ("is_provisional", sa.Column("is_provisional", sa.Boolean(), nullable=True)),
        ("config_version", sa.Column("config_version", sa.String(length=40), nullable=True)),
        ("source_classification", sa.Column("source_classification", sa.String(length=60), nullable=True)),
        ("source_dataset_ids_json", sa.Column("source_dataset_ids_json", sa.Text(), nullable=True)),
    ]
    for cname, col in ts_new:
        if not _col_exists(inspector, "transparency_scores", cname):
            op.add_column("transparency_scores", col)

    if not _table_exists(inspector, "transparency_scoring_configs"):
        op.create_table(
            "transparency_scoring_configs",
            sa.Column("config_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("config_version", sa.String(length=40), nullable=False, unique=True),
            sa.Column("weights_json", sa.Text(), nullable=False),
            sa.Column("normalization_profile_json", sa.Text(), nullable=False),
            sa.Column("risk_thresholds_json", sa.Text(), nullable=False),
            sa.Column("min_evidence_coverage_pct", sa.Float(), server_default="55.0"),
            sa.Column("min_sample_size", sa.Integer(), server_default="30"),
            sa.Column("partial_digital_weight", sa.Float(), server_default="0.5"),
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("1")),
            sa.Column("config_note", sa.Text(), nullable=True),
            sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists(inspector, "transparency_calculation_runs"):
        op.create_table(
            "transparency_calculation_runs",
            sa.Column("run_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("run_uuid", sa.String(length=64), nullable=False, unique=True),
            sa.Column("input_signature", sa.String(length=64), nullable=False),
            sa.Column("trigger_source", sa.String(length=80), nullable=False),
            sa.Column("period_label", sa.String(length=40), nullable=False),
            sa.Column("source_classification", sa.String(length=60), nullable=False),
            sa.Column("config_version", sa.String(length=40), nullable=False),
            sa.Column("status", sa.String(length=40), server_default="COMPLETED"),
            sa.Column("records_evaluated", sa.Integer(), server_default="0"),
            sa.Column("groups_computed", sa.Integer(), server_default="0"),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("triggered_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists(inspector, "transparency_recommendations"):
        op.create_table(
            "transparency_recommendations",
            sa.Column("rec_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("run_id", sa.Integer(), sa.ForeignKey("transparency_calculation_runs.run_id", ondelete="SET NULL"), nullable=True),
            sa.Column("office_name", sa.String(length=150), nullable=False),
            sa.Column("service_name", sa.String(length=150), nullable=False),
            sa.Column("department", sa.String(length=150), nullable=False),
            sa.Column("district", sa.String(length=100), nullable=False),
            sa.Column("period_label", sa.String(length=40), nullable=False),
            sa.Column("source_classification", sa.String(length=60), nullable=True),
            sa.Column("title", sa.String(length=220), nullable=False),
            sa.Column("supporting_indicator", sa.String(length=80), nullable=False),
            sa.Column("supporting_evidence", sa.Text(), nullable=False),
            sa.Column("priority", sa.String(length=30), nullable=False),
            sa.Column("expected_objective", sa.Text(), nullable=False),
            sa.Column("data_limitations", sa.Text(), nullable=False),
            sa.Column("cost_comparison_note", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    for t in ("transparency_recommendations", "transparency_calculation_runs", "transparency_scoring_configs"):
        if _table_exists(inspector, t):
            op.drop_table(t)
