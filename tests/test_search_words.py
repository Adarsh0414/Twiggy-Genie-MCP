import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_auth import client  # noqa: F401
from test_cart import lunchtime, user  # noqa: F401


@pytest.mark.parametrize("query", ["dinner", "jain food", "light lunch", "gluten free", "dessert"])
def test_descriptive_words_still_find_food(client, query):
    h = user(client)
    found = client.get("/api/restaurants", params={"query": query, "max_dish_price": 500}, headers=h).json()
    assert found["restaurants"], query


def test_unknown_dish_stays_empty(client):
    h = user(client)
    assert not client.get("/api/restaurants", params={"query": "sushi platter"}, headers=h).json()["restaurants"]
