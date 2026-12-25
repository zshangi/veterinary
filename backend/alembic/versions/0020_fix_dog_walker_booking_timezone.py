"""fix legacy dog walker booking timestamps saved as UTC local time

Revision ID: 0020_fix_dog_walker_booking_timezone
Revises: 0019_dog_walker_availability_dates
"""
from alembic import op

revision = "0020_fix_dog_walker_booking_timezone"
down_revision = "0019_dog_walker_availability_dates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Before this migration, a Tehran wall-clock time was written as UTC.
    # Move those legacy timestamps back to their intended UTC instant.
    op.execute(
        """
        UPDATE dog_walker_bookings
        SET start_at = start_at - INTERVAL '3 hours 30 minutes',
            end_at = end_at - INTERVAL '3 hours 30 minutes'
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE dog_walker_bookings
        SET start_at = start_at + INTERVAL '3 hours 30 minutes',
            end_at = end_at + INTERVAL '3 hours 30 minutes'
        """
    )
