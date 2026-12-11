"""Vehicle data for the web chat demo, read from the shared catalog.json (same source as the RCS sender).

Lookup order: catalog.json next to this file (Lambda package), then ../real/catalog.json (repo).
"""
import json
from pathlib import Path

BASE_URL = "https://venumittapalli576.github.io/venu-auto-demo/cards"

_here = Path(__file__).resolve().parent
_path = next(p for p in (_here / "catalog.json", _here.parent / "real" / "catalog.json") if p.exists())
CATALOG = json.loads(_path.read_text(encoding="utf-8"))

# Drawing colours for the illustrated (non-photo) web cards only.
_COLORS = {"atlas": (40, 60, 90), "tiguan": (150, 30, 40), "taos": (30, 110, 90),
           "jetta": (90, 90, 95), "id4": (230, 230, 235)}

MODELS = {k: {"name": m["name"], "year": m["year"], "type": m["type"], "seats": m["seats"],
              "power": m["power"], "price": m["msrp"], "desc": m["desc"], "slug": m["slug"],
              "color": _COLORS.get(k, (90, 90, 95))}
          for k, m in CATALOG["models"].items()}

WHEELS = [o["chip"] for o in CATALOG["wheels"]["options"]]
SOURCE = CATALOG["source_line"]

# Aliases people may type -> model key
ALIASES = {"atlas": "atlas", "tiguan": "tiguan", "taos": "taos", "jetta": "jetta",
           "id.4": "id4", "id4": "id4", "id 4": "id4"}


def image(name):
    return f"{BASE_URL}/{name}"


def compare_image_name(a, b):
    a, b = sorted([a, b])
    return f"compare_{a}_{b}.png"
