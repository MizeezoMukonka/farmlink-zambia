"""Marketplace listing details and produce photos.

Existing harvest plans become listings: category is guessed from the crop name,
the unit is kg, and everything else starts empty. No data is removed.

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

# Same idea as app/catalog.py, copied so this migration never changes if the app list does.
CATEGORY_OF = {
    "vegetables": ["tomatoes", "tomato", "cabbage", "onions", "rape", "carrots", "green beans", "pumpkin", "okra", "spinach"],
    "cereals_grains": ["green maize", "maize", "rice", "sorghum", "millet", "wheat"],
    "legumes": ["groundnuts", "soya beans", "beans", "cowpeas"],
    "root_crops": ["sweet potatoes", "cassava", "irish potatoes", "potatoes"],
    "fruits": ["bananas", "mangoes", "oranges", "avocados", "pineapples"],
    "livestock": ["goats", "cattle", "pigs", "sheep"],
    "poultry": ["chickens", "broilers", "eggs", "village chickens"],
}


def upgrade() -> None:
    with op.batch_alter_table("harvest_plans") as batch:
        batch.add_column(sa.Column("category", sa.String(30), nullable=False, server_default="other"))
        batch.add_column(sa.Column("unit", sa.String(10), nullable=False, server_default="kg"))
        batch.add_column(sa.Column("minimum_order", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("description", sa.String(500), nullable=False, server_default=""))
        batch.add_column(sa.Column("quality", sa.String(120), nullable=False, server_default=""))
        batch.add_column(sa.Column("currency", sa.String(3), nullable=False, server_default="ZMW"))
        batch.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))

    bind = op.get_bind()
    bind.execute(sa.text("UPDATE harvest_plans SET updated_at = created_at"))
    for category, crops in CATEGORY_OF.items():
        for crop in crops:
            bind.execute(
                sa.text("UPDATE harvest_plans SET category = :c WHERE crop = :crop"), {"c": category, "crop": crop}
            )

    op.create_table(
        "produce_images",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("harvest_id", sa.Integer(), sa.ForeignKey("harvest_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("filename", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_produce_images_harvest_id", "produce_images", ["harvest_id"])


def downgrade() -> None:
    op.drop_table("produce_images")
    with op.batch_alter_table("harvest_plans") as batch:
        for col in ("updated_at", "currency", "quality", "description", "minimum_order", "unit", "category"):
            batch.drop_column(col)
