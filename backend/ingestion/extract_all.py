"""Extract every PDF under data/raw into data/processed/<jurisdiction>/<doc>.pages.jsonl.

Run from project root:  python -m backend.ingestion.extract_all
"""

from __future__ import annotations

from pathlib import Path

from backend.ingestion.pdf_extractor import extract_pdf, sha256_of, write_pages_jsonl

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"


def main() -> None:
    for pdf_path in sorted(RAW_DIR.glob("*/*.pdf")):
        jurisdiction = pdf_path.parent.name
        pages = extract_pdf(pdf_path)
        out = PROCESSED_DIR / jurisdiction / f"{pdf_path.stem}.pages.jsonl"
        write_pages_jsonl(pages, out)
        empty = sum(1 for p in pages if not p.text)
        chars = sum(len(p.text) for p in pages)
        print(
            f"{jurisdiction}/{pdf_path.name}: pages={len(pages)} "
            f"empty_pages={empty} chars={chars} sha256={sha256_of(pdf_path)[:12]}"
        )


if __name__ == "__main__":
    main()
