import json, sys
from datetime import time
from pathlib import Path
import pytest

root = Path(__file__).parents[1]
sys.path.insert(0, str(root / "apps/api"))
from app.policy import *

def dish(veg="veg", allergens=(), jain=False):
    return {"veg_type": veg, "allergens": list(allergens), "jain_friendly": jain}

@pytest.mark.parametrize("d,diet,al,want", [
    (dish("egg"), "veg", [], "diet"),
    (dish("nonveg"), "eggetarian", [], "diet"),
    (dish("egg"), "eggetarian", [], None),
    (dish(jain=False), "jain", [], "diet"),
    (dish(jain=True), "jain", [], None),
    (dish(allergens=["peanut"]), "veg", ["Peanut"], "allergen"),
    (dish("egg"), "nonveg", ["egg"], "allergen"),
    (dish(allergens=["mystery"]), "veg", [], "bad_data"),
])
def test_eligibility(d, diet, al, want):
    assert ineligible_reason(d, diet, al) == want

def test_unknown_profile_allergen_raises():
    with pytest.raises(ValueError):
        ineligible_reason(dish(), "veg", ["sesame"])

def test_threshold():
    assert not needs_high_value_ack(2000) and needs_high_value_ack(2001)

def test_eta_minimum_travel():
    assert eta_minutes(10, 12.9, 77.5, 12.9, 77.5) == 15

def test_hours():
    r = {"is_open": True, "open_hours": "18:00-02:00"}
    assert is_orderable(r, time(1)) and not is_orderable(r, time(12))
    assert not is_orderable({**r, "is_open": False}, time(19))

def test_dataset_loads_cleanly():
    src = root / "data/source/twiggy_genie_v1"
    dishes = json.loads((src / "dishes.json").read_text())
    assert len(dishes) == 3000
    assert all(ineligible_reason(d, "nonveg", []) is None for d in dishes)
