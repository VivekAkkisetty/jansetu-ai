"""Document version registry: change detection + deduplication.

Why: government documents get amended. The chatbot must answer from the
current version only, and must never index the same content twice.

Registry shape (data/metadata/registry.json):
{"documents": {"<source_url>": [{"version": 1, "sha256": "...", "status": "active", ...}]}}
"""

from __future__ import annotations

import json
from pathlib import Path

ACTIVE = "active"
SUPERSEDED = "superseded"

# Result codes returned by register_document
NEW = "new"  # first time we see this source
UNCHANGED = "unchanged"  # same source, same checksum
NEW_VERSION = "new_version"  # same source, content changed -> old one superseded
DUPLICATE = "duplicate"  # identical content already registered under another source


def load_registry(path: Path) -> dict:
    if not path.exists():
        return {"documents": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def save_registry(registry: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _active_version(versions: list[dict]) -> dict | None:
    return next((v for v in versions if v["status"] == ACTIVE), None)


def register_document(
    registry: dict,
    source_url: str,
    sha256: str,
    local_path: str,
    registered_on: str,
) -> str:
    """Record a downloaded document and return what happened (NEW, UNCHANGED, ...)."""
    documents = registry["documents"]
    versions = documents.get(source_url, [])

    current = _active_version(versions)
    if current and current["sha256"] == sha256:
        return UNCHANGED

    # Same bytes already known under a different source URL -> do not index twice.
    for other_url, other_versions in documents.items():
        if other_url != source_url and any(v["sha256"] == sha256 for v in other_versions):
            return DUPLICATE

    if current:
        current["status"] = SUPERSEDED
        current["superseded_on"] = registered_on

    versions.append(
        {
            "version": len(versions) + 1,
            "sha256": sha256,
            "local_path": local_path,
            "registered_on": registered_on,
            "status": ACTIVE,
        }
    )
    documents[source_url] = versions
    return NEW_VERSION if current else NEW


def active_sha256s(registry: dict) -> set[str]:
    """Checksums of all currently active documents (used to filter indexing)."""
    return {
        v["sha256"]
        for versions in registry["documents"].values()
        for v in versions
        if v["status"] == ACTIVE
    }
