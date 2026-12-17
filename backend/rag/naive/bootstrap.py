"""Build the search index on a fresh machine (e.g. a cloud deploy).

The repo ships the official PDFs plus their SHA-256 in the version registry,
but not the processed files or the Chroma index (those are rebuilt).
Run from project root:  python -m backend.rag.naive.bootstrap
"""

from __future__ import annotations

from pathlib import Path

from backend.ingestion import build_chunks, extract_all
from backend.ingestion.pdf_extractor import sha256_of
from backend.ingestion.versioning import active_sha256s, load_registry
from backend.rag.naive.vector_store import _collection, build_index, load_chunks

RAW_DIR = extract_all.RAW_DIR
REGISTRY = extract_all.ROOT / "data" / "metadata" / "registry.json"


def verify_raw_pdfs(raw_dir: Path = RAW_DIR) -> int:
    """Refuse to index any PDF whose checksum is not an active registry version."""
    allowed = active_sha256s(load_registry(REGISTRY))
    pdfs = sorted(raw_dir.glob("*/*.pdf"))
    if not pdfs:
        raise RuntimeError("No source PDFs found under data/raw.")
    for pdf in pdfs:
        if sha256_of(pdf) not in allowed:
            raise RuntimeError(f"Checksum mismatch, refusing to index: {pdf.name}")
    return len(pdfs)


FINGERPRINT = extract_all.ROOT / ".chroma" / "sources.fingerprint"


def corpus_fingerprint() -> str:
    """Changes whenever the set of active documents changes (add, remove, new version)."""
    return ",".join(sorted(active_sha256s(load_registry(REGISTRY))))


def ensure_index() -> bool:
    """Build the index when it is empty or was built from a different set of documents.

    Returns True if it was (re)built now.
    """
    fingerprint = corpus_fingerprint()
    current = FINGERPRINT.read_text(encoding="utf-8") if FINGERPRINT.exists() else ""
    if _collection().count() > 0 and current == fingerprint:
        return False
    verify_raw_pdfs()
    extract_all.main()
    build_chunks.main()
    build_index(load_chunks())  # syncs: adds new chunks and deletes stale ones
    FINGERPRINT.parent.mkdir(parents=True, exist_ok=True)
    FINGERPRINT.write_text(fingerprint, encoding="utf-8")
    return True


if __name__ == "__main__":
    print("built" if ensure_index() else "index already present")
