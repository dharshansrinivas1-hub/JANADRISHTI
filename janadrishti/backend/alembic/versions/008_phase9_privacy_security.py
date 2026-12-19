"""Phase 9 Privacy Requests, Retention Policies & Security Incident Readiness."""
from alembic import op
import sqlalchemy as sa

revision = "008_phase9_privacy_security"
down_revision = "007_phase8_integrated"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing = set(insp.get_table_names())

    if "privacy_requests" not in existing:
        op.create_table(
            "privacy_requests",
            sa.Column("request_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("request_uuid", sa.String(64), nullable=False, unique=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("request_type", sa.String(40), nullable=False),
            sa.Column("status", sa.String(40), server_default="SUBMITTED"),
            sa.Column("details_json", sa.Text(), server_default="{}"),
            sa.Column("admin_notes", sa.Text(), nullable=True),
            sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_privacy_requests_user_id", "privacy_requests", ["user_id"])
        op.create_index("ix_privacy_requests_request_type", "privacy_requests", ["request_type"])
        op.create_index("ix_privacy_requests_status", "privacy_requests", ["status"])

    if "retention_policies" not in existing:
        op.create_table(
            "retention_policies",
            sa.Column("policy_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("category_code", sa.String(60), nullable=False, unique=True),
            sa.Column("category_name", sa.String(150), nullable=False),
            sa.Column("retention_days", sa.Integer(), nullable=False, server_default="90"),
            sa.Column("deletion_method", sa.String(80), nullable=False, server_default="SOFT_ARCHIVE_OR_PURGE"),
            sa.Column("policy_basis", sa.Text(), nullable=False),
            sa.Column("auto_delete_enabled", sa.Boolean(), server_default=sa.false()),
            sa.Column("last_dry_run_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )

    if "security_incidents" not in existing:
        op.create_table(
            "security_incidents",
            sa.Column("incident_id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("incident_code", sa.String(64), nullable=False, unique=True),
            sa.Column("severity", sa.String(20), nullable=False, server_default="MEDIUM"),
            sa.Column("category", sa.String(80), nullable=False),
            sa.Column("summary", sa.Text(), nullable=False),
            sa.Column("affected_scope", sa.String(200), nullable=False),
            sa.Column("status", sa.String(40), server_default="OPEN"),
            sa.Column("containment_actions", sa.Text(), nullable=True),
            sa.Column("reported_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_security_incidents_severity", "security_incidents", ["severity"])
        op.create_index("ix_security_incidents_status", "security_incidents", ["status"])


def downgrade() -> None:
    op.drop_table("security_incidents")
    op.drop_table("retention_policies")
    op.drop_table("privacy_requests")
