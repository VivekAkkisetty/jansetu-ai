"""Retrieval-only benchmark (no LLM calls, free and deterministic).

For each answerable question: did the top-k results include a chunk from the
expected document overlapping the expected pages? Reports Hit@k and MRR for
vector (V1), BM25, and hybrid retrieval.

Run from project root:  python -m evaluation.retrieval_bench [dataset.json]
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from backend.rag.naive.vector_store import search as vector_search
from backend.retrieval.hybrid import bm25_search, hybrid_search

ROOT = Path(__file__).resolve().parents[1]
K = 5


def first_relevant_rank(hits: list[dict], item: dict) -> int | None:
    expected = set(item["expected_pages"])
    for rank, h in enumerate(hits, start=1):
        m = h["metadata"]
        if m["doc_id"] == item["expected_doc"] and expected & set(range(m["page_start"], m["page_end"] + 1)):
            return rank
    return None


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "evaluation" / "smoke_v1.json"
    items = [q for q in json.loads(path.read_text(encoding="utf-8"))["questions"] if not q["should_abstain"]]
    retrievers = {
        "vector_v1": lambda q: vector_search(q, k=K),
        "bm25": lambda q: bm25_search(q, K),
        "hybrid_rrf": lambda q: hybrid_search(q, k=K),
    }
    summary, per_question = {}, []
    for name, fn in retrievers.items():
        ranks = [first_relevant_rank(fn(it["question"]), it) for it in items]
        summary[name] = {
            f"hit@{K}": round(sum(r is not None for r in ranks) / len(items), 3),
            "mrr": round(sum(1 / r for r in ranks if r) / len(items), 3),
        }
        per_question.append({name: dict(zip([it["id"] for it in items], ranks))})
    for name, s in summary.items():
        print(f"{name:11} hit@{K}={s[f'hit@{K}']}  MRR={s['mrr']}")
    for row in per_question:
        print(row)
    out = ROOT / "evaluation" / "benchmark_results" / f"retrieval_{path.stem}_{datetime.now():%Y%m%d_%H%M%S}.json"
    out.write_text(json.dumps({"dataset": path.stem, "k": K, "n_questions": len(items),
                               "summary": summary, "ranks": per_question}, indent=2) + "\n", encoding="utf-8")
    print(f"report: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
