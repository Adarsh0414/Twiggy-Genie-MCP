"""profile order limit and per-conversation chat budget

Revision ID: d7f3b2a91c45
Revises: c5a9e2f17d30
"""
from alembic import op
import sqlalchemy as sa

revision = "d7f3b2a91c45"
down_revision = "c5a9e2f17d30"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("user_profiles", sa.Column("order_limit_amount", sa.Integer(), nullable=True))
    op.add_column("conversations", sa.Column("budget_limit", sa.Integer(), nullable=True))
    op.add_column("carts", sa.Column("conversation_id", sa.String(length=36), nullable=True))
    # Old carts.max_total values came from one-off chat requests. They are cleared, not promoted to a
    # Profile limit. The version bump voids previews made under them.
    op.execute("UPDATE carts SET max_total = NULL, version = version + 1 WHERE max_total IS NOT NULL")

def downgrade():
    op.drop_column("carts", "conversation_id")
    op.drop_column("conversations", "budget_limit")
    op.drop_column("user_profiles", "order_limit_amount")
