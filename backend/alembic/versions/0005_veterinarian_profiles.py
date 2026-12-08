"""add veterinarian profiles, documents, and review history

Revision ID: 0005_veterinarian_profiles
Revises: 0004_auth_session_user_fk
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0005_veterinarian_profiles"
down_revision = "0004_auth_session_user_fk"
branch_labels = None
depends_on = None


def upgrade() -> None:
    verification_status = postgresql.ENUM(
        "draft",
        "pending_review",
        "approved",
        "rejected",
        "suspended",
        name="veterinarian_verification_status",
        create_type=False,
    )
    document_type = postgresql.ENUM(
        "license",
        "degree",
        "certificate",
        "supporting",
        name="veterinarian_document_type",
        create_type=False,
    )
    verification_status.create(op.get_bind(), checkfirst=True)
    document_type.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "veterinarian_profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("profile_photo_key", sa.String(length=1024), nullable=True),
        sa.Column("biography", sa.Text(), nullable=True),
        sa.Column("veterinary_degree", sa.String(length=160), nullable=False),
        sa.Column("university", sa.String(length=200), nullable=False),
        sa.Column("graduation_year", sa.Integer(), nullable=False),
        sa.Column("experience_years", sa.Integer(), nullable=False),
        sa.Column("license_number", sa.String(length=120), nullable=False),
        sa.Column("license_issuing_authority", sa.String(length=200), nullable=False),
        sa.Column("specialties", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("languages", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("consultation_description", sa.Text(), nullable=True),
        sa.Column("clinic_name", sa.String(length=200), nullable=True),
        sa.Column("clinic_address", sa.String(length=500), nullable=True),
        sa.Column("clinic_phone", sa.String(length=32), nullable=True),
        sa.Column("public_slug", sa.String(length=160), nullable=True),
        sa.Column("verification_status", verification_status, nullable=False, server_default="draft"),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_veterinarian_profiles_user_id", "veterinarian_profiles", ["user_id"], unique=True)
    op.create_index("ix_veterinarian_profiles_public_slug", "veterinarian_profiles", ["public_slug"], unique=True)
    op.create_index(
        "ix_veterinarian_profiles_directory",
        "veterinarian_profiles",
        ["verification_status", "is_public"],
    )

    op.create_table(
        "veterinarian_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "veterinarian_profile_id",
            sa.Integer(),
            sa.ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("document_type", document_type, nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(length=1024), nullable=False),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column(
            "uploaded_by_user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "byte_size > 0 AND byte_size <= 10485760",
            name="ck_veterinarian_documents_byte_size",
        ),
    )
    op.create_index("ix_veterinarian_documents_profile_id", "veterinarian_documents", ["veterinarian_profile_id"])
    op.create_index("ix_veterinarian_documents_uploaded_by_user_id", "veterinarian_documents", ["uploaded_by_user_id"])
    op.create_index("ix_veterinarian_documents_storage_key", "veterinarian_documents", ["storage_key"], unique=True)

    op.create_table(
        "veterinarian_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "veterinarian_profile_id",
            sa.Integer(),
            sa.ForeignKey("veterinarian_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reviewer_user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("from_status", verification_status, nullable=False),
        sa.Column("to_status", verification_status, nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_veterinarian_reviews_profile_id", "veterinarian_reviews", ["veterinarian_profile_id"])
    op.create_index("ix_veterinarian_reviews_reviewer_user_id", "veterinarian_reviews", ["reviewer_user_id"])
    op.create_index("ix_veterinarian_reviews_created_at", "veterinarian_reviews", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_veterinarian_reviews_created_at", table_name="veterinarian_reviews")
    op.drop_index("ix_veterinarian_reviews_reviewer_user_id", table_name="veterinarian_reviews")
    op.drop_index("ix_veterinarian_reviews_profile_id", table_name="veterinarian_reviews")
    op.drop_table("veterinarian_reviews")
    op.drop_index("ix_veterinarian_documents_storage_key", table_name="veterinarian_documents")
    op.drop_index("ix_veterinarian_documents_uploaded_by_user_id", table_name="veterinarian_documents")
    op.drop_index("ix_veterinarian_documents_profile_id", table_name="veterinarian_documents")
    op.drop_table("veterinarian_documents")
    op.drop_index("ix_veterinarian_profiles_directory", table_name="veterinarian_profiles")
    op.drop_index("ix_veterinarian_profiles_public_slug", table_name="veterinarian_profiles")
    op.drop_index("ix_veterinarian_profiles_user_id", table_name="veterinarian_profiles")
    op.drop_table("veterinarian_profiles")
    sa.Enum(name="veterinarian_document_type").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="veterinarian_verification_status").drop(op.get_bind(), checkfirst=True)
