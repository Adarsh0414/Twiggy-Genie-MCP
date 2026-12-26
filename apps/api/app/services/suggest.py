"""Home page picks from the India time and the weather of the profile city."""
import json, os, time
from datetime import datetime, timedelta, timezone
from urllib.request import urlopen
from sqlalchemy import select
from ..models import CityCentroid, Dish, Profile, Restaurant
from ..policy import ineligible_reason
from .catalog import dish_view, location, orderable

IST = timezone(timedelta(hours=5, minutes=30))
THEMES = {
    "rain": ("It's raining: something hot", ["soup", "pakora", "vada", "momo", "chai", "noodle"]),
    "heat": ("Hot day: cool things", ["lassi", "ice cream", "kulfi", "juice", "shake", "salad", "curd", "raita"]),
    "breakfast": ("Good morning: breakfast picks", ["idli", "dosa", "poha", "upma", "paratha", "uttapam"]),
    "lunch": ("Lunch time", ["thali", "biryani", "meals", "rice"]),
    "snack": ("Evening snacks", ["samosa", "chaat", "pav", "momo", "roll", "vada"]),
    "dinner": ("Dinner picks", ["biryani", "curry", "naan", "paneer", "dal"]),
    "late": ("Late night bites", ["roll", "maggi", "momo", "fries", "sandwich"]),
}
_cache = {}

def weather(city, lat, lng):
    """Current weather, or None. Cached for 15 minutes; a failure never breaks the page."""
    if os.getenv("WEATHER_ENABLED", "true") != "true":
        return None
    if city in _cache and time.time() - _cache[city][0] < 900:
        return _cache[city][1]
    try:
        url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}"
               "&current=temperature_2m,precipitation")
        with urlopen(url, timeout=2) as r:
            now = json.load(r)["current"]
        value = {"temperature": float(now["temperature_2m"]), "rain": float(now["precipitation"])}
    except Exception:
        value = None
    _cache[city] = (time.time(), value)
    return value

def theme(hour, w):
    if w and w["rain"] > 0:
        return "rain"
    if w and w["temperature"] >= 32 and 11 <= hour < 19:
        return "heat"
    for start, end, key in ((5, 11, "breakfast"), (11, 16, "lunch"), (16, 19, "snack"), (19, 23, "dinner")):
        if start <= hour < end:
            return key
    return "late"

def suggestions(s, user_id, at=None, limit=4):
    p = s.get(Profile, user_id)
    c = s.get(CityCentroid, p.city)
    w = weather(p.city, c.lat, c.lng)
    key = theme((at or datetime.now(IST)).hour, w)
    title, words = THEMES[key]
    where, safe = location(s, p, p.city), []
    for r, d in s.execute(select(Restaurant, Dish).join(Dish, Dish.restaurant_id == Restaurant.id)
                          .where(Restaurant.city == p.city).order_by(Dish.rating.desc(), Dish.id)):
        v = dish_view(d, r, where)
        if orderable(r) and d.price <= p.default_budget and not ineligible_reason(v, p.diet, p.allergens):
            safe.append({**v, "restaurant_id": r.id, "restaurant": r.display_name})
    picks = [d for d in safe if any(x in d["name"].lower() for x in words)]
    if not picks:
        picks, title = safe, "Top rated right now"
    unique = list({d["name"]: d for d in reversed(picks)}.values())[::-1]
    return {"ok": True, "title": title, "theme": key, "weather": w, "dishes": unique[:limit]}
