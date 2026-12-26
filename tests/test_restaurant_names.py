import json, re, sys
from pathlib import Path
from test_auth import BODY, client, head
from test_cart import lunchtime

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from audit_names import CLAIMS, SRC, build
from app.models import DISPLAY_NAMES

def test_map_is_current_honest_and_unique():
    names, rows = build()
    assert names == DISPLAY_NAMES
    assert len(rows) == 120 and all(r["menu_item_count"] == 25 and r["category_match"] for r in rows)
    assert sum(r["menu_item_count"] for r in rows) == 3000
    assert len({(r["city"], r["display_name"]) for r in rows}) == 120
    for r in rows:
        for word, allowed in CLAIMS.items():
            if re.search(rf"\b{word}\b", r["display_name"]):
                assert r["dominant_menu_category"] in allowed, r
    assert DISPLAY_NAMES["R031"] == "Saffron & Sugar House"

def test_api_shows_display_name_and_keeps_source_name(client):
    h = head(client.post("/api/eval/token", json={**BODY, "allergens": []}).json()["token"])
    city = client.get("/api/me", headers=h).json()["city"]
    source = {r["id"]: r["name"] for r in json.loads((SRC / "restaurants.json").read_text()) if r["city"] == city}
    rid = next(i for i in source if i in DISPLAY_NAMES)
    r = client.get(f"/api/restaurants/{rid}/menu", headers=h).json()["restaurant"]
    assert (r["name"], r["display_name"]) == (source[rid], DISPLAY_NAMES[rid])

def test_cart_preview_and_history_use_the_shown_name(client):
    h = head(client.post("/api/eval/token", json={**BODY, "allergens": []}).json()["token"])
    for place in client.get("/api/restaurants?limit=20&max_dish_price=1000", headers=h).json()["restaurants"]:
        if place["restaurant_id"] in DISPLAY_NAMES:
            break
    shown = DISPLAY_NAMES[place["restaurant_id"]]
    from app.services import cart, orders
    from sqlalchemy.orm import Session
    from app.auth import resolve_user_id
    with Session(client.app.state.engine) as s:
        user = resolve_user_id(s, h["Authorization"].split()[1])
        assert cart.change(s, user, place["top_dishes"][0]["dish_id"], 1)["restaurant"] == shown
        preview = orders.check(s, user, cart.get_cart(s, user))
        assert preview["restaurant"] == shown, preview
