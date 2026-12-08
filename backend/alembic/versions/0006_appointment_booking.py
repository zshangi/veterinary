"""add veterinarian availability and appointments

Revision ID: 0006_appointment_booking
Revises: 0005_veterinarian_profiles
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0006_appointment_booking"
down_revision = "0005_veterinarian_profiles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    exception_type = postgresql.ENUM("unavailable", "available", name="availability_exception_type", create_type=False)
    appointment_status = postgresql.ENUM(
        "pending", "confirmed", "rejected", "cancelled_by_customer", "cancelled_by_veterinarian",
        "completed", "no_show", name="appointment_status", create_type=False,
    )
    exception_type.create(op.get_bind(), checkfirst=True)
    appointment_status.create(op.get_bind(), checkfirst=True)
    op.add_column("veterinarian_profiles", sa.Column("timezone", sa.String(length=64), server_default="UTC", nullable=False))

    op.create_table(
        "veterinarian_availability",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("veterinarian_profile_id", sa.Integer(), sa.ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("slot_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("break_start_time", sa.Time(), nullable=True),
        sa.Column("break_end_time", sa.Time(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("weekday >= 0 AND weekday <= 6", name="ck_veterinarian_availability_weekday"),
        sa.CheckConstraint("slot_duration_minutes > 0 AND slot_duration_minutes <= 1440", name="ck_veterinarian_availability_duration"),
        sa.CheckConstraint("end_time > start_time", name="ck_veterinarian_availability_time_order"),
    )
    op.create_index("ix_veterinarian_availability_profile_id", "veterinarian_availability", ["veterinarian_profile_id"])

    op.create_table(
        "availability_exceptions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("veterinarian_profile_id", sa.Integer(), sa.ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=True),
        sa.Column("end_time", sa.Time(), nullable=True),
        sa.Column("exception_type", exception_type, nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("end_time IS NULL OR start_time IS NULL OR end_time > start_time", name="ck_availability_exception_time_order"),
    )
    op.create_index("ix_availability_exceptions_profile_id", "availability_exceptions", ["veterinarian_profile_id"])
    op.create_index("ix_availability_exceptions_date", "availability_exceptions", ["date"])

    op.create_table(
        "appointments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("veterinarian_profile_id", sa.Integer(), sa.ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pet_id", sa.Integer(), sa.ForeignKey("pets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("appointment_date", sa.Date(), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consultation_type", sa.String(length=120), nullable=False),
        sa.Column("status", appointment_status, nullable=False, server_default="pending"),
        sa.Column("customer_note", sa.Text(), nullable=True),
        sa.Column("veterinarian_note", sa.Text(), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("end_at > start_at", name="ck_appointments_time_order"),
        sa.CheckConstraint("consultation_type <> ''", name="ck_appointments_consultation_type"),
    )
    op.create_index("ix_appointments_customer_id", "appointments", ["customer_id"])
    op.create_index("ix_appointments_veterinarian_profile_id", "appointments", ["veterinarian_profile_id"])
    op.create_index("ix_appointments_pet_id", "appointments", ["pet_id"])
    op.create_index("ix_appointments_appointment_date", "appointments", ["appointment_date"])
    op.create_index("ix_appointments_start_at", "appointments", ["start_at"])
    op.create_index("ix_appointments_status", "appointments", ["status"])


def downgrade() -> None:
    for index, table in (
        ("ix_appointments_status", "appointments"), ("ix_appointments_start_at", "appointments"),
        ("ix_appointments_appointment_date", "appointments"), ("ix_appointments_pet_id", "appointments"),
        ("ix_appointments_veterinarian_profile_id", "appointments"), ("ix_appointments_customer_id", "appointments"),
    ):
        op.drop_index(index, table_name=table)
    op.drop_table("appointments")
    op.drop_index("ix_availability_exceptions_date", table_name="availability_exceptions")
    op.drop_index("ix_availability_exceptions_profile_id", table_name="availability_exceptions")
    op.drop_table("availability_exceptions")
    op.drop_index("ix_veterinarian_availability_profile_id", table_name="veterinarian_availability")
    op.drop_table("veterinarian_availability")
    op.drop_column("veterinarian_profiles", "timezone")
    sa.Enum(name="appointment_status").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="availability_exception_type").drop(op.get_bind(), checkfirst=True)
