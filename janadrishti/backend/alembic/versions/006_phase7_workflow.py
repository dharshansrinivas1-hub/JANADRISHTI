"""Phase 7 File-Movement & Official-Step Intelligence schema extensions

Revision ID: 006_phase7_workflow
Revises: 005_phase6_ml
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "006_phase7_workflow"
down_revision = "005_phase6_ml"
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

    wd_cols = [
        ("superseded_date", sa.Column("superseded_date", sa.String(length=20), nullable=True)),
        ("conditional_stages_json", sa.Column("conditional_stages_json", sa.Text(), nullable=True)),
        ("parallel_stages_json", sa.Column("parallel_stages_json", sa.Text(), nullable=True)),
        ("alternative_paths_json", sa.Column("alternative_paths_json", sa.Text(), nullable=True)),
        ("rework_loops_json", sa.Column("rework_loops_json", sa.Text(), nullable=True)),
        ("approval_dependencies_json", sa.Column("approval_dependencies_json", sa.Text(), nullable=True)),
        ("discretionary_stages_json", sa.Column("discretionary_stages_json", sa.Text(), nullable=True)),
        ("working_day_rule", sa.Column("working_day_rule", sa.String(length=40), nullable=True)),
        ("priority_categories_json", sa.Column("priority_categories_json", sa.Text(), nullable=True)),
        ("source_reference", sa.Column("source_reference", sa.String(length=255), nullable=True)),
    ]
    for cname, col in wd_cols:
        if not _col_exists(inspector, "workflow_definitions", cname):
            op.add_column("workflow_definitions", col)

    we_cols = [
        ("event_uid", sa.Column("event_uid", sa.String(length=100), nullable=True)),
        ("application_ref_pseudo", sa.Column("application_ref_pseudo", sa.String(length=100), nullable=True)),
        ("department", sa.Column("department", sa.String(length=150), nullable=True)),
        ("service_name", sa.Column("service_name", sa.String(length=150), nullable=True)),
        ("workflow_version", sa.Column("workflow_version", sa.String(length=40), nullable=True)),
        ("stage_name", sa.Column("stage_name", sa.String(length=150), nullable=True)),
        ("stage_occurrence", sa.Column("stage_occurrence", sa.Integer(), nullable=True)),
        ("event_type", sa.Column("event_type", sa.String(length=50), nullable=True)),
        ("assignment_timestamp", sa.Column("assignment_timestamp", sa.String(length=40), nullable=True)),
        ("work_start_timestamp", sa.Column("work_start_timestamp", sa.String(length=40), nullable=True)),
        ("completion_timestamp", sa.Column("completion_timestamp", sa.String(length=40), nullable=True)),
        ("transfer_to_desk", sa.Column("transfer_to_desk", sa.String(length=120), nullable=True)),
        ("rework_reason", sa.Column("rework_reason", sa.String(length=255), nullable=True)),
        ("hold_reason", sa.Column("hold_reason", sa.String(length=255), nullable=True)),
        ("hold_type", sa.Column("hold_type", sa.String(length=60), nullable=True)),
        ("priority_category", sa.Column("priority_category", sa.String(length=40), nullable=True)),
        ("event_provenance", sa.Column("event_provenance", sa.String(length=80), nullable=True)),
    ]
    for cname, col in we_cols:
        if not _col_exists(inspector, "workflow_events", cname):
            op.add_column("workflow_events", col)

    if not _table_exists(inspector, "workflow_calculation_runs"):
        op.create_table(
            "workflow_calculation_runs",
            sa.Column("calc_run_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("run_uuid", sa.String(length=64), nullable=False, unique=True),
            sa.Column("input_signature", sa.String(length=64), nullable=False),
            sa.Column("source_classification", sa.String(length=60), nullable=False),
            sa.Column("period_label", sa.String(length=40), nullable=True),
            sa.Column("status", sa.String(length=40), server_default="COMPLETED"),
            sa.Column("files_reconstructed", sa.Integer(), server_default="0"),
            sa.Column("events_processed", sa.Integer(), server_default="0"),
            sa.Column("events_excluded_invalid", sa.Integer(), server_default="0"),
            sa.Column("summary_json", sa.Text(), nullable=True),
            sa.Column("triggered_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists(inspector, "reconstructed_file_journeys"):
        op.create_table(
            "reconstructed_file_journeys",
            sa.Column("journey_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("calc_run_id", sa.Integer(), sa.ForeignKey("workflow_calculation_runs.calc_run_id", ondelete="SET NULL"), nullable=True),
            sa.Column("file_ref_pseudo", sa.String(length=100), nullable=False),
            sa.Column("workflow_code", sa.String(length=80), nullable=False),
            sa.Column("workflow_version", sa.String(length=40), server_default="1.0"),
            sa.Column("service_name", sa.String(length=150), nullable=False),
            sa.Column("office_code", sa.String(length=50), nullable=True),
            sa.Column("office_name", sa.String(length=150), nullable=False),
            sa.Column("department", sa.String(length=150), nullable=False),
            sa.Column("district", sa.String(length=100), nullable=False),
            sa.Column("period_label", sa.String(length=40), nullable=False),
            sa.Column("source_classification", sa.String(length=60), nullable=False),
            sa.Column("priority_category", sa.String(length=40), server_default="NORMAL"),
            sa.Column("completion_status", sa.String(length=40), nullable=False),
            sa.Column("conformance_status", sa.String(length=40), nullable=False),
            sa.Column("total_elapsed_days", sa.Float(), server_default="0"),
            sa.Column("active_processing_days", sa.Float(), nullable=True),
            sa.Column("queue_wait_days", sa.Float(), nullable=True),
            sa.Column("hold_days", sa.Float(), server_default="0"),
            sa.Column("rework_count", sa.Integer(), server_default="0"),
            sa.Column("transfer_count", sa.Integer(), server_default="0"),
            sa.Column("stage_occurrences_json", sa.Text(), nullable=True),
            sa.Column("conformance_findings_json", sa.Text(), nullable=True),
            sa.Column("data_quality_notes", sa.Text(), nullable=True),
            sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists(inspector, "workflow_stage_baselines"):
        op.create_table(
            "workflow_stage_baselines",
            sa.Column("baseline_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("calc_run_id", sa.Integer(), sa.ForeignKey("workflow_calculation_runs.calc_run_id", ondelete="SET NULL"), nullable=True),
            sa.Column("service_name", sa.String(length=150), nullable=False),
            sa.Column("workflow_code", sa.String(length=80), nullable=False),
            sa.Column("workflow_version", sa.String(length=40), server_default="1.0"),
            sa.Column("stage_id", sa.String(length=100), nullable=False),
            sa.Column("office_type", sa.String(length=80), nullable=False),
            sa.Column("period_label", sa.String(length=40), nullable=False),
            sa.Column("priority_category", sa.String(length=40), server_default="NORMAL"),
            sa.Column("source_classification", sa.String(length=60), nullable=False),
            sa.Column("observation_type", sa.String(length=30), server_default="COMPLETED"),
            sa.Column("sample_size", sa.Integer(), server_default="0"),
            sa.Column("mean_days", sa.Float(), nullable=True),
            sa.Column("median_days", sa.Float(), nullable=True),
            sa.Column("min_days", sa.Float(), nullable=True),
            sa.Column("max_days", sa.Float(), nullable=True),
            sa.Column("std_days", sa.Float(), nullable=True),
            sa.Column("p75_days", sa.Float(), nullable=True),
            sa.Column("p90_days", sa.Float(), nullable=True),
            sa.Column("p95_days", sa.Float(), nullable=True),
            sa.Column("iqr_days", sa.Float(), nullable=True),
            sa.Column("mad_days", sa.Float(), nullable=True),
            sa.Column("is_insufficient_sample", sa.Boolean(), server_default=sa.text("0")),
            sa.Column("pending_count", sa.Integer(), server_default="0"),
            sa.Column("throughput_count", sa.Integer(), server_default="0"),
            sa.Column("wip_count", sa.Integer(), server_default="0"),
            sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists(inspector, "workflow_recommendations"):
        op.create_table(
            "workflow_recommendations",
            sa.Column("wf_rec_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("calc_run_id", sa.Integer(), sa.ForeignKey("workflow_calculation_runs.calc_run_id", ondelete="SET NULL"), nullable=True),
            sa.Column("source_classification", sa.String(length=60), nullable=True),
            sa.Column("period_label", sa.String(length=40), nullable=False),
            sa.Column("service_name", sa.String(length=150), nullable=False),
            sa.Column("stage_id", sa.String(length=100), nullable=False),
            sa.Column("office_scope", sa.String(length=150), nullable=False),
            sa.Column("recommendation_type", sa.String(length=80), nullable=False),
            sa.Column("finding_summary", sa.Text(), nullable=False),
            sa.Column("measured_evidence", sa.Text(), nullable=False),
            sa.Column("expected_objective", sa.Text(), nullable=False),
            sa.Column("implementation_dependencies", sa.Text(), nullable=False),
            sa.Column("legal_considerations", sa.Text(), nullable=False),
            sa.Column("data_limitations", sa.Text(), nullable=False),
            sa.Column("priority", sa.String(length=30), server_default="Moderate"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    op.drop_table("workflow_recommendations")
    op.drop_table("workflow_stage_baselines")
    op.drop_table("reconstructed_file_journeys")
    op.drop_table("workflow_calculation_runs")
