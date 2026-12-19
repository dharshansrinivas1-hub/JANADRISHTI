"""Phase 4 Citizen Grievance Assistant holidays, reminders & lifecycle extensions

Revision ID: 003_phase4_citizen
Revises: 002_phase3_rag
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "003_phase4_citizen"
down_revision = "002_phase3_rag"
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

    if not _table_exists(inspector, "holiday_calendars"):
        op.create_table(
            "holiday_calendars",
            sa.Column("holiday_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("holiday_date", sa.String(length=20), nullable=False),
            sa.Column("holiday_name", sa.String(length=200), nullable=False),
            sa.Column("applicable_year", sa.Integer(), nullable=False),
            sa.Column("state_or_region", sa.String(length=120), nullable=False),
            sa.Column("holiday_classification", sa.String(length=60), nullable=True),
            sa.Column("official_notification_ref", sa.String(length=200), nullable=True),
            sa.Column("verification_status", sa.String(length=50), nullable=True),
            sa.Column("effective_date", sa.String(length=20), nullable=True),
            sa.Column("source_doc_id", sa.Integer(), nullable=True),
            sa.Column("source_title", sa.String(length=255), nullable=True),
            sa.Column("last_verified_date", sa.String(length=20), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("holiday_id"),
        )

    if not _table_exists(inspector, "citizen_reminders"):
        op.create_table(
            "citizen_reminders",
            sa.Column("reminder_id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("reminder_type", sa.String(length=60), nullable=False),
            sa.Column("related_entity_type", sa.String(length=40), nullable=True),
            sa.Column("related_entity_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("due_date", sa.String(length=20), nullable=True),
            sa.Column("is_statutory_deadline", sa.Boolean(), nullable=True),
            sa.Column("is_dismissed", sa.Boolean(), nullable=True),
            sa.Column("is_completed", sa.Boolean(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("reminder_id"),
        )

    for table, cols in [
        ("service_applications", [
            ("office_name", sa.Column("office_name", sa.String(length=180), nullable=True)),
            ("actual_completion_date", sa.Column("actual_completion_date", sa.String(length=20), nullable=True)),
            ("related_grievance_id", sa.Column("related_grievance_id", sa.Integer(), nullable=True)),
            ("related_rti_id", sa.Column("related_rti_id", sa.Integer(), nullable=True)),
            ("deadline_basis", sa.Column("deadline_basis", sa.Text(), nullable=True)),
        ]),
        ("grievances", [
            ("consent_id", sa.Column("consent_id", sa.Integer(), nullable=True)),
            ("application_id", sa.Column("application_id", sa.Integer(), nullable=True)),
            ("routing_mechanism", sa.Column("routing_mechanism", sa.String(length=60), nullable=True)),
            ("followup_notes", sa.Column("followup_notes", sa.Text(), nullable=True)),
            ("supporting_doc_refs", sa.Column("supporting_doc_refs", sa.Text(), nullable=True)),
            ("resolution_summary", sa.Column("resolution_summary", sa.Text(), nullable=True)),
            ("status_history_json", sa.Column("status_history_json", sa.Text(), nullable=True)),
            ("revision_history_json", sa.Column("revision_history_json", sa.Text(), nullable=True)),
        ]),
        ("rti_requests", [
            ("application_id", sa.Column("application_id", sa.Integer(), nullable=True)),
            ("response_received_at", sa.Column("response_received_at", sa.String(length=30), nullable=True)),
            ("partial_response_notes", sa.Column("partial_response_notes", sa.Text(), nullable=True)),
            ("rejection_reason", sa.Column("rejection_reason", sa.Text(), nullable=True)),
            ("is_first_appeal", sa.Column("is_first_appeal", sa.Boolean(), nullable=True)),
            ("deadline_rule_verified", sa.Column("deadline_rule_verified", sa.Boolean(), nullable=True)),
            ("status_history_json", sa.Column("status_history_json", sa.Text(), nullable=True)),
            ("revision_history_json", sa.Column("revision_history_json", sa.Text(), nullable=True)),
        ]),
    ]:
        with op.batch_alter_table(table) as batch_op:
            for name, col in cols:
                if not _col_exists(inspector, table, name):
                    batch_op.add_column(col)


def downgrade() -> None:
    try:
        op.drop_table("citizen_reminders")
    except Exception:
        pass
    try:
        op.drop_table("holiday_calendars")
    except Exception:
        pass
