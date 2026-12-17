"""Register every downloaded document from the manifest, recomputing checksums from disk.

Run from project root:  python -m backend.ingestion.sync_registry
Recomputing from the file (not trusting the manifest) detects tampering/changes.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from backend.ingestion.pdf_extractor import sha256_of
from backend.ingestion.versioning import load_registry, register_document, save_registry

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "metadata" / "sources.json"
REGISTRY = ROOT / "data" / "metadata" / "registry.json"


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    registry = load_registry(REGISTRY)
    today = date.today().isoformat()
    for scheme in manifest["schemes"]:
        for source in scheme["sources"]:
            if not source.get("downloaded"):
                continue
            actual = sha256_of(ROOT / source["local_path"])
            if actual != source["sha256"]:
                print(f"WARNING manifest checksum differs from file: {source['local_path']}")
            result = register_document(registry, source["url"], actual, source["local_path"], today)
            print(f"{result:12} {source['local_path']}")
    save_registry(registry, REGISTRY)


if __name__ == "__main__":
    main()
