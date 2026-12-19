"""Enforce case-insensitive email uniqueness, optional unique mobile, must_change_password, and password_reset_tokens.

Revision ID: 010_user_security_password_management
Revises: 009_translation_management_ai
Create Date: 2026-12-10
"""
from alembic import op
import sqlalchemy as sa


revision = "010_user_security_password_management"
down_revision = "009_translation_management_ai"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    dialect_name = bind.dialect.name

    if "users" in existing_tables:
        cols = {c["name"] for c in inspector.get_columns("users")}
        if "mobile_number" not in cols:
            op.add_column("users", sa.Column("mobile_number", sa.String(length=20), nullable=True))
        if "must_change_password" not in cols:
            op.add_column("users", sa.Column("must_change_password", sa.Boolean(), nullable=True, server_default=sa.text("0")))

        dup_rows = bind.execute(
            sa.text(
                "SELECT LOWER(TRIM(email)) AS norm, COUNT(*) AS cnt "
                "FROM users GROUP BY LOWER(TRIM(email)) HAVING COUNT(*) > 1"
            )
        ).fetchall()
        if dup_rows:
            dups_str = ", ".join(str(r[0]) for r in dup_rows)
            raise RuntimeError(
                f"Cannot apply unique normalized email constraint: resolve duplicate accounts manually first ({dups_str})."
            )

        idx_names = {idx.get("name") for idx in inspector.get_indexes("users")}
        if dialect_name == "sqlite":
            if "uq_users_email_normalized" not in idx_names:
                op.execute(sa.text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email_normalized ON users (LOWER(TRIM(email)))"))
            if "uq_users_mobile_number" not in idx_names:
                op.execute(sa.text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_mobile_number ON users (mobile_number) WHERE mobile_number IS NOT NULL"))
        else:
            # MySQL utf8mb4_unicode_ci compares VARCHAR uniquely case-insensitively when UNIQUE is present on email
            if "uq_users_mobile_number" not in idx_names:
                op.create_index("uq_users_mobile_number", "users", ["mobile_number"], unique=True)

    if "password_reset_tokens" not in existing_tables:
        op.create_table(
            "password_reset_tokens",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("token_hash", sa.String(length=64), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_by_admin_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("purpose", sa.String(length=40), nullable=False, server_default="SELF_RESET"),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_password_reset_tokens_token_hash", "password_reset_tokens", ["token_hash"], unique=True)
        op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    if "password_reset_tokens" in existing_tables:
        op.drop_table("password_reset_tokens")
    if "users" in existing_tables:
        idx_names = {idx.get("name") for idx in inspector.get_indexes("users")}
        if "uq_users_email_normalized" in idx_names:
            op.drop_index("uq_users_email_normalized", table_name="users")
        if "uq_users_mobile_number" in idx_names:
            op.drop_index("uq_users_mobile_number", table_name="users")
