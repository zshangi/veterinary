"""add date-specific dog walker availability

Revision ID: 0019_dog_walker_availability_dates
Revises: 0018_dog_walker_availability_capacity
"""
from alembic import op
import sqlalchemy as sa

revision = "0019_dog_walker_availability_dates"
down_revision = "0018_dog_walker_availability_capacity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "dog_walker_availability",
        sa.Column("availability_date", sa.Date(), nullable=True),
    )
    op.create_index(
        "ix_dog_walker_availability_availability_date",
        "dog_walker_availability",
        ["availability_date"],
    )


def downgrade() -> None:
    op.drop_index("ix_dog_walker_availability_availability_date", table_name="dog_walker_availability")
    op.drop_column("dog_walker_availability", "availability_date")
