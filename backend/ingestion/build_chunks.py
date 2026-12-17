"""Extract all raw PDFs, attach manifest metadata, write chunks.

Run from project root:  python -m backend.ingestion.build_chunks
Output: data/processed/chunks/<doc_id>.chunks.jsonl (gitignored, reproducible)
"""

from __future__ import annotations

import json
from pathlib import Path

from backend.ingestion.chunker import chunk_pages, write_chunks_jsonl
from backend.ingestion.pdf_extractor import extract_pdf, sha256_of
from backend.ingestion.versioning import active_sha256s, load_registry

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "metadata" / "sources.json"
REGISTRY = ROOT / "data" / "metadata" / "registry.json"
OUT_DIR = ROOT / "data" / "processed" / "chunks"


def load_metadata_by_path() -> dict[str, dict]:
    """Map local_path -> metadata for every downloaded source in the manifest."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    lookup: dict[str, dict] = {}
    for scheme in manifest["schemes"]:
        for source in scheme["sources"]:
            if source.get("downloaded") and source.get("local_path"):
                lookup[source["local_path"]] = {
                    "scheme_id": scheme["scheme_id"],
                    "scheme_name": scheme["name"],
                    "jurisdiction": scheme["jurisdiction"],
                    "category": scheme["category"],
                    "issuing_authority": scheme["issuing_authority"],
                    "source_url": source["url"],
                    "source_role": source["role"],
                    "sha256": source["sha256"],
                    "access_date": scheme["access_date"],
                    "status": "active",
                }
    return lookup


def build_all() -> dict[str, list]:
    """Chunk every active registered document. Returns {doc_stem: [Chunk, ...]}."""
    lookup = load_metadata_by_path()
    active = active_sha256s(load_registry(REGISTRY))
    result: dict[str, list] = {}
    for rel_path, metadata in sorted(lookup.items()):
        pdf_path = ROOT / rel_path
        if sha256_of(pdf_path) not in active:  # skip superseded/duplicate/unregistered
            print(f"SKIP (not an active registered version): {rel_path}")
            continue
        result[pdf_path.stem] = chunk_pages(extract_pdf(pdf_path), metadata)
    return result


def main() -> None:
    built = build_all()
    # Remove chunk files of documents that are no longer active (superseded/removed).
    for old_file in OUT_DIR.glob("*.chunks.jsonl"):
        if old_file.name.removesuffix(".chunks.jsonl") not in built:
            old_file.unlink()
            print(f"removed stale chunk file: {old_file.name}")
    for stem, chunks in built.items():
        write_chunks_jsonl(chunks, OUT_DIR / f"{stem}.chunks.jsonl")
        sizes = [c.word_count for c in chunks]
        print(
            f"{stem}: chunks={len(chunks)} words(min/avg/max)="
            f"{min(sizes)}/{sum(sizes) // len(sizes)}/{max(sizes)} "
            f"pages={chunks[0].page_start}-{chunks[-1].page_end}"
        )


if __name__ == "__main__":
    main()
