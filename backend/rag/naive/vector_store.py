"""ChromaDB persistent index for Naive RAG (V1).

Chunk metadata is stored with each vector so results can be cited and, later,
filtered by jurisdiction/status.
"""

from __future__ import annotations

import json
from pathlib import Path

import chromadb

from backend.embeddings.embedder import embed_passages, embed_query

ROOT = Path(__file__).resolve().parents[3]
CHROMA_DIR = ROOT / ".chroma"  # gitignored
CHUNKS_DIR = ROOT / "data" / "processed" / "chunks"
COLLECTION = "jansetu_naive_v1"


def _collection(path: Path = CHROMA_DIR):
    client = chromadb.PersistentClient(path=str(path))
    return client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})


def load_chunks(chunks_dir: Path = CHUNKS_DIR) -> list[dict]:
    rows: list[dict] = []
    for file in sorted(chunks_dir.glob("*.chunks.jsonl")):
        rows += [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
    return rows


def build_index(chunks: list[dict], path: Path = CHROMA_DIR) -> int:
    """Sync the index to exactly these chunks.

    Upsert by chunk_id (safe to re-run) and delete ids that are no longer in the
    chunk set, so superseded/removed documents cannot be retrieved (no stale answers).
    """
    col = _collection(path)
    current_ids = {c["chunk_id"] for c in chunks}
    stale = [i for i in col.get(include=[])["ids"] if i not in current_ids]
    if stale:
        col.delete(ids=stale)
    if not chunks:
        return col.count()
    col.upsert(
        ids=[c["chunk_id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        embeddings=embed_passages([c["text"] for c in chunks]),
        metadatas=[
            {
                "doc_id": c["doc_id"],
                "page_start": c["page_start"],
                "page_end": c["page_end"],
                **{k: v for k, v in c["metadata"].items() if isinstance(v, (str, int, float, bool))},
            }
            for c in chunks
        ],
    )
    return col.count()


def search(
    question: str, k: int = 5, path: Path = CHROMA_DIR, scheme_ids: list[str] | None = None
) -> list[dict]:
    """Vector similarity search, optionally only within the given schemes' chunks."""
    col = _collection(path)
    where = None
    if scheme_ids:
        where = {"scheme_id": scheme_ids[0]} if len(scheme_ids) == 1 else {"scheme_id": {"$in": scheme_ids}}
    res = col.query(query_embeddings=[embed_query(question)], n_results=k, where=where)
    hits = []
    for cid, doc, meta, dist in zip(
        res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        hits.append({"chunk_id": cid, "text": doc, "metadata": meta, "score": round(1 - dist, 4)})
    return hits
