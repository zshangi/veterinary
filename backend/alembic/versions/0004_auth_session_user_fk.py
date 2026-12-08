"""add auth session user foreign key

Revision ID: 0004_auth_session_user_fk
Revises: 0003_customer_pets
"""
from alembic import op


revision = "0004_auth_session_user_fk"
down_revision = "0003_customer_pets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_foreign_key(
        "fk_auth_sessions_user_id_users",
        "auth_sessions",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint("fk_auth_sessions_user_id_users", "auth_sessions", type_="foreignkey")
