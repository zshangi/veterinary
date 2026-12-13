"""add chat history retention deadline

Revision ID: 0013_chat_retention
Revises: 0012_shop_catalog_and_orders
"""
from alembic import op
import sqlalchemy as sa

revision = "0013_chat_retention"
down_revision = "0012_shop_catalog_and_orders"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("consultation_sessions", sa.Column("history_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_consultation_sessions_history_expires_at", "consultation_sessions", ["history_expires_at"])


def downgrade() -> None:
    op.drop_index("ix_consultation_sessions_history_expires_at", table_name="consultation_sessions")
    op.drop_column("consultation_sessions", "history_expires_at")
