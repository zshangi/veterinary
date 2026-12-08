"""add backend-owned consultation sessions

Revision ID: 0008_consultation_sessions
Revises: 0007_chat_media
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0008_consultation_sessions"
down_revision = "0007_chat_media"
branch_labels = None
depends_on = None


def upgrade() -> None:
    status_type = postgresql.ENUM("scheduled", "active", "ended", name="consultation_session_status", create_type=False)
    reason_type = postgresql.ENUM("customer_ended", "veterinarian_ended", "time_expired", name="consultation_end_reason", create_type=False)
    status_type.create(op.get_bind(), checkfirst=True)
    reason_type.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "consultation_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("appointment_id", sa.Integer(), sa.ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", status_type, nullable=False, server_default="scheduled"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("end_reason", reason_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("appointment_id", name="uq_consultation_sessions_appointment_id"),
    )
    op.create_index("ix_consultation_sessions_appointment_id", "consultation_sessions", ["appointment_id"])
    op.create_index("ix_consultation_sessions_status", "consultation_sessions", ["status"])


def downgrade() -> None:
    op.drop_index("ix_consultation_sessions_status", table_name="consultation_sessions")
    op.drop_index("ix_consultation_sessions_appointment_id", table_name="consultation_sessions")
    op.drop_table("consultation_sessions")
    sa.Enum(name="consultation_end_reason").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="consultation_session_status").drop(op.get_bind(), checkfirst=True)
