"""Part 1: budget and city carry over, and empty results name the real blocker."""
import json
import httpx
from test_agent import Fake, server
from test_auth import BODY, client, head
from test_cart import lunchtime
from app.agent import stated_budget, stated_city
from app.services import catalog

CITIES = ["Bengaluru", "Hyderabad"]

def test_new_limit_phrases():
    assert stated_budget("increase the budget to 1000") == (True, 1000)
    assert stated_budget("Increase the budget to ₹1,000.") == (True, 1000)
    assert stated_budget("raise it to Rs 800") == (True, 800)
    assert stated_budget("increase the budget from 300 to 1000") == (True, 1000)
    assert stated_budget("increase it to 2") == (False, None)

def test_city_named_last_wins():
    assert stated_city(["in Bangalore", "increase the budget to 1000"], CITIES) == "Bengaluru"
    assert stated_city(["in Bengaluru", "check Hyderabad"], CITIES) == "Hyderabad"
    assert stated_city(["something sweet"], CITIES) is None

def test_budget_and_city_carry_over(server):
    h = head(httpx.post(f"{server}/api/eval/token", json={**BODY, "allergens": []}).json()["token"])
    home = httpx.get(f"{server}/api/me", headers=h).json()["city"]
    other = "Hyderabad" if home != "Hyderabad" else "Bengaluru"
    conv = []

    def say(message):
        Fake.steps[:] = [("search_restaurants", {})]
        text = httpx.post(f"{server}/api/chat/stream", headers=h, timeout=30,
                          json={"message": message, "conversation_id": conv[0] if conv else None}).text
        events = [json.loads(x[6:]) for x in text.splitlines() if x.startswith("data: ")]
        conv[:] = [events[0]["conversation_id"]]
        args = next(e["arguments"] for e in events if e["type"] == "tool_call_start")
        dishes = next((e["dishes"] for e in events if e["type"] == "recommendations"), [])
        return args, dishes

    say(f"something in {other} under ₹150")
    args, dishes = say("increase the budget to 1000")
    assert args["city"] == other and dishes
    assert httpx.get(f"{server}/api/cart", headers=h).json()["max_total"] == 1000
    assert httpx.get(f"{server}/api/me", headers=h).json()["city"] == home

def test_empty_reasons():
    assert "closed" in catalog.why_empty("Bengaluru", 300, 4, False)
    assert "higher budget" in catalog.why_empty("Bengaluru", 100, 0, True)
    assert "no restaurants" not in catalog.why_empty("Bengaluru", 300, 0, False).lower()
