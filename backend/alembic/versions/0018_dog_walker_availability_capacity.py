"""add capacity to dog walker availability slots

Revision ID: 0018_dog_walker_availability_capacity
Revises: 0017_dog_walker_availability_active
"""
from alembic import op
import sqlalchemy as sa

revision = "0018_dog_walker_availability_capacity"
down_revision = "0017_dog_walker_availability_active"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "dog_walker_availability",
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="4"),
    )


def downgrade() -> None:
    op.drop_column("dog_walker_availability", "capacity")
