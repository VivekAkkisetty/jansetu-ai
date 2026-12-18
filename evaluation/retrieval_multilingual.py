"""Retrieval benchmark by language, through the same retrieve() the app uses.

Hit@5 and MRR per language (English / Tenglish / Telugu script). With --rewrite,
questions go through the query rewriter first (makes LLM calls only for
non-English questions).

Run from project root:
  python -m evaluation.retrieval_multilingual            # baseline
  python -m evaluation.retrieval_multilingual --rewrite  # with query rewriting
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from backend.rag.naive.pipeline import retrieve
from evaluation.retrieval_bench import first_relevant_rank

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "evaluation" / "retrieval_multilingual_v1.json"
K = 5


def main() -> None:
    use_rewrite = "--rewrite" in sys.argv
    items = json.loads(DATASET.read_text(encoding="utf-8"))["questions"]
    ranks: dict[str, int | None] = {}
    for it in items:
        ranks[it["id"]] = first_relevant_rank(retrieve(it["question"], k=K, rewrite=use_rewrite), it)

    by_lang: dict[str, list] = defaultdict(list)
    for it in items:
        by_lang[it["lang"]].append(ranks[it["id"]])
    summary = {
        lang: {f"hit@{K}": round(sum(r is not None for r in rs) / len(rs), 3),
               "mrr": round(sum(1 / r for r in rs if r) / len(rs), 3), "n": len(rs)}
        for lang, rs in by_lang.items()
    }
    label = "rewrite" if use_rewrite else "baseline"
    for lang, s in summary.items():
        print(f"{label:8} {lang:9} hit@{K}={s[f'hit@{K}']}  MRR={s['mrr']}  (n={s['n']})")
    print("misses:", [qid for qid, r in ranks.items() if r is None])
    out = ROOT / "evaluation" / "benchmark_results" / f"retrieval_multilingual_{label}_{datetime.now():%Y%m%d_%H%M%S}.json"
    out.write_text(json.dumps({"dataset": DATASET.stem, "mode": label, "k": K, "summary": summary,
                               "ranks": ranks}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"report: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
