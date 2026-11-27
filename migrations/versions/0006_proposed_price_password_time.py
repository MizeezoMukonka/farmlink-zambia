"""A buyer's optional proposed price on an enquiry, and when a password last changed.

Revision ID: 0006
Revises: 0005
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("enquiries") as batch:
        batch.add_column(sa.Column("proposed_price", sa.Numeric(10, 2), nullable=True))
    with op.batch_alter_table("users") as batch:
        # Tokens issued before this moment stop working. NULL means the password was never changed.
        batch.add_column(sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("password_changed_at")
    with op.batch_alter_table("enquiries") as batch:
        batch.drop_column("proposed_price")
