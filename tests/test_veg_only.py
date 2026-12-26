import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_auth import client, head  # noqa: F401
from test_cart import lunchtime, user  # noqa: F401
from test_mcp import server, session  # noqa: F401
from app.models import Dish, Restaurant


def search(client, h, **params):
    params = {"city": "Bengaluru", "max_dish_price": 5000, "limit": 20, **params}
    return client.get("/api/restaurants", params=params, headers=h).json()


def dishes(found):
    assert found["ok"] and found["restaurants"]
    assert all(r["top_dishes"] for r in found["restaurants"])
    return [d for r in found["restaurants"] for d in r["top_dishes"]]


def non_veg_dish(client):
    """(dish name, restaurant name) of a meat dish at a restaurant that also has veg dishes."""
    with Session(client.app.state.engine) as s:
        veg = select(Dish.restaurant_id).where(Dish.veg_type == "veg")
        return s.execute(select(Dish.name, Restaurant.name).join(Restaurant, Restaurant.id == Dish.restaurant_id)
                         .where(Restaurant.city == "Bengaluru", Dish.veg_type == "nonveg", Restaurant.id.in_(veg))
                         .order_by(Dish.id)).first()


@pytest.mark.parametrize("diet, veg_only", [("nonveg", True), ("veg", False), ("eggetarian", True)])
def test_no_egg_or_meat(client, diet, veg_only):
    found = search(client, user(client, diet=diet, allergens=[]), veg_only=veg_only)
    assert {d["veg_type"] for d in dishes(found)} == {"veg"}
    assert found["applied_constraints"]["veg_only"] is veg_only


def test_jain_rules_still_apply(client):
    found = search(client, user(client, diet="jain", allergens=[]), veg_only=True)
    assert all(d["veg_type"] == "veg" and d["jain_friendly"] for d in dishes(found))


def test_allergens_still_apply(client):
    found = search(client, user(client, diet="nonveg"), veg_only=True)
    assert all(d["veg_type"] == "veg" and "peanut" not in d["allergens"] for d in dishes(found))


def test_exact_non_veg_dish_name_gives_nothing(client):
    h = user(client, diet="nonveg", allergens=[])
    name, _ = non_veg_dish(client)
    assert search(client, h, query=name)["restaurants"]
    assert search(client, h, query=name, veg_only=True)["restaurants"] == []


def test_exact_restaurant_name_gives_only_veg_dishes(client):
    h = user(client, diet="nonveg", allergens=[])
    _, name = non_veg_dish(client)
    before = search(client, h, query=name)["restaurants"]
    after = search(client, h, query=name, veg_only=True)
    assert {d["veg_type"] for d in dishes(after)} == {"veg"}
    assert {r["name"] for r in after["restaurants"]} == {name}
    assert after["restaurants"][0]["eligible_dish_count"] < before[0]["eligible_dish_count"]


def test_off_is_the_same_as_omitted(client):
    h = user(client, diet="nonveg", allergens=[])
    omitted = search(client, h)
    assert search(client, h, veg_only=False) == omitted
    assert any(d["veg_type"] != "veg" for d in dishes(omitted))


def test_mcp_matches_rest_and_is_a_strict_boolean(server):
    import httpx

    async def work(c, call):
        tool = next(t for t in (await c.list_tools()).tools if t.name == "search_restaurants")
        assert tool.input_schema["properties"]["veg_only"]["type"] == "boolean"
        bad = await c.call_tool("search_restaurants", {"veg_only": "true"})
        assert bad.is_error
        return await call("search_restaurants", veg_only=True, max_dish_price=500, limit=20)

    over_mcp = session(server, work)
    # session() signs in a fresh evaluator user with this same profile.
    from test_auth import BODY
    token = httpx.post(f"{server}/api/eval/token", json=BODY).json()["token"]
    rest = httpx.get(f"{server}/api/restaurants", headers=head(token),
                     params={"veg_only": "true", "max_dish_price": 500, "limit": 20}).json()
    assert over_mcp["restaurants"] == rest["restaurants"] and rest["restaurants"]
