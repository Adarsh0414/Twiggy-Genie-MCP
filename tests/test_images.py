"""The photo downloader's licence filter and manifest, against a fake Commons."""
import io, json, sys
from pathlib import Path
import pytest
pytest.importorskip("PIL")
sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import fetch_food_images as f

def page(index, licence, width=1600):
    return {"index": index, "title": f"File:{index}.jpg", "imageinfo": [{
        "width": width, "height": 1200, "mime": "image/jpeg", "url": f"https://x/{index}.jpg",
        "descriptionurl": f"https://commons/File:{index}.jpg",
        "extmetadata": {"LicenseShortName": {"value": licence}, "Artist": {"value": "<a>Asha</a>"}}}]}

def test_only_reusable_licences(monkeypatch):
    pages = [page(1, "Fair use"), page(2, "CC BY-NC 2.0"), page(3, "CC BY-SA 4.0"), page(4, "CC0", 300)]
    monkeypatch.setattr(f, "get", lambda url: json.dumps({"query": {"pages": {str(i): p for i, p in enumerate(pages)}}}).encode())
    found = list(f.candidates("dosa"))
    assert [c["title"] for c in found] == ["3.jpg"] and found[0]["author"] == "Asha"

def test_save_makes_webp(monkeypatch, tmp_path):
    from PIL import Image
    raw = io.BytesIO()
    Image.new("RGB", (1600, 900)).save(raw, "JPEG")
    monkeypatch.setattr(f, "PUBLIC", tmp_path)
    assert f.save(raw.getvalue(), "dishes", "x") == "/images/dishes/x.webp"
    assert Image.open(tmp_path / "images/dishes/x.webp").size == (960, 720)
