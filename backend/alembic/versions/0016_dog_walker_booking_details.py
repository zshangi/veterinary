"""add dog walker photos and booking details"""
from alembic import op
import sqlalchemy as sa

revision = "0016_dog_walker_booking_details"
down_revision = "0015_emergency_questions"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column("dog_walker_profiles", sa.Column("photo_url", sa.String(length=2048), nullable=True))
    op.add_column("dog_walker_bookings", sa.Column("pet_ids", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("dog_walker_bookings", sa.Column("customer_note", sa.Text(), nullable=True))
    op.add_column("dog_walker_bookings", sa.Column("total_amount", sa.Numeric(12, 2), nullable=False, server_default="400000"))

def downgrade() -> None:
    op.drop_column("dog_walker_bookings", "total_amount")
    op.drop_column("dog_walker_bookings", "customer_note")
    op.drop_column("dog_walker_bookings", "pet_ids")
    op.drop_column("dog_walker_profiles", "photo_url")
