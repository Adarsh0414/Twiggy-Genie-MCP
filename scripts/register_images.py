"""Register the image files that exist: writes manifest.json and backgrounds.css."""
import json
from pathlib import Path

web = Path(__file__).resolve().parents[1] / "apps/web"
images = web / "public/images"
assets = json.loads((images / "assets.json").read_text())
have = [a for a in assets if (images / a["file"]).is_file()]
entries = [{"key": a["key"], "path": f"/images/{a['file']}"} for a in have if a["key"]]
(images / "manifest.json").write_text(json.dumps({"note": "Written by scripts/register_images.py.", "images": entries}, indent=1))
css = ["/* Written by scripts/register_images.py. */"]
for a in have:
    if a["id"].startswith("bg-"):
        page = a["id"][3:]
        target = {"login": ".auth-art", "signup": ".auth-art", "onboarding": ".onboarding", "chat": ".chat", "profile": "main"}.get(page, ".page")
        # The sign-in art panel has ivory text, so it gets a dark wash; other pages get a cream one.
        dark = page in ("login", "signup")
        if dark:  # layered by styles/entry.css
            css.append(f'body[data-page="{page}"] .auth-art {{ --art: url("/images/{a["file"]}"); }}')
            continue
        if page == "orders":  # shown as a banner, not behind the list
            css.append(f'.orders-hero {{ background: linear-gradient(90deg, rgb(23 59 46 / .82), rgb(23 59 46 / .5) 45%, rgb(23 59 46 / .05)), '
                       f'url("/images/{a["file"]}") center / cover, var(--olive-deep); }}')
            continue
        if page == "chat":  # layered by styles/chat.css
            continue
        wash = "rgb(20 38 28 / .68)" if dark else f"rgb(255 250 240 / {'.6' if page == 'onboarding' else '.45'})"
        selector = ".onboarding" if page == "onboarding" else f'body[data-page="{page}"] {target}'
        fit = "center / cover" if dark else "center / cover fixed"
        css.append(f'{selector} {{ background: linear-gradient({wash}, {wash}), url("/images/{a["file"]}") {fit}, '
                   f'var({"--olive-deep" if dark else "--ivory"}); }}')
(web / "src/styles/backgrounds.css").write_text("\n".join(css) + "\n")
print(f"{len(have)} of {len(assets)} images present; missing: {len(assets) - len(have)}")
