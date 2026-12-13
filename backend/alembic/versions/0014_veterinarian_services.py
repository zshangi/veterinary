"""add separately approvable veterinarian services and nutrition schedules

Revision ID: 0014_veterinarian_services
Revises: 0013_chat_retention
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0014_veterinarian_services"
down_revision = "0013_chat_retention"
branch_labels = None
depends_on = None


def upgrade() -> None:
    service_type = postgresql.ENUM("online_visit", "nutrition_consultation", name="veterinarian_service_type", create_type=False)
    service_status = postgresql.ENUM("requested", "approved", "rejected", name="veterinarian_service_status", create_type=False)
    service_type.create(op.get_bind(), checkfirst=True)
    service_status.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "veterinarian_service_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("veterinarian_profile_id", sa.Integer(), sa.ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("service_type", service_type, nullable=False),
        sa.Column("status", service_status, nullable=False, server_default="requested"),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("veterinarian_profile_id", "service_type", name="uq_vet_service_request"),
    )
    op.add_column("appointments", sa.Column("service_type", service_type, nullable=False, server_default="online_visit"))
    op.create_index("ix_appointments_service_type", "appointments", ["service_type"])
    op.create_index("ix_veterinarian_service_requests_profile", "veterinarian_service_requests", ["veterinarian_profile_id"])
    op.create_index("ix_veterinarian_service_requests_status", "veterinarian_service_requests", ["status"])
    op.create_table(
        "nutrition_availability",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("veterinarian_profile_id", sa.Integer(), sa.ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("slot_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("break_start_time", sa.Time(), nullable=True),
        sa.Column("break_end_time", sa.Time(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_nutrition_availability_profile", "nutrition_availability", ["veterinarian_profile_id"])
    op.execute("INSERT INTO veterinarian_service_requests (veterinarian_profile_id, service_type, status) SELECT id, 'online_visit', 'approved' FROM veterinarian_profiles")


def downgrade() -> None:
    op.drop_index("ix_appointments_service_type", table_name="appointments")
    op.drop_column("appointments", "service_type")
    op.drop_index("ix_nutrition_availability_profile", table_name="nutrition_availability")
    op.drop_table("nutrition_availability")
    op.drop_index("ix_veterinarian_service_requests_status", table_name="veterinarian_service_requests")
    op.drop_index("ix_veterinarian_service_requests_profile", table_name="veterinarian_service_requests")
    op.drop_table("veterinarian_service_requests")
    sa.Enum(name="veterinarian_service_status").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="veterinarian_service_type").drop(op.get_bind(), checkfirst=True)
