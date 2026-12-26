import pytest
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy.orm import Session
from test_auth import client, head
from test_cart import add, lunchtime, user
from app.models import Dish
from app.services import catalog, orders

def filled(client, quantity=1, **over):
    h = user(client, **over)
    places = client.get("/api/restaurants?limit=20", headers=h).json()["restaurants"]
    dish = next(d for p in places for d in p["top_dishes"] if d["price"] >= 101)
    assert add(client, h, dish["dish_id"], quantity).status_code == 200
    return h, dish["dish_id"]

def preview(client, h):
    return client.post("/api/orders/preview", headers=h).json()

def place(client, h, cid):
    return client.post("/api/orders/place", headers=h, json={"confirmation_id": cid})

def test_place_once_only_and_owner_only(client):
    h, _ = filled(client)
    other, _ = filled(client)
    cid = preview(client, h)["confirmation_id"]
    assert client.post("/api/orders/place", headers=h, json={}).status_code == 422
    assert place(client, h, "made-up").status_code == 409
    assert place(client, other, cid).status_code == 409
    order = place(client, h, cid).json()["order_id"]
    assert place(client, h, cid).status_code == 409
    assert client.get(f"/api/orders/{order}", headers=other).status_code == 404
    assert client.post(f"/api/orders/{order}/cancel", headers=other).status_code == 404
    assert client.post(f"/api/orders/{order}/cancel", headers=h).json()["status"] == "CANCELLED"

def test_stale_and_expired(client, monkeypatch):
    h, dish = filled(client)
    cid = preview(client, h)["confirmation_id"]
    add(client, h, dish)
    assert place(client, h, cid).status_code == 409
    monkeypatch.setattr(orders, "CONFIRM_TTL", -1)
    assert place(client, h, preview(client, h)["confirmation_id"]).status_code == 409

def test_closure_and_price_change_after_preview(client, monkeypatch):
    h, dish = filled(client)
    cid = preview(client, h)["confirmation_id"]
    with monkeypatch.context() as m:
        m.setattr(orders, "orderable", lambda r: False)
        assert place(client, h, cid).json()["code"] == "RESTAURANT_CLOSED"
    with Session(client.app.state.engine) as s:
        row = s.get(Dish, dish)
        row.price += 1
        s.commit()
        try:
            assert place(client, h, cid).json()["code"] == "PRICE_CHANGED"
        finally:
            row.price -= 1
            s.commit()

def test_high_value_needs_two_steps(client):
    h, dish = filled(client, 20)
    first = preview(client, h)
    assert first["status"] == "HIGH_VALUE_ACK_REQUIRED" and "confirmation_id" not in first
    assert client.post("/api/cart/high-value-ack", headers=h).status_code == 200
    add(client, h, dish, 19, "set")
    add(client, h, dish, 20, "set")
    assert "confirmation_id" not in preview(client, h)  # old acknowledgement is stale
    client.post("/api/cart/high-value-ack", headers=h)
    assert place(client, h, preview(client, h)["confirmation_id"]).status_code == 200

def test_concurrent_place_creates_one_order(client):
    h, _ = filled(client)
    cid = preview(client, h)["confirmation_id"]
    with ThreadPoolExecutor(2) as pool:
        codes = sorted(r.status_code for r in pool.map(lambda _: place(client, h, cid), range(2)))
    assert codes == [200, 409]
    assert len(client.get("/api/orders", headers=h).json()["orders"]) == 1

def test_second_request_overtaken_midway_is_refused_as_used(client, monkeypatch):
    """Forces the race above: another request places the order after this one has read the confirmation."""
    if client.app.state.engine.dialect.name != "sqlite":
        pytest.skip("Models SQLite's lack of row locks; with real locks the nested call would wait forever.")
    h, _ = filled(client)
    cid = preview(client, h)["confirmation_id"]
    real, first = orders.check, []

    def overtaken(s, user_id, cart):
        if not first:
            first.append(None)
            with Session(client.app.state.engine) as other:
                first[0] = orders.place(other, user_id, cid)
        return real(s, user_id, cart)

    monkeypatch.setattr(orders, "check", overtaken)
    second = place(client, h, cid)
    assert first[0]["ok"] and second.status_code == 409 and second.json()["code"] == "INVALID_CONFIRMATION"
    assert len(client.get("/api/orders", headers=h).json()["orders"]) == 1

def test_lifecycle_and_late_cancel(client):
    h, _ = filled(client)
    order = place(client, h, preview(client, h)["confirmation_id"]).json()["order_id"]
    for _ in range(5):
        with Session(client.app.state.engine) as s:
            orders.advance(s, 0)
    seen = client.get(f"/api/orders/{order}", headers=h).json()
    assert [e["status"] for e in seen["history"]] == orders.FLOW
    assert client.post(f"/api/orders/{order}/cancel", headers=h).status_code == 409
