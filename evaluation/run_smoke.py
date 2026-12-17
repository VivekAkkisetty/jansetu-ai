"""Run a smoke question set against Naive RAG and write a reproducible report.

Run from project root:  python -m evaluation.run_smoke [evaluation/smoke_v1.json]
Exit code 0 = gate passed (every question without a `known_gap` passed).
"""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from backend.ingestion.chunker import DEFAULT_CHUNK_WORDS, DEFAULT_OVERLAP_WORDS
from backend.embeddings.embedder import MODEL_NAME as EMBED_MODEL
from backend.models.gemini_client import DEFAULT_MODEL as LLM_MODEL
from backend.rag.naive.pipeline import answer_question

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "evaluation" / "benchmark_results"
TOP_K = 5
PAUSE_S = 2  # stay well inside free-tier rate limits


def _norm(text: str) -> str:
    return text.lower().replace(",", "")


def evaluate(item: dict, result) -> tuple[bool, list[str]]:
    """Return (passed, reasons_for_failure). Pure function: unit-testable."""
    problems: list[str] = []
    if item["should_abstain"]:
        if not result.abstained:
            problems.append("expected abstention, got an answer")
        return not problems, problems

    if result.abstained:
        return False, ["abstained on an answerable question"]
    answer = _norm(result.answer)
    for keyword in item["keywords"]:  # "a|b" means either word is fine
        if not any(re.search(re.escape(alt), answer) for alt in keyword.split("|")):
            problems.append(f"missing keyword: {keyword}")
    expected = set(item["expected_pages"])
    cited_ok = any(
        c.doc_id == item["expected_doc"] and expected & set(range(c.page_start, c.page_end + 1))
        for c in result.citations
    )
    if not cited_ok:
        problems.append("no citation to the expected document/pages")
    return not problems, problems


def main() -> int:
    dataset_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "evaluation" / "smoke_v1.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    rows = []
    for item in dataset["questions"]:
        try:
            result = answer_question(item["question"], k=TOP_K)
            passed, problems = evaluate(item, result)
            row = {"abstained": result.abstained, "latency_s": result.latency_s,
                   "citations": [f"{c.doc_id} p.{c.page_start}-{c.page_end}" for c in result.citations],
                   "answer": result.answer}
        except Exception as exc:  # provider/network failure counts as a failure, never crashes the run
            passed, problems, row = False, [f"error: {type(exc).__name__}"], {}
        rows.append({"id": item["id"], "category": item["category"], "passed": passed,
                     "problems": problems, "known_gap": item.get("known_gap"), **row})
        flag = "PASS" if passed else ("GAP " if item.get("known_gap") else "FAIL")
        print(f"[{flag}] {item['id']} {item['category']:12} {row.get('latency_s')}s {'; '.join(problems)}")
        time.sleep(PAUSE_S)

    gated = [r for r in rows if not r["known_gap"]]
    latencies = [r["latency_s"] for r in rows if r.get("latency_s") is not None]
    summary = {
        "passed": sum(r["passed"] for r in rows), "total": len(rows),
        "gate_passed": all(r["passed"] for r in gated),
        "gated_passed": sum(r["passed"] for r in gated), "gated_total": len(gated),
        "median_latency_s": sorted(latencies)[len(latencies) // 2] if latencies else None,
    }
    report = {
        "dataset": dataset["name"], "rag_version": "v1_naive",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "settings": {"llm": LLM_MODEL, "embedding": EMBED_MODEL, "top_k": TOP_K,
                     "chunk_words": DEFAULT_CHUNK_WORDS, "overlap_words": DEFAULT_OVERLAP_WORDS},
        "summary": summary, "results": rows,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out = RESULTS_DIR / f"{dataset['name']}_v1_{datetime.now():%Y%m%d_%H%M%S}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n{summary}\nreport: {out.relative_to(ROOT)}")
    return 0 if summary["gate_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
