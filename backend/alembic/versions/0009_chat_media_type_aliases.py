"""add file/audio aliases for chat media types

Revision ID: 0009_chat_media_type_aliases
Revises: 0008_consultation_sessions
"""

from alembic import op


revision = "0009_chat_media_type_aliases"
down_revision = "0008_consultation_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE chat_message_type ADD VALUE IF NOT EXISTS 'audio'")
    op.execute("ALTER TYPE chat_message_type ADD VALUE IF NOT EXISTS 'file'")
    op.execute("ALTER TYPE chat_attachment_type ADD VALUE IF NOT EXISTS 'audio'")
    op.execute("ALTER TYPE chat_attachment_type ADD VALUE IF NOT EXISTS 'file'")


def downgrade() -> None:
    # PostgreSQL does not support removing enum labels safely in-place.
    pass
