"""Couriers: a courier role, what each courier covers, and delivery requests.

Revision ID: 0009
Revises: 0008
"""
import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

LIVE = "status IN ('requested','accepted','picked_up')"


def upgrade() -> None:
    op.create_table(
        "courier_profiles",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("vehicle", sa.String(20), nullable=False),
        sa.Column("provinces", sa.String(300), nullable=False),
        sa.Column("available", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "deliveries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("enquiry_id", sa.Integer(), sa.ForeignKey("enquiries.id"), nullable=False),
        sa.Column("courier_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("requested_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "status",
            sa.Enum("requested", "accepted", "picked_up", "delivered", "cancelled", name="deliverystatus", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("note", sa.String(300), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("picked_up_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_deliveries_enquiry_id", "deliveries", ["enquiry_id"])
    op.create_index("ix_deliveries_courier_id", "deliveries", ["courier_id"])
    op.create_index("uq_deliveries_one_live", "deliveries", ["enquiry_id"], unique=True, sqlite_where=sa.text(LIVE), postgresql_where=sa.text(LIVE))


def downgrade() -> None:
    op.drop_index("uq_deliveries_one_live", table_name="deliveries")
    op.drop_index("ix_deliveries_courier_id", table_name="deliveries")
    op.drop_index("ix_deliveries_enquiry_id", table_name="deliveries")
    op.drop_table("deliveries")
    op.drop_table("courier_profiles")
