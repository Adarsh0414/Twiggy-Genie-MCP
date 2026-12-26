import os, subprocess, sys
from pathlib import Path
import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

root = Path(__file__).parents[1]
sys.path.insert(0, str(root / "apps/api"))
from app.database import make_engine
from app.models import *
from app.seed import seed

@pytest.fixture(scope="module")
def engine(tmp_path_factory):
    # Set TEST_DATABASE_URL to an EMPTY throwaway database to test PostgreSQL.
    url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp_path_factory.mktemp('db')}/t.db"
    env = {**os.environ, "DATABASE_URL": url}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=root, env=env, check=True)
    e = make_engine(url)
    seed(e); seed(e)  # twice: must be idempotent
    return e

def test_counts_and_ids(engine):
    with Session(engine) as s:
        assert [s.scalar(select(func.count()).select_from(m)) for m in (Restaurant, Dish, CityCentroid)] == [120, 3000, 6]
        assert s.get(Restaurant, "R001") and s.get(Dish, "D3000")

def test_centroids_match_spec(engine):
    with Session(engine) as s:
        c = s.get(CityCentroid, "Bengaluru")
        assert (c.lat, c.lng) == pytest.approx((12.96801, 77.58710), abs=1e-4)

def test_one_cart_per_user(engine):
    with Session(engine) as s:
        u = User(email="a@example.com", password_hash="x")
        s.add(u); s.flush()
        s.add(Cart(user_id=u.id)); s.flush()
        s.add(Cart(user_id=u.id))
        with pytest.raises(IntegrityError):
            s.flush()
