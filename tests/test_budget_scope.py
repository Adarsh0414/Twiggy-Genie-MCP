"""Profile order limit (persistent) vs chat budget (one conversation) vs preferred budget (advice).

Real server, real routes, real MCP client. Only the language model is scripted.
Numbers in test names match the acceptance list in the task.
"""
import asyncio, json, os, sqlite3, subprocess, sys, uuid
from pathlib import Path

import httpx, httpx2, pytest
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from test_agent import Fake, server
from test_auth import client, head  # also puts apps/api on sys.path
from test_cart import lunchtime
from app.agent import typed

ROOT = Path(__file__).resolve().parents[1]


class User:
    def __init__(self, url, budget=500, token=None):
        self.url = url
        self.token = token or httpx.post(f"{url}/api/eval/token", json={
            "diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": budget}).json()["token"]

    def get(self, path, **params):
        return httpx.get(self.url + path, headers=head(self.token), params=params).json()

    def post(self, path, body=None):
        return httpx.post(self.url + path, headers=head(self.token), json=body)

    def limit(self, value):
        return httpx.patch(f"{self.url}/api/me/profile", headers=head(self.token), json={"order_limit_amount": value})

    def cart(self):
        return self.get("/api/cart")

    def add(self, dish, quantity=1, action="add"):
        return self.post("/api/cart/items", {"dish_id": dish["dish_id"], "quantity": quantity, "action": action})

    def say(self, message, conv=None, *steps):
        Fake.steps[:] = steps
        r = httpx.post(f"{self.url}/api/chat/stream", headers=head(self.token), timeout=30,
                       json={"message": message, "conversation_id": conv})
        events = [json.loads(x[6:]) for x in r.text.splitlines() if x.startswith("data: ")]
        return events[0]["conversation_id"], events

    def new_chat(self):
        return self.post("/api/chat/new").json()["conversation_id"]

    def resume(self, conv):
        return self.post(f"/api/chat/{conv}/resume")

    def dish(self, low=100, high=200):
        """One eligible dish priced in [low, high]."""
        for place in self.get("/api/browse")["restaurants"]:
            for d in place["dishes"]:
                if place["is_orderable"] and low <= d["price"] <= high:
                    return d
        raise AssertionError("no dish in range")

    def mcp(self, name, args=None):
        async def call():
            async with httpx2.AsyncClient(headers=head(self.token), timeout=30) as hc:
                async with Client(streamable_http_client(self.url + "/mcp", http_client=hc)) as m:
                    return (await m.call_tool(name, args or {})).structured_content
        return asyncio.run(call())


def copies(dish, above):
    """Smallest quantity whose total is above an amount."""
    return above // dish["price"] + 1


def test_01_02_03_04_chat_budget_lives_in_one_conversation(server):
    u = User(server)
    a, _ = u.say("find dinner under ₹300")
    assert u.cart()["chat_budget"] == 300 == u.cart()["max_total"]
    u.say("show me something else", a)
    assert u.cart()["chat_budget"] == 300
    dish = u.dish()
    u.say("add it", a, ("add_to_cart", {"dish_id": dish["dish_id"], "quantity": 1}))
    refused = u.add(dish, copies(dish, 300), "set")
    assert refused.status_code == 422 and "this chat's budget" in refused.json()["message"]
    u.say("make the budget to ₹500", a)
    assert u.cart()["chat_budget"] == 500
    u.say("remove my budget", a)
    assert u.cart()["max_total"] is None and u.add(dish, copies(dish, 500), "set").status_code == 200


def test_05_06_07_new_chat_drops_only_the_budget_and_resume_restores_it(server):
    u = User(server)
    a, _ = u.say("under ₹300")
    dish = u.dish()
    assert u.add(dish).status_code == 200
    before = u.cart()
    b = u.new_chat()
    after = u.cart()
    assert b != a and after["items"] == before["items"] and after["max_total"] is None
    assert after["cart_version"] > before["cart_version"]
    u.say("hello", b)
    assert u.cart()["max_total"] is None
    assert u.resume(a).status_code == 200 and u.cart()["chat_budget"] == 300
    u.say("still there?", b)  # talking in B switches back to B's (empty) budget
    assert u.cart()["max_total"] is None


def test_07_warnings_are_recalculated(server):
    u = User(server)
    dish = u.dish()
    assert u.add(dish, copies(dish, 300)).status_code == 200
    u.say("keep it below ₹300")
    assert any("this chat's budget" in w for w in u.cart()["warnings"])
    u.new_chat()
    assert u.cart()["warnings"] == [] and u.cart()["items"]


def test_05_first_message_without_an_id_is_a_new_conversation(server):
    u = User(server)
    u.say("under ₹300")
    u.say("hello")  # no conversation_id: a different conversation
    assert u.cart()["max_total"] is None


def test_08_users_are_isolated(server):
    a, b = User(server), User(server)
    conv, _ = a.say("under ₹300")
    assert b.cart()["max_total"] is None
    assert b.resume(conv).status_code == 404
    assert b.post("/api/chat/stream", {"message": "under ₹60", "conversation_id": conv}).status_code == 404
    assert a.cart()["chat_budget"] == 300 and b.cart()["max_total"] is None
    assert httpx.post(f"{server}/api/chat/new").status_code == 401


def test_09_old_preview_is_void_after_new_chat(server):
    u = User(server)
    a, _ = u.say("under ₹900")
    u.add(u.dish())
    old = u.post("/api/orders/preview").json()["confirmation_id"]
    u.new_chat()
    assert u.post("/api/orders/place", {"confirmation_id": old}).status_code == 409
    u.resume(a)  # coming back does not revive it either
    assert u.post("/api/orders/place", {"confirmation_id": old}).status_code == 409
    assert u.get("/api/orders")["orders"] == []


def test_09_chat_yes_after_new_chat_places_nothing(server):
    u = User(server)
    u.add(u.dish())
    a, _ = u.say("review", None, ("preview_order", {}))
    u.new_chat()
    u.say("yes", a)
    assert u.get("/api/orders")["orders"] == []


def test_10_11_12_profile_limit_set_change_disable(server):
    u = User(server)
    dish = u.dish()
    many = copies(dish, 1000)
    assert u.limit(1000).json()["order_limit_amount"] == 1000
    refused = u.add(dish, many)
    assert refused.status_code == 422 and "Profile order limit" in refused.json()["message"]
    # Genie, through the real MCP tool
    _, events = u.say("add lots", None, ("add_to_cart", {"dish_id": dish["dish_id"], "quantity": many}))
    assert any(e["type"] == "tool_call_result" and not e["success"] for e in events) and u.cart()["items"] == []
    u.limit(1500)
    assert u.add(dish, many).status_code == 200
    assert u.add(dish, copies(dish, 1500), "set").status_code == 422
    assert u.limit(None).json()["order_limit_amount"] is None
    assert u.add(dish, copies(dish, 1500), "set").status_code == 200 and u.cart()["max_total"] is None


@pytest.mark.parametrize("bad", [0, 49, -5, 100_001, 500.5, 500.0, "500", True])
def test_profile_limit_validation_never_clamps(server, bad):
    u = User(server)
    u.limit(800)
    assert u.limit(bad).status_code == 422
    assert u.get("/api/me")["order_limit_amount"] == 800


def test_profile_limit_bounds_are_accepted(server):
    u = User(server)
    for value in (50, 100_000):
        assert u.limit(value).json()["order_limit_amount"] == value


def test_13_14_limit_survives_logout_new_chat_and_remove_my_budget(server):
    email, password = f"{uuid.uuid4().hex}@example.com", "long-password"
    token = httpx.post(f"{server}/api/auth/signup", json={"email": email, "password": password}).json()["token"]
    u = User(server, token=token)
    u.limit(700)
    a, _ = u.say("under ₹300")
    u.say("remove my budget", a)
    assert u.cart()["max_total"] == 700 and u.cart()["order_limit"] == 700
    u.say("under ₹300", a)
    u.post("/api/auth/logout")
    u.token = httpx.post(f"{server}/api/auth/login", json={"email": email, "password": password}).json()["token"]
    state = u.cart()
    assert (state["order_limit"], state["chat_budget"], state["max_total"]) == (700, None, 700)
    u.new_chat()
    assert u.get("/api/me")["order_limit_amount"] == 700 and u.cart()["max_total"] == 700


def test_15_external_mcp_cannot_get_past_the_profile_limit(server):
    u = User(server)
    u.limit(300)
    dish = u.dish()
    args = {"dish_id": dish["dish_id"], "quantity": copies(dish, 300), "max_total": 99999}
    r = u.mcp("add_to_cart", args)
    assert not r["ok"] and r["code"] == "OVER_BUDGET" and u.cart()["items"] == []


def test_mcp_max_total_is_tighten_only_and_ends_with_the_order(server):
    u = User(server)
    dish = u.dish()
    assert u.mcp("add_to_cart", {"dish_id": dish["dish_id"], "quantity": 1, "max_total": 400})["ok"]
    u.mcp("add_to_cart", {"dish_id": dish["dish_id"], "action": "set", "quantity": 1, "max_total": 9000})
    assert u.cart()["assistant_budget"] == 400
    preview = u.mcp("preview_order")
    assert u.mcp("place_order", {"confirmation_id": preview["confirmation_id"]})["ok"]
    assert u.cart()["max_total"] is None


def test_16_preview_and_place_reject_totals_above_the_profile_limit(server):
    u = User(server)
    dish = u.dish()
    u.add(dish, copies(dish, 300))
    confirmation = u.post("/api/orders/preview").json()["confirmation_id"]
    u.limit(300)  # lowered after the preview
    placed = u.post("/api/orders/place", {"confirmation_id": confirmation})
    assert placed.status_code == 422 and placed.json()["code"] == "OVER_BUDGET"
    assert u.post("/api/orders/preview").json()["code"] == "OVER_BUDGET"
    assert u.mcp("preview_order")["code"] == "OVER_BUDGET"
    assert u.mcp("place_order", {"confirmation_id": confirmation})["code"] == "OVER_BUDGET"
    assert u.get("/api/orders")["orders"] == []


def test_17_18_preferred_budget_guides_search_but_never_blocks(server):
    u = User(server, budget=150)
    found = u.get("/api/restaurants", limit=20)
    assert found["applied_constraints"]["max_dish_price"] == 150
    dish = u.dish(300, 600)
    assert u.add(dish, 2).status_code == 200
    state = u.cart()
    assert state["max_total"] is None and state["warnings"] == [] and state["default_budget"] == 150
    assert u.post("/api/orders/preview").status_code == 200
    u.say("under ₹400")  # an explicit request replaces the preference
    assert u.get("/api/restaurants", limit=20)["applied_constraints"]["max_dish_price"] == 400


def test_search_keeps_the_preference_under_a_large_profile_limit(server):
    u = User(server, budget=200)
    u.limit(5000)
    assert u.get("/api/restaurants")["applied_constraints"]["max_dish_price"] == 200
    u.limit(100)
    assert u.get("/api/restaurants")["applied_constraints"]["max_dish_price"] == 100


def test_19_20_21_22_the_stricter_cap_wins(server):
    u = User(server)
    u.limit(1000)
    a, _ = u.say("under ₹300")
    assert u.cart()["max_total"] == 300
    u.say("remove my budget", a)
    assert u.cart()["max_total"] == 1000
    u.limit(300)
    u.say("make my budget ₹1000 instead, under ₹1000", a)
    assert u.cart()["chat_budget"] == 1000 and u.cart()["max_total"] == 300
    u.say("under ₹300", a)
    u.limit(None)
    assert u.cart()["max_total"] == 300
    u.new_chat()
    assert u.cart()["max_total"] is None


def test_23_no_hidden_cap_and_high_value_rule_still_applies(server):
    u = User(server)
    dish = u.dish(150, 400)
    assert u.add(dish, copies(dish, 2000)).status_code == 200
    state = u.cart()
    assert (state["max_total"], state["order_limit"], state["chat_budget"], state["assistant_budget"]) == (None,) * 4
    first = u.post("/api/orders/preview").json()
    assert first["requires_high_value_acknowledgement"] and "confirmation_id" not in first
    u.post("/api/cart/high-value-ack")
    u.new_chat()  # an acknowledgement does not survive a context switch
    assert u.post("/api/orders/preview").json()["requires_high_value_acknowledgement"]


def test_model_cannot_turn_the_preference_into_a_cap(server):
    u = User(server, budget=500)
    dish = u.dish()
    u.say("add it", None, ("add_to_cart", {"dish_id": dish["dish_id"], "quantity": 1, "max_total": 500}))
    assert u.cart()["items"] and u.cart()["max_total"] is None
    u.say("I only have ₹450 today", None,  # wording the parser misses, number typed by the user
          ("add_to_cart", {"dish_id": dish["dish_id"], "quantity": 1, "max_total": 450}))
    assert u.cart()["chat_budget"] == 450 and u.cart()["assistant_budget"] is None


def test_typed():
    assert typed(1500, "I have ₹1,500") and typed(450, "only 450 today")
    assert not typed(500, "add it") and not typed(2, "make it 2") and not typed(450.5, "450")


def alembic(url, *args):
    subprocess.run([sys.executable, "-m", "alembic", *args], cwd=ROOT, check=True,
                   env={**os.environ, "DATABASE_URL": url})


def test_migration_fresh_database_matches_the_models(tmp_path):
    url = f"sqlite:///{tmp_path}/fresh.db"
    alembic(url, "upgrade", "head")
    alembic(url, "check")


def test_migration_upgrades_an_existing_database_without_promoting_old_caps(tmp_path):
    path = tmp_path / "old.db"
    url = f"sqlite:///{path}"
    alembic(url, "upgrade", "c5a9e2f17d30")
    with sqlite3.connect(path) as db:
        db.execute("insert into users values ('u','a@b.c','x',1,'2026-01-01')")
        db.execute("insert into user_profiles (user_id,display_name,address_line,city,diet,allergens,default_budget) "
                   "values ('u','','12 MG Road','Pune','veg','[]',300)")
        db.execute("insert into carts (id,user_id,version,max_total) values ('c','u',4,300)")
        db.execute("insert into conversations values ('v','u','2026-01-01')")
    alembic(url, "upgrade", "head")
    with sqlite3.connect(path) as db:
        assert db.execute("select max_total, version, conversation_id from carts").fetchone() == (None, 5, None)
        assert db.execute("select order_limit_amount, default_budget from user_profiles").fetchone() == (None, 300)
        assert db.execute("select budget_limit from conversations").fetchone() == (None,)
    alembic(url, "downgrade", "c5a9e2f17d30")
    alembic(url, "upgrade", "head")
