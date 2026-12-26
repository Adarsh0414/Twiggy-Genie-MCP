"""Download openly licensed food photos from Wikimedia Commons and record where each came from.

    pip install pillow
    python3 scripts/fetch_food_images.py            # fill what is missing
    python3 scripts/fetch_food_images.py --redo masala-dosa --skip 1   # take the next candidate
    cd apps/web && npm run build

The licence, author and source page of each file are read from Commons at download time.
Only CC0, public domain, CC BY and CC BY-SA files are accepted. Look at every picture afterwards:
a search can return a poor or wrong photo.
"""
import argparse, datetime, html, io, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "apps/web/public"
MANIFEST = PUBLIC / "images/manifest.json"
DISHES = ROOT / "data/source/twiggy_genie_v1/dishes.json"
RESTAURANTS = ROOT / "data/source/twiggy_genie_v1/restaurants.json"
API = "https://commons.wikimedia.org/w/api.php"
AGENT = "TwiggyGenie/1.0 (student project; food photo fetcher)"
ACCEPT = re.compile(r"^(cc0|public domain|cc by(-sa)? \d(\.\d)?( [a-z]{2})?)$", re.I)
QUERIES = {  # where the dish name alone searches badly
    "veg-thali-coastal": "vegetarian thali", "grilled-chicken-bowl": "grilled chicken rice bowl",
    "veg-dum-biryani": "vegetable biryani", "chicken-kathi-roll": "kathi roll", "millet-khichdi": "khichdi",
    "chettinad-chicken": "Chettinad chicken curry", "schezwan-fried-rice": "Schezwan fried rice",
    "south-indian": "South Indian meal banana leaf", "chinese": "Indian Chinese food", "street-food": "Indian chaat plate",
    "healthy": "vegetable salad bowl", "north-indian": "North Indian thali", "seafood": "Indian seafood curry",
    "biryani": "biryani plate", "desserts": "Indian sweets",
}

def slug(name):
    name = re.sub(r"\s*\((Combo|Large|Regular|Special)\)\s*$", "", name, flags=re.I)
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")

def wanted():
    out = {}
    for d in json.loads(DISHES.read_text()):
        out.setdefault(slug(d["name"]), ("dishes", re.sub(r"\s*\(.*?\)", "", d["name"]).strip()))
    for r in json.loads(RESTAURANTS.read_text()):
        out.setdefault(slug(r["cuisine"]), ("cuisines", r["cuisine"]))
    return out

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=40) as r:
        return r.read()

def plain(value):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", value or ""))).strip()

def candidates(query):
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 30,
              "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo",
              "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1200}
    data = json.loads(get(API + "?" + urllib.parse.urlencode(params)))
    for page in sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        info = page["imageinfo"][0]
        meta = {k: v.get("value", "") for k, v in info.get("extmetadata", {}).items()}
        licence = plain(meta.get("LicenseShortName"))
        ratio = info["width"] / max(info["height"], 1)
        if info["mime"] in ("image/jpeg", "image/png") and info["width"] >= 1000 and 0.9 <= ratio <= 2 \
                and ACCEPT.match(licence) and not plain(meta.get("Restrictions")):
            yield {"download": info.get("thumburl") or info["url"], "source_url": info["descriptionurl"],
                   "license": licence, "license_url": meta.get("LicenseUrl", ""),
                   "author": plain(meta.get("Artist")) or plain(meta.get("Credit")) or "Unknown",
                   "title": page["title"].removeprefix("File:")}

def save(raw, folder, key):
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    img = ImageOps.fit(img, (960, 720))
    path = PUBLIC / "images" / folder / f"{key}.webp"
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "WEBP", quality=80, method=6)
    return f"/images/{folder}/{key}.webp"

def attribution(entries):
    lines = ["# Photo credits", "", "Representative photographs, not pictures of any listed restaurant's food.",
             "Each was cropped to 4:3, resized and converted to WebP.", ""]
    lines += [f"- {e['associated']}: [{e['title']}]({e['source_url']}) by {e['author']}, "
              f"{'[' + e['license'] + '](' + e['license_url'] + ')' if e['license_url'] else e['license']}"
              for e in entries]
    (PUBLIC / "images/ATTRIBUTIONS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--redo", nargs="*", default=[], help="keys to download again")
    ap.add_argument("--skip", type=int, default=0, help="candidates to pass over")
    args = ap.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    have = {e["key"]: e for e in manifest["images"]}
    used = {e["source_url"] for k, e in have.items() if k not in args.redo}
    missing = []
    for key, (folder, name) in wanted().items():
        if key in have and key not in args.redo:
            continue
        try:
            found = [c for c in candidates(QUERIES.get(key, name)) if c["source_url"] not in used][args.skip:]
            if not found:
                missing.append(key)
                continue
            pick = found[0]
            path = save(get(pick.pop("download")), folder, key)
        except Exception as exc:
            print(f"  {key}: {exc}", file=sys.stderr)
            missing.append(key)
            continue
        used.add(pick["source_url"])
        have[key] = {"key": key, "path": path, "source_platform": "Wikimedia Commons", **pick,
                     "attribution_required": not re.match(r"cc0|public", pick["license"], re.I),
                     "associated": name, "downloaded": datetime.date.today().isoformat()}
        manifest["images"] = sorted(have.values(), key=lambda e: e["key"])
        MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
        attribution(manifest["images"])
        print(f"ok {key}: {pick['title']} ({pick['license']})")
        time.sleep(1)  # be polite to Commons
    print(f"{len(have)} photos; no picture for: {', '.join(missing) or 'none'}")

if __name__ == "__main__":
    main()
