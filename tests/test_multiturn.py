"""Scripted model: proves state and guards across turns, not language understanding."""
import json
import httpx
from test_agent import Fake, server
from test_auth import BODY, client, head
from test_cart import lunchtime

def test_quantity_swap_budget_and_restriction(server):
    h = head(httpx.post(f"{server}/api/eval/token", json={**BODY, "allergens": []}).json()["token"])
    places = httpx.get(f"{server}/api/restaurants?limit=20", headers=h).json()["restaurants"]
    place = next(p for p in places if len(p["top_dishes"]) > 1)
    first, second = place["top_dishes"][:2]
    conv = []

    def say(message, *steps):
        Fake.steps[:] = steps
        r = httpx.post(f"{server}/api/chat/stream", headers=h, timeout=30,
                       json={"message": message, "conversation_id": conv[0] if conv else None})
        events = [json.loads(x[6:]) for x in r.text.splitlines() if x.startswith("data: ")]
        conv[:] = [events[0]["conversation_id"]]
        return httpx.get(f"{server}/api/cart", headers=h).json()

    def add(d, quantity=1, action="add"):
        return ("add_to_cart", {"dish_id": d["dish_id"], "quantity": quantity, "action": action})

    assert say("add it", add(first))["items"][0]["quantity"] == 1
    assert say("make it two", add(first, 2, "set"))["items"][0]["quantity"] == 2
    cart = say("swap it", ("add_to_cart", {"dish_id": first["dish_id"], "action": "remove"}), add(second))
    assert [i["dish_id"] for i in cart["items"]] == [second["dish_id"]]
    limit = second["price"] + 1
    assert say(f"keep it under ₹{limit}")["max_total"] == limit
    assert say("make it two", add(second, 2, "set"))["subtotal"] <= limit
    assert say("try", ("add_to_cart", {"dish_id": second["dish_id"], "quantity": 9, "max_total": 99999}))["subtotal"] <= limit
    if first["allergens"]:
        word = first["allergens"][0].replace("_", " ")
        ids = [i["dish_id"] for i in say(f"no {word} please", add(first))["items"]]
        assert first["dish_id"] not in ids
