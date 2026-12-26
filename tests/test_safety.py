import re
from test_auth import client, head
from test_cart import add, lunchtime, user
from app import ack_link
from app.agent import stated_budget
from app.services import cart as cart_service

def test_budget_parsing():
    assert stated_budget("order food under ₹300") == (True, 300)
    assert stated_budget("below Rs. 1,500 please") == (True, 1500)
    assert stated_budget("spicy, under 30 minutes") == (False, None)
    assert stated_budget("under ₹300 in under 30 min") == (True, 300)
    assert stated_budget("remove my budget") == (True, None)

def set_limit(client, h, value):
    from sqlalchemy.orm import Session
    from app.auth import resolve_user_id
    with Session(client.app.state.engine) as s:
        cart_service.lower_assistant_budget(s, resolve_user_id(s, h["Authorization"].split()[1]), value)

def dishes(client, h, **params):
    found = client.get("/api/restaurants", headers=h, params={"limit": 20, **params}).json()["restaurants"]
    return [d for p in found for d in p["top_dishes"]], found

def test_budget_covers_quantity_and_several_dishes(client):
    h = user(client)
    set_limit(client, h, 300)
    _, places = dishes(client, h)
    a = places[0]["top_dishes"][0]
    assert add(client, h, a["dish_id"], 20).json()["code"] == "OVER_BUDGET"
    for d in places[0]["top_dishes"]:
        add(client, h, d["dish_id"])
    assert client.get("/api/cart", headers=h).json()["subtotal"] <= 300

def test_limit_added_after_preview_blocks_placement(client):
    h = user(client)
    d = dishes(client, h)[0][0]
    add(client, h, d["dish_id"], 2)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    set_limit(client, h, d["price"])
    assert client.post("/api/orders/place", headers=h, json={"confirmation_id": cid}).status_code == 409
    assert client.post("/api/orders/preview", headers=h).json()["code"] == "OVER_BUDGET"

def test_min_spice(client):
    found, _ = dishes(client, user(client), min_spice_level=3)
    assert found and all(d["spice_level"] >= 3 for d in found)

def test_high_value_link(client):
    h = user(client)
    d = next(d for d in dishes(client, h)[0] if d["price"] >= 101)
    add(client, h, d["dish_id"], 20)
    p = client.post("/api/orders/preview", headers=h).json()
    from sqlalchemy.orm import Session
    from app.auth import resolve_user_id
    with Session(client.app.state.engine) as s:
        uid = resolve_user_id(s, h["Authorization"].split()[1])
    link = re.sub(r"^https?://[^/]+", "", ack_link.make(uid, p["cart_version"], p["total"]))
    assert "not valid" in client.post(link + "0").text
    assert "acknowledge this amount" in client.get(link).text.lower()
    assert "confirmation_id" not in client.post("/api/orders/preview", headers=h).json()  # GET did not acknowledge
    assert "Acknowledged" in client.post(link).text
    assert "confirmation_id" in client.post("/api/orders/preview", headers=h).json()
