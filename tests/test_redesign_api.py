"""Additive API behaviour used by the redesigned web app."""
import uuid
import pytest
from test_auth import client, head
from test_cart import add, lunchtime, user

def signup(client):
    r = client.post("/api/auth/signup", json={"email": f"{uuid.uuid4().hex}@example.com", "password": "long-password"})
    assert r.status_code == 201
    return head(r.json()["token"])

def test_email_only_signup_needs_onboarding_before_ordering(client):
    h = signup(client)
    me = client.get("/api/me", headers=h).json()
    assert me["onboarded"] is False and me["address_line"] == "" and me["email"].endswith("@example.com")
    assert client.get("/api/cart", headers=h).json()["items"] == []
    assert client.patch("/api/me/profile", json={"onboarded": True}, headers=h).status_code == 422
    dish = client.get("/api/restaurants", headers=h).json()["restaurants"][0]["top_dishes"][0]["dish_id"]
    add(client, h, dish)
    assert client.post("/api/orders/preview", headers=h).json()["code"] == "ONBOARDING_REQUIRED"
    done = client.patch("/api/me/profile", json={"address_line": "12 MG Road", "onboarded": True}, headers=h)
    assert done.json()["onboarded"] is True
    assert client.patch("/api/me/profile", json={"onboarded": False}, headers=h).json()["onboarded"] is True
    assert client.post("/api/orders/preview", headers=h).json()["status"] == "AWAITING_USER_CONFIRMATION"

def test_short_address_rejected(client):
    body = {"email": "s@example.com", "password": "long-password", "address_line": "abc"}
    assert client.post("/api/auth/signup", json=body).status_code == 422

def test_browse_and_web_extras(client):
    a, b = user(client), user(client)
    places = client.get("/api/browse", headers=a).json()["restaurants"]
    assert places and all(d["veg_type"] == "veg" for p in places for d in p["dishes"])
    dish = client.get("/api/restaurants", headers=a).json()["restaurants"][0]["top_dishes"][0]["dish_id"]
    cart = add(client, a, dish, 2).json()
    assert cart["delivery"]["city"] == "Bengaluru" and cart["delivery"]["eta"] > 0
    cid = client.post("/api/orders/preview", headers=a).json()["confirmation_id"]
    order = client.post("/api/orders/place", json={"confirmation_id": cid}, headers=a).json()["order_id"]
    seen = client.get(f"/api/orders/{order}", headers=a).json()
    assert seen["items"][0]["quantity"] == 2 and seen["address"]
    assert client.get(f"/api/orders/{order}", headers=b).status_code == 404
    assert client.get("/api/cart", headers=a).json()["items"] == []


def test_every_city_lists_twenty_restaurants_with_dish_ids(client):
    for city in ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"):
        token = client.post("/api/eval/token", json={"diet": "nonveg", "allergens": [], "city": city, "budget": 500}).json()["token"]
        places = client.get("/api/browse", headers={"Authorization": f"Bearer {token}"}).json()["restaurants"]
        assert len(places) == 20
        assert all(d["dish_id"] and 0 <= d["spice_level"] <= 5 for p in places for d in p["dishes"])
