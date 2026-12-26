import re
"""Search and menu. Shared by REST, and later by MCP."""
import os
from datetime import datetime
from zoneinfo import ZoneInfo
from sqlalchemy import select
from ..models import Cart, CityCentroid, Dish, Profile, Restaurant
from ..policy import eta_minutes, ineligible_reason, is_orderable
from . import budget

def ist_now():
    return datetime.now(ZoneInfo("Asia/Kolkata")).time()

def fail(code, message):
    return {"ok": False, "code": code, "message": message}

def orderable(r):
    if os.getenv("ENFORCE_OPEN_HOURS", "true") == "false":
        return r.is_open is True
    return is_orderable({"is_open": r.is_open, "open_hours": r.open_hours}, ist_now())

def clock(text):
    hour, minute = map(int, text.split(":"))
    return f"{hour % 12 or 12}:{minute:02d} {'AM' if hour < 12 else 'PM'}"

def hours_note(r):
    """Plain opening times (India time), so users and Genie know when it opens or closes."""
    start, end = r.open_hours.split("-")
    if r.is_open is not True:
        return "Not taking orders at the moment"
    if os.getenv("ENFORCE_OPEN_HOURS", "true") == "false":
        return f"Hours {clock(start)} to {clock(end)}"
    return f"Open till {clock(end)}" if orderable(r) else f"Opens at {clock(start)}"

def location(s, profile, city):
    """(lat, lng, approximate)"""
    centre = s.get(CityCentroid, city)
    if city == profile.city and profile.latitude is not None and profile.longitude is not None:
        approx = (profile.latitude, profile.longitude) == (centre.lat, centre.lng)
        return profile.latitude, profile.longitude, approx
    return centre.lat, centre.lng, True

def dish_view(d, r, where):
    return {"dish_id": d.id, "name": d.name, "veg_type": d.veg_type, "jain_friendly": d.jain_friendly,
            "spice_level": d.spice_level, "allergens": d.allergens, "price": d.price,
            "prep_minutes": d.prep_minutes, "rating": d.rating,
            "estimated_eta_minutes": eta_minutes(d.prep_minutes, r.lat, r.lng, where[0], where[1])}

def restaurant_view(r):  # description is deliberately never returned: it is untrusted text
    return {"restaurant_id": r.id, "name": r.name, "display_name": r.display_name, "city": r.city, "cuisine": r.cuisine,
            "rating": r.rating, "is_orderable": orderable(r), "hours_note": hours_note(r)}

def why_empty(city, cap, closed, pricey):
    """Name the real blocker. An empty result never means the city has no restaurants."""
    if closed:
        more = f" Open restaurants have matches only above ₹{cap}." if pricey else ""
        hours = " Most restaurants open 10 AM to 11 PM and some 6 PM to 2 AM, India time."
        return f"Restaurants in {city} with matching dishes up to ₹{cap} are closed right now ({closed}).{more}{hours}"
    if pricey:
        return f"No eligible dishes in {city} at ₹{cap} or less. There are matches at a higher budget."
    return f"No eligible dishes in {city} match these filters."

# Words that describe a request but never appear as a dish name.
FILLER = set("a an the some something for me of food dish dishes meal meals dinner lunch breakfast option options "
             "light spicy jain veg vegetarian nonveg non pure gluten dairy free without no under".split())

def wanted(query, r, d):
    """Every meaningful word must be in the dish name, restaurant name or cuisine."""
    text = f"{d.name} {r.name} {r.display_name} {r.cuisine}".lower()
    words = [w for w in re.findall(r"[a-z]+", query) if w not in FILLER]
    return all(w.rstrip("s") in text for w in words)

def search(s, user_id, query=None, city=None, cuisine=None, min_rating=None, max_dish_price=None,
           max_eta_minutes=None, min_dish_rating=None, max_spice_level=None, limit=10, min_spice_level=None,
           veg_only=False):
    p = s.get(Profile, user_id)
    city = city or p.city
    if not s.get(CityCentroid, city):
        return fail("UNKNOWN_CITY", "That city is not served.")
    # A budget given for this request replaces the preferred budget; hard limits still bound it.
    cart = s.scalar(select(Cart).where(Cart.user_id == user_id))
    found_limits = budget.limits(s, user_id, cart) if cart else None
    asked = budget.request_budget(found_limits) if found_limits else None
    cap = max_dish_price if max_dish_price is not None else asked if asked is not None else p.default_budget
    hard = found_limits["max_total"] if found_limits else p.order_limit_amount
    if hard is not None:
        cap = min(cap, hard)
    where = location(s, p, city)
    stmt = select(Restaurant, Dish).join(Dish, Dish.restaurant_id == Restaurant.id).where(
        Restaurant.city == city)
    if cuisine and cuisine.strip().lower() not in {x.lower() for x in s.scalars(select(Restaurant.cuisine).distinct())}:
        query, cuisine = f"{query or ''} {cuisine}", None  # "Jain" or "Vegetarian" is not a cuisine
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(cuisine.strip()))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    if min_dish_rating is not None:
        stmt = stmt.where(Dish.rating >= min_dish_rating)
    if max_spice_level is not None:
        stmt = stmt.where(Dish.spice_level <= max_spice_level)
    if min_spice_level is not None:
        stmt = stmt.where(Dish.spice_level >= min_spice_level)
    q = (query or "").strip().lower()
    found, closed, pricey = {}, set(), False
    pairs = s.execute(stmt).all()
    exact = any(q in d.name.lower() or q in r.name.lower() or q in r.display_name.lower() for r, d in pairs)
    asked_veg = bool(re.search(r"(?<!non )(?<!non-)\b(veg|vegetarian)\b", q))
    for r, d in pairs:
        if q and exact and q not in d.name.lower() and q not in r.name.lower() and q not in r.display_name.lower():
            continue
        if q and not exact and (not wanted(q, r, d) or (asked_veg and d.veg_type != "veg")):
            continue
        if veg_only and d.veg_type != "veg":
            continue
        if ineligible_reason({"veg_type": d.veg_type, "jain_friendly": d.jain_friendly,
                              "allergens": d.allergens}, p.diet, p.allergens):
            continue
        v = dish_view(d, r, where)
        if max_eta_minutes is not None and v["estimated_eta_minutes"] > max_eta_minutes:
            continue
        if d.price > cap:
            pricey = pricey or orderable(r)
        elif not orderable(r):
            closed.add(r.id)
        else:
            found.setdefault(r.id, (r, []))[1].append(v)
    rows = [{**restaurant_view(r), "eligible_dish_count": len(ds),
             "best_dish_eta_minutes": min(d["estimated_eta_minutes"] for d in ds),
             "best_eligible_dish_price": min(d["price"] for d in ds),
             "top_dishes": sorted(ds, key=lambda d: (-d["rating"], d["price"], d["dish_id"]))[:3]}
            for r, ds in found.values()]
    rows.sort(key=lambda x: (-x["top_dishes"][0]["rating"], -x["rating"], x["best_dish_eta_minutes"], x["restaurant_id"]))
    return {"ok": True, "restaurants": rows[:max(1, min(limit, 20))], "eta_approximate": where[2],
            "applied_constraints": {"diet": p.diet, "allergens": p.allergens, "max_dish_price": cap, "city": city,
                                    "veg_only": veg_only},
            "message": "OK" if rows else why_empty(city, cap, len(closed), pricey)}

def menu(s, user_id, restaurant_id, max_price=None, max_spice_level=None, min_rating=None):
    p, r = s.get(Profile, user_id), s.get(Restaurant, restaurant_id)
    if not r:
        return fail("NOT_FOUND", "Unknown restaurant.")
    where = location(s, p, r.city)
    dishes, excluded = [], {}
    for d in s.scalars(select(Dish).where(Dish.restaurant_id == r.id).order_by(Dish.id)):
        v = dish_view(d, r, where)
        reason = ineligible_reason(v, p.diet, p.allergens)
        if reason:
            excluded[reason] = excluded.get(reason, 0) + 1
        elif ((max_price is None or d.price <= max_price) and (min_rating is None or d.rating >= min_rating)
              and (max_spice_level is None or d.spice_level <= max_spice_level)):
            dishes.append({**v, "eligible": True})
    return {"ok": True, "restaurant": restaurant_view(r), "dishes": dishes, "eta_approximate": where[2],
            "excluded_count": sum(excluded.values()), "excluded_reasons": excluded,
            "message": "Listed allergens only; cross-contamination cannot be ruled out."}

# Half-open: low <= price < high, so a boundary price belongs to exactly one band.
PRICE_BANDS = [("under-200", "Under ₹200", 0, 200), ("200-400", "₹200–₹400", 200, 400),
               ("400-600", "₹400–₹600", 400, 600), ("600-1000", "₹600–₹1,000", 600, 1000),
               ("1000-1500", "₹1,000–₹1,500", 1000, 1500), ("1500-2000", "₹1,500–₹2,000", 1500, 2000),
               ("2000-plus", "₹2,000+", 2000, None)]

def in_band(price, key):
    low, high = next((lo, hi) for k, _, lo, hi in PRICE_BANDS if k == key)
    return price >= low and (high is None or price < high)

def browse(s, user_id, price_band=None):
    """Read-only list for the web app: every restaurant in the user's city, open or closed.
    Counts only dishes that pass the diet and allergen rules."""
    p = s.get(Profile, user_id)
    where = location(s, p, p.city)
    found = {}
    stmt = select(Restaurant, Dish).join(Dish, Dish.restaurant_id == Restaurant.id).where(
        Restaurant.city == p.city).order_by(Restaurant.id, Dish.id)
    for r, d in s.execute(stmt):
        row = found.setdefault(r.id, {**restaurant_view(r), "open_hours": r.open_hours, "dishes": []})
        v = dish_view(d, r, where)
        if not ineligible_reason(v, p.diet, p.allergens) and (price_band is None or in_band(d.price, price_band)):
            row["dishes"].append({k: v[k] for k in ("dish_id", "name", "veg_type", "spice_level", "price", "rating", "estimated_eta_minutes")})
    return {"ok": True, "city": p.city, "eta_approximate": where[2], "restaurants": list(found.values()),
            "price_bands": [{"key": k, "label": t, "min": lo, "max": hi} for k, t, lo, hi in PRICE_BANDS]}
