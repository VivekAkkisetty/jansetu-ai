"""Hybrid retrieval = vector search + BM25, merged with Reciprocal Rank Fusion (RRF).

RRF score of a chunk = sum over retrievers of 1 / (RRF_K + rank). It only uses
ranks, so we never have to compare cosine scores with BM25 scores (different
scales). RRF_K = 60 is the value from the original RRF paper (Cormack et al. 2009).
"""

from __future__ import annotations

from functools import lru_cache

from backend.retrieval.bm25 import BM25Index
from backend.retrieval.filters import RetrievalFilter

RRF_K = 60
CANDIDATES = 20  # how many results each retriever contributes before fusion


def rrf_fuse(rankings: list[list[str]], k: int, rrf_k: int = RRF_K) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (rrf_k + rank)
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)[:k]


@lru_cache(maxsize=1)
def _bm25_over_chunks():
    from backend.rag.naive.vector_store import load_chunks

    chunks = load_chunks()
    return chunks, BM25Index([c["text"] for c in chunks])


def bm25_search(question: str, k: int, flt: RetrievalFilter | None = None) -> list[dict]:
    chunks, index = _bm25_over_chunks()
    ranked = index.top_k(question, len(chunks) if flt is not None else k)
    if flt is not None:  # score over the whole corpus (stable IDF), then keep allowed chunks
        ranked = [(i, s) for i, s in ranked if flt.matches(chunks[i]["metadata"])][:k]
    return [
        {"chunk_id": chunks[i]["chunk_id"], "text": chunks[i]["text"], "score": round(s, 4),
         "metadata": {"doc_id": chunks[i]["doc_id"], "page_start": chunks[i]["page_start"],
                      "page_end": chunks[i]["page_end"], **chunks[i]["metadata"]}}
        for i, s in ranked
    ]


def hybrid_search(question: str, k: int = 5, flt: RetrievalFilter | None = None) -> list[dict]:
    """flt=None still applies the active-version guard (only current documents)."""
    from backend.rag.naive.vector_store import search as vector_search

    flt = flt if flt is not None else RetrievalFilter()
    vec = vector_search(question, k=CANDIDATES, flt=flt)
    kw = bm25_search(question, CANDIDATES, flt)
    by_id = {h["chunk_id"]: h for h in kw + vec}
    fused = rrf_fuse([[h["chunk_id"] for h in vec], [h["chunk_id"] for h in kw]], k)
    return [{**by_id[cid], "score": round(score, 5)} for cid, score in fused]
