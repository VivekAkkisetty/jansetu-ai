"""Detect which scheme(s) a question names, so retrieval can search only their documents.

Matching is on a "collapsed" form (lowercase, letters/digits only), so spelling
variants like "Maan-Dhan" / "Maandhan" / "PM Kisan" / "PM-KISAN" all match.
Longer aliases are matched first and removed, so "PM Kisan Maandhan" resolves to
PM-KMY and not also to PM-KISAN.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[2] / "data" / "metadata" / "sources.json"
MIN_ALIAS_CHARS = 5  # skip very short aliases: too many accidental substring hits


def collapse(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


@lru_cache(maxsize=1)
def scheme_catalog(manifest: Path = MANIFEST) -> list[dict]:
    """Scheme records (id, name, jurisdiction, category, aliases) from the manifest."""
    data = json.loads(manifest.read_text(encoding="utf-8"))
    return [
        {k: s.get(k) for k in ("scheme_id", "name", "jurisdiction", "category", "aliases")}
        for s in data["schemes"]
    ]


def _alias_table() -> list[tuple[str, str]]:
    pairs = []
    for s in scheme_catalog():
        for alias in [s["name"], *(s["aliases"] or [])]:
            c = collapse(alias)
            if len(c) >= MIN_ALIAS_CHARS:
                pairs.append((c, s["scheme_id"]))
    return sorted(set(pairs), key=lambda p: -len(p[0]))


def detect_schemes(question: str) -> list[str]:
    text = collapse(question)
    found: list[str] = []
    for alias, scheme_id in _alias_table():
        if alias in text:
            text = text.replace(alias, " ")
            if scheme_id not in found:
                found.append(scheme_id)
    return found
