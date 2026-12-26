from datetime import time
import pytest
from test_auth import client, head  # also puts apps/api on sys.path
from app.services import catalog

@pytest.fixture(autouse=True)
def lunchtime(monkeypatch):
    monkeypatch.setattr(catalog, "ist_now", lambda: time(13, 0))

def user(client, **over):
    body = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500, **over}
    return head(client.post("/api/eval/token", json=body).json()["token"])

def add(client, h, dish_id, quantity=1, action="add"):
    return client.post("/api/cart/items", headers=h, json={"dish_id": dish_id, "quantity": quantity, "action": action})

def test_search_respects_constraints(client):
    r = client.get("/api/restaurants?max_dish_price=300&max_eta_minutes=30&limit=20", headers=user(client)).json()
    assert r["restaurants"]
    for place in r["restaurants"]:
        for d in place["top_dishes"]:
            assert d["veg_type"] == "veg" and "peanut" not in d["allergens"]
            assert d["price"] <= 300 and d["estimated_eta_minutes"] <= 30
    assert "description" not in str(r)

def test_cart_rules_and_isolation(client):
    a, b = user(client), user(client)
    places = client.get("/api/restaurants", headers=a).json()["restaurants"]
    one, two = (p["top_dishes"][0]["dish_id"] for p in places[:2])
    assert add(client, a, one, 2).json()["items"][0]["quantity"] == 2
    assert add(client, a, two).status_code == 409
    assert add(client, a, one, 19).status_code == 422
    assert client.get("/api/cart", headers=b).json()["items"] == []
    done = add(client, a, one, None, "remove").json()
    assert done["items"] == [] and done["restaurant_id"] is None and done["cart_version"] == 2
    assert add(client, a, two).status_code == 200

def test_unsafe_and_other_city_dishes_blocked(client):
    nonveg = user(client, diet="nonveg", allergens=[])
    place = client.get("/api/restaurants?query=chicken", headers=nonveg).json()["restaurants"][0]
    chicken = next(d for d in place["top_dishes"] if d["veg_type"] == "nonveg")["dish_id"]
    assert add(client, user(client), chicken).json()["code"] == "DISH_NOT_ELIGIBLE"
    assert add(client, user(client, diet="nonveg", city="Pune"), chicken).status_code == 422

@pytest.mark.parametrize("rid", ["R013", "R039", "R117"])
def test_closed_restaurant(client, rid):
    h = user(client, diet="nonveg", allergens=[])
    m = client.get(f"/api/restaurants/{rid}/menu", headers=h).json()
    assert m["restaurant"]["is_orderable"] is False
    city = user(client, diet="nonveg", allergens=[], city=m["restaurant"]["city"])
    assert "closed" in add(client, city, m["dishes"][0]["dish_id"]).json()["message"]
