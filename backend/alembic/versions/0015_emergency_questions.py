"""add public emergency FAQ content

Revision ID: 0015_emergency_questions
Revises: 0014_veterinarian_services
"""
from alembic import op
import sqlalchemy as sa

revision = "0015_emergency_questions"
down_revision = "0014_veterinarian_services"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "emergency_questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("question", sa.String(length=500), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("icon", sa.String(length=50), nullable=False, server_default="siren"),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("emergency_questions")
