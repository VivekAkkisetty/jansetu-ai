"""Page-aware PDF text extraction.

Why page-aware: chatbot citations must say "document X, page N", so every
piece of text keeps the page number it came from.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import pymupdf

MAX_PDF_BYTES = 30 * 1024 * 1024  # refuse unexpectedly large files


@dataclass(frozen=True)
class PageText:
    doc_id: str
    page_number: int  # 1-based, matches what a reader sees in a PDF viewer
    text: str


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def clean_text(raw: str) -> str:
    """Light cleaning only: keeps meaning, fixes PDF line-break noise."""
    text = raw.replace("­", "")  # soft hyphen
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # re-join hyphenated words
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf(path: Path, doc_id: str | None = None) -> list[PageText]:
    """Extract cleaned text per page. Raises ValueError for non-PDF/oversized files."""
    path = Path(path)
    if path.stat().st_size > MAX_PDF_BYTES:
        raise ValueError(f"{path.name}: file too large")
    with path.open("rb") as f:
        if f.read(5) != b"%PDF-":
            raise ValueError(f"{path.name}: not a PDF")

    doc_id = doc_id or path.stem
    pages: list[PageText] = []
    with pymupdf.open(path) as pdf:
        for index, page in enumerate(pdf, start=1):
            pages.append(PageText(doc_id, index, clean_text(page.get_text("text"))))
    return pages


def write_pages_jsonl(pages: list[PageText], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for page in pages:
            f.write(json.dumps(asdict(page), ensure_ascii=False) + "\n")
