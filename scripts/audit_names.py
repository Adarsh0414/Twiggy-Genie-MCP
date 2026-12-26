"""Writes the display-name map and docs from the source data. Names are fixed lists, never random."""
import csv, json, re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parents[1]
SRC = ROOT / "data/source/twiggy_genie_v1"
# word in a restaurant name -> cuisines that can honestly use it
CLAIMS = {"Biryani": {"Biryani"}, "Dosa": {"South Indian"}, "Tiffin": {"South Indian"}, "Sweet": {"Desserts"},
          "Chaat": {"Street Food"}, "Dragon": {"Chinese"}, "Coastal": {"Seafood"}, "Green": {"Healthy"},
          "Grill": {"Healthy", "North Indian"}}
NEW = {
 "Desserts": "The Royal Dessert Atelier|Kesar Mithai Room|Saffron & Sugar House|The Velvet Spoon|Rose & Cardamom Desserts|The Jamun Parlour|Cocoa & Kulfi Lane|The Honeyed Plate|Mishri Dessert Studio|The Silver Ladle Sweets",
 "Chinese": "The Red Lantern|Wok & Ember|The Jade Table|Golden Wok House|Silk Road Noodle Room|The Bamboo Court|Lotus Wok|The Crimson Chopstick|Ginger Lantern|The Steam Pavilion|Scallion & Smoke|The Pepper Wok|Jade Lantern Kitchen|The Noodle Pagoda",
 "Biryani": "The Dum Pot|Nawab's Handi|Zafran Dum House|The Sealed Handi|Basmati Durbar|The Copper Degh|Shahi Dum Kitchen|The Long Grain Room|Handi & Saffron|The Nizam's Pot",
 "Healthy": "The Sprout Room|Millet & Leaf|The Balanced Bowl|Wholesome Harvest|The Fresh Orchard|Sage & Grain|The Light Table|Quinoa Courtyard|Nourish House|The Garden Ladle|Root & Sprout|The Clean Plate|Harvest Bowl Co|Leaf & Lentil",
 "Seafood": "The Harbour Table|Neer Catch|The Fisherman's Wharf|Konkan Tide|The Salted Net|Blue Anchor Kitchen|Monsoon Shore|The Pearl Catch|Curry Leaf Harbour|The Lighthouse Plate|Backwater Kitchen|The Tide Room",
 "North Indian": "The Copper Tandoor|Punjab Rasoi|The Amber Courtyard|Makhani House|The Royal Rasoi|Kesari Dhaba|The Brass Thali|Phulkari Kitchen|The Roti Darbar|Mehfil North",
 "South Indian": "The Banana Leaf|Filter & Ghee|Curry Leaf House|The Temple Tiffin|Ghee Roast Room|The Sambar Pot|Malgudi Table|Kaveri Kitchen|The Podi House|Dakshin Courtyard",
 "Street Food": "Gali Gupshup|The Chowpatty Cart|Nukkad Stories|Bazaar Bites|The Pav Stop|Chowk Chatkara|The Golgappa Lane|Mela Street Kitchen|The Tapri Table|Sidewalk Masala",
}

def build():
    restaurants = json.loads((SRC / "restaurants.json").read_text())
    dishes = json.loads((SRC / "dishes.json").read_text())
    pools = {c: iter(v.split("|")) for c, v in NEW.items()}
    kinds = {}  # base dish name -> cuisines whose restaurants serve it
    for r in restaurants:
        for d in dishes:
            if d["restaurant_id"] == r["id"]:
                kinds.setdefault(re.sub(r" \((Combo|Large|Regular|Special)\)$", "", d["name"]), Counter())[r["cuisine"]] += 1
    names, rows = {}, []
    for r in restaurants:
        menu = [d for d in dishes if d["restaurant_id"] == r["id"]]
        found = Counter(kinds[re.sub(r" \((Combo|Large|Regular|Special)\)$", "", d["name"])].most_common(1)[0][0] for d in menu)
        dominant = found.most_common(1)[0][0]
        claims = [w for w in CLAIMS if re.search(rf"\b{w}\b", r["name"])]
        wrong = [w for w in claims if dominant not in CLAIMS[w]]
        shown = next(pools[dominant]) if wrong else r["name"]
        if wrong:
            names[r["id"]] = shown
        rows.append({"restaurant_id": r["id"], "city": r["city"], "original_name": r["name"], "cuisine_field": r["cuisine"],
                     "menu_item_count": len(menu), "dominant_menu_category": dominant,
                     "category_match": dominant == r["cuisine"], "name_category_claim": " ".join(claims),
                     "mismatch_reason": f"name says {', '.join(wrong)}; menu is {dominant}" if wrong else "",
                     "display_name": shown})
    return names, rows

if __name__ == "__main__":
    names, rows = build()
    (ROOT / "apps/api/app/restaurant_display_names.json").write_text(json.dumps(names, indent=1) + "\n")
    with open(ROOT / "docs/data/restaurant_naming_audit.csv", "w", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    lines = "\n".join(f"| {r['restaurant_id']} | {r['city']} | {r['original_name']} | {r['display_name']} |"
                      for r in rows if r["restaurant_id"] in names)
    (ROOT / "docs/features/RESTAURANT_NAMING.md").write_text(
        "# Restaurant naming\n\nA name is replaced only when a word in it promises food the menu does not serve. "
        "Source data is unchanged; the map is apps/api/app/restaurant_display_names.json. "
        f"Regenerate with `python scripts/audit_names.py`.\n\nChanged: {len(names)} of {len(rows)}.\n\n"
        "| ID | City | Original | Shown |\n|---|---|---|---|\n" + lines + "\n")
    print(len(names), "changed;", sum(not r["category_match"] for r in rows), "cuisine disagreements;",
          {r["menu_item_count"] for r in rows}, "unique per city:",
          len({(r["city"], r["display_name"]) for r in rows}) == len(rows), names["R031"])
