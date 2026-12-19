"""Phase 6 Machine Learning Intelligence, Semantic Clustering & Anomaly Detection extensions

Revision ID: 005_phase6_ml
Revises: 004_phase5_transparency
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "005_phase6_ml"
down_revision = "004_phase5_transparency"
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

    cc_cols = [
        ("secondary_tags_json", sa.Column("secondary_tags_json", sa.Text(), nullable=True)),
        ("alternative_categories_json", sa.Column("alternative_categories_json", sa.Text(), nullable=True)),
        ("language", sa.Column("language", sa.String(length=20), nullable=True)),
        ("source_classification", sa.Column("source_classification", sa.String(length=60), nullable=True)),
        ("period_label", sa.Column("period_label", sa.String(length=40), nullable=True)),
        ("human_corrected_category", sa.Column("human_corrected_category", sa.String(length=120), nullable=True)),
        ("reviewed_by", sa.Column("reviewed_by", sa.Integer(), nullable=True)),
        ("reviewed_at", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True)),
        ("review_notes", sa.Column("review_notes", sa.Text(), nullable=True)),
    ]
    for cname, col in cc_cols:
        if not _col_exists(inspector, "complaint_classifications", cname):
            op.add_column("complaint_classifications", col)

    cl_cols = [
        ("period_label", sa.Column("period_label", sa.String(length=40), nullable=True)),
        ("source_classification", sa.Column("source_classification", sa.String(length=60), nullable=True)),
        ("dominant_categories_json", sa.Column("dominant_categories_json", sa.Text(), nullable=True)),
        ("service_categories_json", sa.Column("service_categories_json", sa.Text(), nullable=True)),
        ("office_groups_json", sa.Column("office_groups_json", sa.Text(), nullable=True)),
        ("representative_themes_json", sa.Column("representative_themes_json", sa.Text(), nullable=True)),
        ("cohesion_score", sa.Column("cohesion_score", sa.Float(), nullable=True)),
        ("growth_delta_pct", sa.Column("growth_delta_pct", sa.Float(), nullable=True)),
        ("is_small_sample_suppressed", sa.Column("is_small_sample_suppressed", sa.Boolean(), nullable=True)),
    ]
    for cname, col in cl_cols:
        if not _col_exists(inspector, "complaint_clusters", cname):
            op.add_column("complaint_clusters", col)

    if not _table_exists(inspector, "ml_model_registry"):
        op.create_table(
            "ml_model_registry",
            sa.Column("model_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("model_code", sa.String(length=80), nullable=False, unique=True),
            sa.Column("model_purpose", sa.String(length=60), nullable=False),
            sa.Column("algorithm", sa.String(length=80), nullable=False),
            sa.Column("model_version", sa.String(length=60), nullable=False),
            sa.Column("training_dataset_version", sa.String(length=80), nullable=False),
            sa.Column("source_classification", sa.String(length=60), nullable=False),
            sa.Column("feature_config_json", sa.Text(), nullable=True),
            sa.Column("training_params_json", sa.Text(), nullable=True),
            sa.Column("evaluation_metrics_json", sa.Text(), nullable=True),
            sa.Column("confusion_matrix_json", sa.Text(), nullable=True),
            sa.Column("artifact_path", sa.String(length=255), nullable=True),
            sa.Column("artifact_sha256", sa.String(length=64), nullable=True),
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("0")),
            sa.Column("review_status", sa.String(length=40), server_default="STAGED"),
            sa.Column("consent_policy_note", sa.Text(), nullable=True),
            sa.Column("trained_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("trained_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists(inspector, "ml_execution_runs"):
        op.create_table(
            "ml_execution_runs",
            sa.Column("ml_run_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("run_uuid", sa.String(length=64), nullable=False, unique=True),
            sa.Column("input_signature", sa.String(length=64), nullable=False),
            sa.Column("model_purpose", sa.String(length=60), nullable=False),
            sa.Column("source_classification", sa.String(length=60), nullable=False),
            sa.Column("period_label", sa.String(length=40), nullable=True),
            sa.Column("status", sa.String(length=40), server_default="COMPLETED"),
            sa.Column("records_evaluated", sa.Integer(), server_default="0"),
            sa.Column("summary_json", sa.Text(), nullable=True),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("triggered_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists(inspector, "administrative_anomalies"):
        op.create_table(
            "administrative_anomalies",
            sa.Column("anomaly_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("run_uuid", sa.String(length=64), nullable=True),
            sa.Column("anomaly_type", sa.String(length=80), nullable=False),
            sa.Column("detection_method", sa.String(length=60), nullable=False),
            sa.Column("office_name", sa.String(length=150), nullable=False),
            sa.Column("service_name", sa.String(length=150), nullable=False),
            sa.Column("department", sa.String(length=150), nullable=False),
            sa.Column("district", sa.String(length=100), nullable=False),
            sa.Column("period_label", sa.String(length=40), nullable=False),
            sa.Column("source_classification", sa.String(length=60), nullable=True),
            sa.Column("observed_value", sa.Float(), nullable=True),
            sa.Column("baseline_value", sa.Float(), nullable=True),
            sa.Column("deviation_magnitude", sa.Float(), nullable=True),
            sa.Column("anomaly_score", sa.Float(), nullable=True),
            sa.Column("sample_size", sa.Integer(), server_default="0"),
            sa.Column("feature_values_json", sa.Text(), nullable=True),
            sa.Column("explanation_text", sa.Text(), nullable=False),
            sa.Column("recommended_action", sa.Text(), nullable=False),
            sa.Column("limitations", sa.Text(), nullable=False),
            sa.Column("review_status", sa.String(length=40), server_default="PENDING_REVIEW"),
            sa.Column("model_version", sa.String(length=60), server_default="v1.0-stat"),
            sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    for t in ("administrative_anomalies", "ml_execution_runs", "ml_model_registry"):
        if _table_exists(inspector, t):
            op.drop_table(t)
