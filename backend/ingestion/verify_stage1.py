"""Stage 1 exit-gate checks. Run: python -m backend.ingestion.verify_stage1

Exit code 0 only if every check passes.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

from backend.ingestion.build_chunks import MANIFEST, OUT_DIR, REGISTRY, ROOT, build_all
from backend.ingestion.pdf_extractor import extract_pdf, sha256_of
from backend.ingestion.versioning import active_sha256s, load_registry
from backend.eligibility.schema import RULES_DIR, validate_rules

REQUIRED_METADATA = {
    "scheme_id", "jurisdiction", "category", "source_url", "sha256", "access_date", "status",
}


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"[{'PASS' if ok else 'FAIL'}] {label} {detail}".rstrip())
    return ok


def main() -> int:
    results: list[bool] = []
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    registry = load_registry(REGISTRY)
    active = active_sha256s(registry)

    downloaded = [
        (s, src) for s in manifest["schemes"] for src in s["sources"] if src.get("downloaded")
    ]
    results.append(check("manifest has downloaded sources", len(downloaded) > 0, f"({len(downloaded)})"))

    for scheme, src in downloaded:
        path = ROOT / src["local_path"]
        ok = path.exists() and sha256_of(path) == src["sha256"] and src["sha256"] in active
        results.append(check(f"checksum + active in registry: {path.name}", ok))
        results.append(check(f"official source URL recorded: {path.name}", src["url"].startswith("https://")))

    first = build_all()
    second = build_all()
    results.append(check("ingestion reproducible (2 runs identical)",
                         {k: [asdict(c) for c in v] for k, v in first.items()}
                         == {k: [asdict(c) for c in v] for k, v in second.items()}))

    for stem, chunks in first.items():
        pdf = next(ROOT / src["local_path"] for _, src in downloaded if Path(src["local_path"]).stem == stem)
        pages = {p.page_number: p.text for p in extract_pdf(pdf)}
        ids = [c.chunk_id for c in chunks]
        results.append(check(f"{stem}: unique chunk ids", len(ids) == len(set(ids)), f"({len(ids)})"))
        results.append(check(f"{stem}: metadata complete",
                             all(REQUIRED_METADATA <= c.metadata.keys() for c in chunks)))
        results.append(check(f"{stem}: page ranges valid",
                             all(1 <= c.page_start <= c.page_end <= max(pages) for c in chunks)))
        # Traceability: every chunk word-sequence start must appear on its cited start page.
        trace_ok = all(" ".join(c.text.split()[:4]) in " ".join(pages[c.page_start].split()) for c in chunks)
        results.append(check(f"{stem}: chunk text found on cited page", trace_ok))
        on_disk = OUT_DIR / f"{stem}.chunks.jsonl"
        results.append(check(f"{stem}: chunk file on disk matches", on_disk.exists()
                             and on_disk.read_text(encoding="utf-8").count("\n") == len(chunks)))

    for rules_file in sorted(RULES_DIR.glob("*.json")):
        rules = json.loads(rules_file.read_text(encoding="utf-8"))
        problems = validate_rules(rules)
        results.append(check(f"eligibility schema valid: {rules_file.name}", not problems, "; ".join(problems)))
        results.append(check(f"rules point at an active document: {rules_file.name}", rules["source"]["sha256"] in active))

    passed = sum(results)
    print(f"\n{passed}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
