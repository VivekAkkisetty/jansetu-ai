"""Build the index:  python -m backend.rag.naive.index_cli
Search from terminal: python -m backend.rag.naive.index_cli "your question"
"""

from __future__ import annotations

import sys

from backend.rag.naive.vector_store import build_index, load_chunks, search


def main() -> None:
    if len(sys.argv) > 1:
        for hit in search(" ".join(sys.argv[1:]), k=3):
            m = hit["metadata"]
            print(f"\n[{hit['score']}] {m['doc_id']} p.{m['page_start']}-{m['page_end']}")
            print(hit["text"][:300].replace("\n", " "))
        return
    chunks = load_chunks()
    print(f"indexed chunks in store: {build_index(chunks)} (from {len(chunks)} chunk records)")


if __name__ == "__main__":
    main()
