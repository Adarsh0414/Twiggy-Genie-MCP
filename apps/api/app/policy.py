"""Safety and delivery rules shared by every entry point."""
from datetime import time
from math import asin, ceil, cos, radians, sin, sqrt

DIETS = {"veg", "jain", "eggetarian", "nonveg"}
ALLERGENS = {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}
HIGH_VALUE_LIMIT = 2000


def normalise_allergens(values):
    out = {v.strip().lower().replace(" ", "_") for v in values}
    unknown = out - ALLERGENS
    if unknown:
        raise ValueError(f"unknown allergens: {sorted(unknown)}")
    return out


def ineligible_reason(dish, diet, allergens):
    """Return None if the dish is allowed, else why it is not."""
    if diet not in DIETS:
        raise ValueError("unknown diet")
    blocked = normalise_allergens(allergens)
    veg_type, listed = dish.get("veg_type"), dish.get("allergens")
    if veg_type not in {"veg", "egg", "nonveg"} or not isinstance(listed, list):
        return "bad_data"
    if not set(listed) <= ALLERGENS:
        return "bad_data"
    if diet in {"veg", "jain"} and veg_type != "veg":
        return "diet"
    if diet == "jain" and dish.get("jain_friendly") is not True:
        return "diet"
    if diet == "eggetarian" and veg_type == "nonveg":
        return "diet"
    present = set(listed) | ({"egg"} if veg_type == "egg" else set())
    return "allergen" if present & blocked else None


def needs_high_value_ack(total):
    return total > HIGH_VALUE_LIMIT


def eta_minutes(prep, lat1, lng1, lat2, lng2):
    a = (sin(radians(lat2 - lat1) / 2) ** 2
         + cos(radians(lat1)) * cos(radians(lat2)) * sin(radians(lng2 - lng1) / 2) ** 2)
    road_km = 2 * 6371 * asin(sqrt(a)) * 1.25
    return prep + max(5, ceil(road_km / 25 * 60))


def is_orderable(restaurant, now: time):
    """now is Asia/Kolkata local time. is_open=False always wins."""
    if restaurant.get("is_open") is not True:
        return False
    start, end = (time.fromisoformat(p) for p in restaurant["open_hours"].split("-"))
    if start <= end:
        return start <= now < end
    return now >= start or now < end
