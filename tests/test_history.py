from sqlalchemy.orm import Session
from test_cart import lunchtime
from test_auth import client
from test_orders import filled, place, preview
from app.services import orders

def ordered(client, deliver):
    h, _ = filled(client)
    oid = place(client, h, preview(client, h)["confirmation_id"]).json()["order_id"]
    if deliver:
        with Session(client.app.state.engine) as s:
            for old, new in zip(orders.FLOW, orders.FLOW[1:]):
                orders.move(s, oid, old, new, "simulator")
            s.commit()
    return h, oid

def listed(client, h):
    return [o["order_id"] for o in client.get("/api/orders", headers=h).json()["orders"]]

def test_hide_one_is_owner_only(client):
    h, oid = ordered(client, True)
    other, theirs = ordered(client, True)
    assert client.delete(f"/api/orders/history/{oid}", headers=other).status_code == 404
    assert client.delete(f"/api/orders/history/{oid}", headers=h).json()["hidden"] == 1
    assert listed(client, h) == [] and listed(client, other) == [theirs]
    assert client.get(f"/api/orders/{oid}", headers=h).json()["status"] == "DELIVERED"

def test_active_orders_cannot_be_hidden(client):
    h, oid = ordered(client, False)
    assert client.delete(f"/api/orders/history/{oid}", headers=h).status_code >= 400
    assert client.delete("/api/orders/history", headers=h).json()["hidden"] == 0
    assert listed(client, h) == [oid]

def test_bulk_hides_only_own_and_keeps_cart(client):
    h, _ = ordered(client, True)
    other, theirs = ordered(client, True)
    before = client.get("/api/cart", headers=h).json()
    assert client.delete("/api/orders/history", headers=h).json()["hidden"] == 1
    assert listed(client, h) == [] and listed(client, other) == [theirs]
    assert client.get("/api/cart", headers=h).json() == before
