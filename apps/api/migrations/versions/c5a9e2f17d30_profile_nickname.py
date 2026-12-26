"""nickname and greeting preference"""
from alembic import op
import sqlalchemy as sa

revision = "c5a9e2f17d30"
down_revision = "b4e8d1a9c602"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("user_profiles", sa.Column("nickname", sa.String(), nullable=True))
    op.add_column("user_profiles", sa.Column("greeting_name_preference", sa.String(), nullable=False, server_default="display_name"))

def downgrade():
    op.drop_column("user_profiles", "greeting_name_preference")
    op.drop_column("user_profiles", "nickname")
