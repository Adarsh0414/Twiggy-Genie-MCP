"""Writes docs/data/ASSET_USAGE_AUDIT.md: every bundled image and how the app uses it."""
import hashlib
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
USE = {"dishes": "FoodImage: dish cards, cart, review, orders", "restaurants": "FoodImage: cuisine picture",
       "mascot": "Genie component", "backgrounds": "styles/backgrounds.css"}
rows, hashes = [], set()
for f in sorted((ROOT / "apps/web/public/images").rglob("*.webp")):
    w, h = Image.open(f).size
    hashes.add(hashlib.sha256(f.read_bytes()).hexdigest())
    rows.append(f"| {f.parent.name}/{f.name} | {w}x{h} | {f.stat().st_size // 1024} KB | {USE[f.parent.name]} |")
(ROOT / "docs/data/ASSET_USAGE_AUDIT.md").write_text(
    f"# Image audit\n\n{len(rows)} images, {len(rows) - len(hashes)} duplicates. Usage is by folder, from the code paths.\n"
    "Licence, author and source are not recorded in the project.\n\n| File | Size | Weight | Used by |\n|---|---|---|---|\n" + "\n".join(rows) + "\n")
print(len(rows), len(rows) - len(hashes))
