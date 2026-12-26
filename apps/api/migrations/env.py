from alembic import context
from app.database import make_engine
from app.models import Base

with make_engine().connect() as conn:
    context.configure(connection=conn, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
