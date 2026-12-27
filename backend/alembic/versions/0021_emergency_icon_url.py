"""add uploaded icon URL to emergency questions

Revision ID: 0021_emergency_icon_url
Revises: 0020_fix_dog_walker_booking_timezone
"""
from alembic import op
import sqlalchemy as sa


revision = "0021_emergency_icon_url"
down_revision = "0020_fix_dog_walker_booking_timezone"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("emergency_questions", sa.Column("icon_url", sa.String(length=2048), nullable=True))


def downgrade() -> None:
    op.drop_column("emergency_questions", "icon_url")
