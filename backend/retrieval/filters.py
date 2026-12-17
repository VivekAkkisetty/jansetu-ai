"""Metadata filters applied at query time, the same way for vector and BM25 search.

Why at query time too: ingestion already drops superseded documents, but if an old
index is ever left behind (a failed rebuild, a copied .chroma folder), a superseded
version could still be retrieved. Checking each chunk's sha256 against the registry's
active versions makes stale answers impossible, not just unlikely.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from backend.ingestion.versioning import active_sha256s, load_registry

REGISTRY = Path(__file__).resolve().parents[2] / "data" / "metadata" / "registry.json"


@lru_cache(maxsize=1)
def active_versions(path: Path = REGISTRY) -> frozenset[str]:
    return frozenset(active_sha256s(load_registry(path)))


@dataclass(frozen=True)
class RetrievalFilter:
    """scheme_ids / jurisdictions: None or empty means "no restriction"."""

    scheme_ids: tuple[str, ...] = ()
    jurisdictions: tuple[str, ...] = ()
    active_sha256: frozenset[str] | None = None  # None = load from the registry

    def _active(self) -> frozenset[str]:
        return self.active_sha256 if self.active_sha256 is not None else active_versions()

    def matches(self, metadata: dict) -> bool:
        if metadata.get("sha256") not in self._active():
            return False
        if self.scheme_ids and metadata.get("scheme_id") not in self.scheme_ids:
            return False
        if self.jurisdictions and metadata.get("jurisdiction") not in self.jurisdictions:
            return False
        return True

    def chroma_where(self) -> dict:
        clauses = [_field_in("sha256", sorted(self._active()))]
        if self.scheme_ids:
            clauses.append(_field_in("scheme_id", list(self.scheme_ids)))
        if self.jurisdictions:
            clauses.append(_field_in("jurisdiction", list(self.jurisdictions)))
        return clauses[0] if len(clauses) == 1 else {"$and": clauses}


def _field_in(field: str, values: list[str]) -> dict:
    if not values:  # nothing allowed: match no chunk (Chroma rejects an empty $in)
        return {field: "__no_match__"}
    return {field: values[0]} if len(values) == 1 else {field: {"$in": values}}


def make_filter(
    scheme_ids: list[str] | None = None, jurisdictions: list[str] | None = None
) -> RetrievalFilter:
    """A named scheme is the most specific signal, so it replaces the state filter."""
    if scheme_ids:
        return RetrievalFilter(scheme_ids=tuple(scheme_ids))
    return RetrievalFilter(jurisdictions=tuple(jurisdictions or ()))
