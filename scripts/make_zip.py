"""python3 scripts/make_zip.py OUTPUT.zip : the project without secrets, databases or build output."""
import sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {"node_modules", "dist", "__pycache__", ".pytest_cache", ".venv", "venv", "modernize", ".git", "test-results"}

def keep(p):
    rel = p.relative_to(ROOT)
    secret = p.name.startswith(".env") and p.name != ".env.example"
    return p.is_file() and not SKIP_DIRS & set(rel.parts) and not secret and p.suffix not in {".db", ".pyc", ".zip"}

with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    files = sorted(p for p in ROOT.rglob("*") if keep(p))
    for p in files:
        z.write(p, Path("twiggy-genie") / p.relative_to(ROOT))
print(len(files), "files ->", sys.argv[1])
