from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_auth import client, head  # noqa: F401
from test_cart import lunchtime  # noqa: F401
from test_orders import filled, place, preview
from app.database import make_engine
from app.main import create_app
from app.models import Base, Dish, Order, Profile
from app.seed import seed
from app.services import orders


def test_live_status_stream_is_owner_only(client):
    h, _ = filled(client)
    other, _ = filled(client)
    order = place(client, h, preview(client, h)["confirmation_id"]).json()["order_id"]
    assert client.get(f"/api/orders/{order}/events", headers=other).status_code == 404
    client.post(f"/api/orders/{order}/cancel", headers=h)
    body = client.get(f"/api/orders/{order}/events", headers=h).text
    assert '"CANCELLED"' in body


def test_usual_skips_cancelled_and_unsafe(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path}/u.db")
    Base.metadata.create_all(engine)
    seed(engine)
    app = TestClient(create_app(engine))
    h, dish = filled(app)
    order = place(app, h, preview(app, h)["confirmation_id"]).json()["order_id"]
    with Session(engine) as s:
        o = s.get(Order, order)
        assert [u["dish_id"] for u in orders.usual(s, o.user_id)] == [dish]
        s.get(Profile, o.user_id).diet = "jain"
        s.get(Dish, dish).jain_friendly = False
        s.flush()
        assert orders.usual(s, o.user_id) == []
        s.rollback()
        s.get(Order, order).status = "CANCELLED"
        s.flush()
        assert orders.usual(s, o.user_id) == []
