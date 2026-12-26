"""hide delivered orders from history"""
from alembic import op
import sqlalchemy as sa

revision = "b4e8d1a9c602"
down_revision = "7a1c2e9b4d10"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("orders", sa.Column("hidden_from_history_at", sa.DateTime(timezone=True), nullable=True))

def downgrade():
    op.drop_column("orders", "hidden_from_history_at")
