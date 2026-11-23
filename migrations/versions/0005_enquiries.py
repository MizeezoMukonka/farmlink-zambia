"""Purchase enquiries: a buyer asks a farmer to sell part of a listing.

Revision ID: 0005
Revises: 0004
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "enquiries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("listing_id", sa.Integer(), sa.ForeignKey("harvest_plans.id"), nullable=False),
        sa.Column("buyer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("message", sa.String(500), nullable=False, server_default=""),
        sa.Column(
            "status",
            sa.Enum("pending", "accepted", "rejected", "cancelled", "completed", name="enquirystatus", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("response", sa.String(300), nullable=False, server_default=""),
        sa.Column("buyer_seen", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_enquiries_listing_id", "enquiries", ["listing_id"])
    op.create_index("ix_enquiries_buyer_id", "enquiries", ["buyer_id"])


def downgrade() -> None:
    op.drop_index("ix_enquiries_buyer_id", table_name="enquiries")
    op.drop_index("ix_enquiries_listing_id", table_name="enquiries")
    op.drop_table("enquiries")
