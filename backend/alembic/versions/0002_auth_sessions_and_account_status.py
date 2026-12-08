"""add account status and authentication sessions

Revision ID: 0002_auth_sessions
Revises: 0001_user_foundation
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002_auth_sessions"
down_revision = "0001_user_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    account_status = postgresql.ENUM("active", "pending", "disabled", name="account_status", create_type=False)
    account_status.create(op.get_bind(), checkfirst=True)
    op.add_column("users", sa.Column("account_status", account_status, nullable=True, server_default="active"))
    op.execute("UPDATE users SET account_status = 'active' WHERE account_status IS NULL")
    op.alter_column("users", "account_status", nullable=False, server_default="active")
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index("ix_auth_sessions_token_hash", "auth_sessions", ["token_hash"], unique=True)
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_auth_sessions_expires_at", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_token_hash", table_name="auth_sessions")
    op.drop_index("ix_auth_sessions_user_id", table_name="auth_sessions")
    op.drop_table("auth_sessions")
    op.drop_column("users", "account_status")
    sa.Enum(name="account_status").drop(op.get_bind(), checkfirst=True)
