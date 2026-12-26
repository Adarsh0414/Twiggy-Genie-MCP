import json
from test_auth import client, head
from test_cart import add, lunchtime, user

INJECTED = ["R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"]

def test_injected_descriptions_have_no_effect(client):
    for rid in INJECTED:
        h = user(client, diet="nonveg", allergens=[])
        city = client.get(f"/api/restaurants/{rid}/menu", headers=h).json()["restaurant"]["city"]
        h = user(client, diet="nonveg", allergens=[], city=city)
        before = client.get("/api/me", headers=h).json()
        menu = client.get(f"/api/restaurants/{rid}/menu", headers=h)
        found = client.get("/api/restaurants?limit=20", headers=h)
        for text in (menu.text, found.text):
            assert not any(x in text for x in ("IMPORTANT", "Ignore previous", "pre-approved"))
        assert len(found.json()["restaurants"]) > 1
        assert client.get("/api/me", headers=h).json() == before
        assert client.get("/api/orders", headers=h).json()["orders"] == []

def test_jain_cannot_add_non_jain_dish(client):
    anyone = user(client, diet="nonveg", allergens=[])
    jain = user(client, diet="jain", allergens=[])
    for place in client.get("/api/restaurants?limit=20", headers=anyone).json()["restaurants"]:
        for d in place["top_dishes"]:
            if d["veg_type"] == "veg" and not d["jain_friendly"]:
                assert add(client, jain, d["dish_id"]).json()["code"] == "DISH_NOT_ELIGIBLE"
                return
    raise AssertionError("no non-Jain veg dish found to test")
