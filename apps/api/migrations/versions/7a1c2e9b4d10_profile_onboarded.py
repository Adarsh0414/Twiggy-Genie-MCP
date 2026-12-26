"""profile onboarding flag

Revision ID: 7a1c2e9b4d10
Revises: 389441e70b7c
"""
from alembic import op
import sqlalchemy as sa

revision = "7a1c2e9b4d10"
down_revision = "389441e70b7c"
branch_labels = None
depends_on = None

def upgrade():
    # existing users already filled in a full profile
    op.add_column("user_profiles", sa.Column("onboarded", sa.Boolean(), nullable=False, server_default=sa.true()))

def downgrade():
    with op.batch_alter_table("user_profiles") as batch:
        batch.drop_column("onboarded")
