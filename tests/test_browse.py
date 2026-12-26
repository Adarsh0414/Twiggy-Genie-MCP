import pytest
from test_cart import lunchtime, user
from test_auth import client
from app.services.catalog import PRICE_BANDS, in_band

@pytest.mark.parametrize("price", [0, 199, 200, 399, 400, 599, 600, 999, 1000, 1499, 1500, 1999, 2000, 9999])
def test_each_price_is_in_exactly_one_band(price):
    hits = [(lo, hi) for key, _, lo, hi in PRICE_BANDS if in_band(price, key)]
    assert len(hits) == 1 and hits[0][0] <= price and (hits[0][1] is None or price < hits[0][1])

@pytest.mark.parametrize("city", ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"])
def test_all_twenty_restaurants_per_city(client, city):
    body = client.get("/api/browse", headers=user(client, city=city)).json()
    assert body["city"] == city and len(body["restaurants"]) == 20

def test_browse_price_band(client):
    h = user(client)
    body = client.get("/api/browse?price_band=200-400", headers=h).json()
    prices = [d["price"] for r in body["restaurants"] for d in r["dishes"]]
    assert prices and all(200 <= p < 400 for p in prices)
    assert client.get("/api/browse?price_band=cheap", headers=h).status_code == 422
