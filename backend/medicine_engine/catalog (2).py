"""Exact-match brand lookup. There is deliberately no fuzzy matching."""
import json
import re
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


@lru_cache
def load(name: str) -> dict:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def normalize(text: str) -> str:
    return re.sub(r"[\s\-]+", " ", text.lower()).strip()


@lru_cache
def index() -> dict:
    """normalized name -> entry (brands, aliases and generic names)."""
    data = load("medicines")
    out = {}
    for med in data["medicines"]:
        for name in [med["brand_name"], *med["aliases"]]:
            out[normalize(name)] = {**med, "match_type": "brand"}
    for name, ingredient in data["generic_names"].items():
        out[normalize(name)] = {
            "brand_name": name.title(), "match_type": "generic",
            "ingredients": [{"name": ingredient, "strength_mg": None}],
            "source": {"title": "Generic (ingredient) name as written; no brand mapping applied", "url": None},
        }
    return out


def lookup(name: str) -> dict | None:
    return index().get(normalize(name))


def canonical_ingredient(name: str) -> str:
    n = normalize(name)
    return load("medicines")["generic_names"].get(n, n)
