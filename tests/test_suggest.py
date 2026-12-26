from datetime import datetime
from test_auth import client  # noqa: F401
from test_cart import lunchtime, user  # noqa: F401
from app.services import suggest


def test_theme_rules():
    assert suggest.theme(9, None) == "breakfast"
    assert suggest.theme(13, {"temperature": 35, "rain": 0}) == "heat"
    assert suggest.theme(13, {"temperature": 35, "rain": 2}) == "rain"
    assert suggest.theme(2, None) == "late"


def test_picks_are_safe_and_work_without_weather(client, monkeypatch):
    monkeypatch.setattr(suggest, "weather", lambda *a: None)
    h = user(client, diet="veg", allergens=["peanut"])
    data = client.get("/api/suggestions", headers=h).json()
    assert data["ok"] and data["weather"] is None
    for d in data["dishes"]:
        assert d["veg_type"] == "veg" and "peanut" not in d["allergens"]
