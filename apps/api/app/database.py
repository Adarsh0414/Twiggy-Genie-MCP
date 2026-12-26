import os
from sqlalchemy import create_engine, event

def make_engine(url=None):
    url = url or os.getenv("DATABASE_URL", "sqlite:///twiggy.db")
    for prefix in ("postgres://", "postgresql://"):  # hosts often give these
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
    # A hosted database closes idle connections; test each one before use.
    engine = create_engine(url, pool_pre_ping=True, pool_recycle=300)
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    return engine
