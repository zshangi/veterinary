"""marketplace, dog walkers and addresses
Revision ID: 0011_marketplace
Revises: 0010_triage_foundation
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0011_marketplace"
down_revision = "0010_triage_foundation"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'dog_walker'")
    status = postgresql.ENUM("pending", "approved", "rejected", name="marketplace_verification_status", create_type=False)
    status.create(bind, checkfirst=True)
    op.create_table("product_categories", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("name", sa.String(120), nullable=False), sa.Column("parent_id", sa.Integer(), sa.ForeignKey("product_categories.id", ondelete="CASCADE")), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_product_categories_parent_id", "product_categories", ["parent_id"])
    op.create_table("products", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("category_id", sa.Integer(), sa.ForeignKey("product_categories.id", ondelete="RESTRICT"), nullable=False), sa.Column("name", sa.String(180), nullable=False), sa.Column("price", sa.Numeric(12, 2), nullable=False), sa.Column("description", sa.Text()), sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False), sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_products_category_id", "products", ["category_id"])
    op.create_table("dog_walker_profiles", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False), sa.Column("full_name", sa.String(120), nullable=False), sa.Column("phone_number", sa.String(32)), sa.Column("biography", sa.Text()), sa.Column("service_area", sa.String(240)), sa.Column("verification_status", status, server_default="pending", nullable=False), sa.Column("is_public", sa.Boolean(), server_default="false", nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_dog_walker_profiles_verification_status", "dog_walker_profiles", ["verification_status"])
    op.create_table("dog_walker_availability", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("dog_walker_profile_id", sa.Integer(), sa.ForeignKey("dog_walker_profiles.id", ondelete="CASCADE"), nullable=False), sa.Column("weekday", sa.Integer(), nullable=False), sa.Column("start_time", sa.Time(), nullable=False), sa.Column("end_time", sa.Time(), nullable=False))
    op.create_index("ix_dog_walker_availability_dog_walker_profile_id", "dog_walker_availability", ["dog_walker_profile_id"])
    op.create_table("customer_addresses", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("customer_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("label", sa.String(80), nullable=False), sa.Column("address", sa.String(600), nullable=False), sa.Column("postal_code", sa.String(20)), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_customer_addresses_customer_id", "customer_addresses", ["customer_id"])
    op.create_table("dog_walker_bookings", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("dog_walker_profile_id", sa.Integer(), sa.ForeignKey("dog_walker_profiles.id", ondelete="CASCADE"), nullable=False), sa.Column("customer_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("address_id", sa.Integer(), sa.ForeignKey("customer_addresses.id", ondelete="RESTRICT"), nullable=False), sa.Column("booking_date", sa.Date(), nullable=False), sa.Column("start_at", sa.DateTime(timezone=True), nullable=False), sa.Column("end_at", sa.DateTime(timezone=True), nullable=False), sa.Column("status", sa.String(30), server_default="pending", nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_dog_walker_bookings_start_at", "dog_walker_bookings", ["start_at"])

def downgrade():
    for table in ("dog_walker_bookings", "customer_addresses", "dog_walker_availability", "dog_walker_profiles", "products", "product_categories"):
        op.drop_table(table)
