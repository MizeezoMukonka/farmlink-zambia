"""Baseline: users, harvest plans, demand listings and offers.

People who started before migrations existed already have these tables, created
by the app. Each table is therefore only created when it is missing, so their
data is never touched.

Revision ID: 0001
Revises:
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _missing(name: str) -> bool:
    return not sa.inspect(op.get_bind()).has_table(name)


def upgrade() -> None:
    if _missing("users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("email", sa.String(254), nullable=False),
            sa.Column("hashed_password", sa.String(255), nullable=False),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("role", sa.String(20), nullable=False),
            sa.Column("buyer_type", sa.String(20), nullable=True),
            sa.Column("location", sa.String(120), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)

    if _missing("harvest_plans"):
        op.create_table(
            "harvest_plans",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("farmer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("crop", sa.String(60), nullable=False),
            sa.Column("quantity_kg", sa.Integer(), nullable=False),
            sa.Column("expected_date", sa.Date(), nullable=False),
            sa.Column("asking_price_per_kg", sa.Numeric(10, 2), nullable=False),
            sa.Column("location", sa.String(120), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_harvest_plans_farmer_id", "harvest_plans", ["farmer_id"])
        op.create_index("ix_harvest_plans_crop", "harvest_plans", ["crop"])

    if _missing("demand_listings"):
        op.create_table(
            "demand_listings",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("buyer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("crop", sa.String(60), nullable=False),
            sa.Column("quantity_kg", sa.Integer(), nullable=False),
            sa.Column("price_per_kg", sa.Numeric(10, 2), nullable=False),
            sa.Column("needed_by", sa.Date(), nullable=False),
            sa.Column("location", sa.String(120), nullable=False),
            sa.Column("is_open", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_demand_listings_buyer_id", "demand_listings", ["buyer_id"])
        op.create_index("ix_demand_listings_crop", "demand_listings", ["crop"])

    if _missing("offers"):
        op.create_table(
            "offers",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("harvest_id", sa.Integer(), sa.ForeignKey("harvest_plans.id"), nullable=False),
            sa.Column("demand_id", sa.Integer(), sa.ForeignKey("demand_listings.id"), nullable=False),
            sa.Column("quantity_offered_kg", sa.Integer(), nullable=False),
            sa.Column("quantity_confirmed_kg", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(20), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_offers_harvest_id", "offers", ["harvest_id"])
        op.create_index("ix_offers_demand_id", "offers", ["demand_id"])


def downgrade() -> None:
    # The baseline holds everyone's data, so it is deliberately not dropped.
    pass
