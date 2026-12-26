"""Builds the favicon and app icons from the existing Genie mascot. Needs Pillow."""
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw

PUBLIC = Path(__file__).resolve().parents[1] / "apps/web/public"
EMERALD, GOLD = (20, 74, 56, 255), (191, 155, 90, 255)
S = 1024


def bust(scale: float, top: float) -> Image.Image:
    """Head and shoulders of the idle pose on a transparent S x S layer."""
    crop = Image.open(PUBLIC / "images/mascot/genie-chef-idle.webp").convert("RGBA").crop((131, 0, 351, 250))
    h = round(S * scale)
    crop = crop.resize((round(h * 220 / 250), h), Image.LANCZOS)
    layer = Image.new("RGBA", (S, S))
    layer.paste(crop, ((S - crop.width) // 2, round(S * top)), crop)
    return layer


def disc(inset: int, fill) -> Image.Image:
    layer = Image.new("RGBA", (S, S))
    ImageDraw.Draw(layer).ellipse((inset, inset, S - 1 - inset, S - 1 - inset), fill=fill)
    return layer


def badge() -> Image.Image:
    out = disc(0, GOLD)
    out.alpha_composite(disc(28, EMERALD))
    clip = Image.new("RGBA", (S, S))
    clip.paste(bust(0.93, 0.05), (0, 0), disc(28, GOLD))
    out.alpha_composite(clip)
    return out


def fade(layer: Image.Image, start: int, end: int) -> Image.Image:
    """Softens the cut edge under the shoulders."""
    mask = Image.new("L", (S, S), 255)
    draw = ImageDraw.Draw(mask)
    for y in range(start, S):
        draw.line((0, y, S, y), fill=max(0, 255 * (end - y) // (end - start)))
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
    return layer


def square(scale: float, top: float) -> Image.Image:
    out = Image.new("RGBA", (S, S), EMERALD)
    end = round(S * (top + scale))
    out.alpha_composite(fade(bust(scale, top), end - 70, end) if end < S else bust(scale, top))
    return out


def save(img: Image.Image, name: str, size: int) -> None:
    img.resize((size, size), Image.LANCZOS).save(PUBLIC / name, optimize=True)


if __name__ == "__main__":
    round_icon = badge()
    round_icon.resize((48, 48), Image.LANCZOS).save(PUBLIC / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    save(round_icon, "icons/favicon-32.png", 32)
    save(round_icon, "icons/icon-192.png", 192)
    save(round_icon, "icons/icon-512.png", 512)
    # Apple and maskable icons are full bleed: the system applies its own mask.
    save(square(0.86, 0.14).convert("RGB"), "icons/apple-touch-icon.png", 180)
    save(square(0.66, 0.19), "icons/maskable-512.png", 512)
