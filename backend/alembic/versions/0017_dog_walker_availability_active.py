"""add missing active flag to dog walker availability"""
from alembic import op
import sqlalchemy as sa

revision = "0017_dog_walker_availability_active"
down_revision = "0016_dog_walker_booking_details"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("dog_walker_availability", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")))

def downgrade() -> None:
    op.drop_column("dog_walker_availability", "is_active")
