"""Page-aware chunking.

Why chunk: an LLM/embedding model works best on small focused pieces of text,
not a 12-page PDF. Each chunk remembers which pages it came from so answers can
cite "document, pages X-Y".

Strategy: sliding word window with overlap (so a sentence cut at a boundary
still appears whole in the neighbouring chunk), preferring to end at a sentence.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from backend.ingestion.pdf_extractor import PageText

DEFAULT_CHUNK_WORDS = 200
DEFAULT_OVERLAP_WORDS = 40
SENTENCE_SEARCH_WORDS = 40  # how far back we look for a sentence end


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    doc_id: str
    page_start: int
    page_end: int
    text: str
    word_count: int
    metadata: dict


def _ends_sentence(word: str) -> bool:
    return word.endswith((".", "?", "!", "।"))


def chunk_pages(
    pages: list[PageText],
    metadata: dict | None = None,
    chunk_words: int = DEFAULT_CHUNK_WORDS,
    overlap_words: int = DEFAULT_OVERLAP_WORDS,
) -> list[Chunk]:
    if chunk_words <= 0 or not 0 <= overlap_words < chunk_words:
        raise ValueError("need chunk_words > 0 and 0 <= overlap_words < chunk_words")
    if not pages:
        return []

    doc_id = pages[0].doc_id
    words: list[tuple[str, int]] = [
        (word, page.page_number) for page in pages for word in page.text.split()
    ]

    chunks: list[Chunk] = []
    start = 0
    while start < len(words):
        end = min(start + chunk_words, len(words))
        if end < len(words):  # not the last chunk: try to stop at a sentence end
            floor = max(start + chunk_words - SENTENCE_SEARCH_WORDS, start + 1)
            for i in range(end, floor, -1):
                if _ends_sentence(words[i - 1][0]):
                    end = i
                    break
        window = words[start:end]
        chunks.append(
            Chunk(
                chunk_id=f"{doc_id}:{len(chunks):04d}",
                doc_id=doc_id,
                page_start=window[0][1],
                page_end=window[-1][1],
                text=" ".join(w for w, _ in window),
                word_count=len(window),
                metadata=dict(metadata or {}),
            )
        )
        if end >= len(words):
            break
        start = max(end - overlap_words, start + 1)  # always move forward
    return chunks


def write_chunks_jsonl(chunks: list[Chunk], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(asdict(chunk), ensure_ascii=False) + "\n")
