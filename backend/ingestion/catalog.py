"""Human-readable titles for documents, read from the source manifest."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[2] / "data" / "metadata" / "sources.json"


@lru_cache(maxsize=1)
def document_titles(manifest: Path = MANIFEST) -> dict[str, str]:
    """doc_id (file stem) -> title. Falls back to the doc_id when no title is recorded."""
    data = json.loads(manifest.read_text(encoding="utf-8"))
    titles: dict[str, str] = {}
    for scheme in data["schemes"]:
        for src in scheme["sources"]:
            if src.get("local_path"):
                titles[Path(src["local_path"]).stem] = src.get("title", Path(src["local_path"]).stem)
    return titles


def title_for(doc_id: str) -> str:
    return document_titles().get(doc_id, doc_id)
