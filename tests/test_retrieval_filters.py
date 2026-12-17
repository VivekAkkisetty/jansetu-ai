from backend.rag.naive import vector_store as vs
from backend.retrieval import hybrid
from backend.retrieval.bm25 import BM25Index
from backend.retrieval.filters import RetrievalFilter, active_versions, make_filter

OLD, NEW = "sha-old", "sha-new"


def chunk(cid, text, sha, scheme="s1", jurisdiction="central"):
    return {"chunk_id": cid, "doc_id": cid.split(":")[0], "page_start": 1, "page_end": 1, "text": text,
            "metadata": {"sha256": sha, "scheme_id": scheme, "jurisdiction": jurisdiction}}


# A scheme amended once (old version superseded) plus an AP and a TS scheme.
CHUNKS = [
    chunk("v1:0", "pension amount is rupees 3000 per month", OLD),
    chunk("v2:0", "pension amount is rupees 4000 per month", NEW),
    chunk("ap:0", "andhra pension rupees amount", NEW, "ap-s", "andhra_pradesh"),
    chunk("ts:0", "telangana pension rupees amount", NEW, "ts-s", "telangana"),
]


def test_superseded_version_never_matches():
    flt = RetrievalFilter(active_sha256=frozenset({NEW}))
    assert not flt.matches(CHUNKS[0]["metadata"])
    assert flt.matches(CHUNKS[1]["metadata"])
    assert not flt.matches({"scheme_id": "s1"})  # no checksum = not a registered document


def test_scheme_and_jurisdiction_filters():
    ts_only = RetrievalFilter(jurisdictions=("central", "telangana"), active_sha256=frozenset({NEW}))
    assert [c["chunk_id"] for c in CHUNKS if ts_only.matches(c["metadata"])] == ["v2:0", "ts:0"]
    ap_scheme = RetrievalFilter(scheme_ids=("ap-s",), active_sha256=frozenset({NEW}))
    assert [c["chunk_id"] for c in CHUNKS if ap_scheme.matches(c["metadata"])] == ["ap:0"]


def test_named_scheme_overrides_map_state():
    flt = make_filter(["ap-s"], ["central", "telangana"])
    assert flt.scheme_ids == ("ap-s",) and flt.jurisdictions == ()
    assert make_filter(None, ["central", "telangana"]).jurisdictions == ("central", "telangana")


def test_chroma_where_shapes():
    one = RetrievalFilter(active_sha256=frozenset({NEW}))
    assert one.chroma_where() == {"sha256": NEW}
    both = RetrievalFilter(scheme_ids=("a", "b"), active_sha256=frozenset({NEW}))
    assert both.chroma_where() == {"$and": [{"sha256": NEW}, {"scheme_id": {"$in": ["a", "b"]}}]}
    assert RetrievalFilter(active_sha256=frozenset()).chroma_where() == {"sha256": "__no_match__"}


def test_vector_search_skips_stale_version_left_in_index(tmp_path, monkeypatch):
    # Simulates an index that still holds the old version (e.g. a failed rebuild).
    emb = lambda texts: [[float("pension" in t), float("3000" in t)] for t in texts]  # noqa: E731
    monkeypatch.setattr(vs, "embed_passages", emb)
    monkeypatch.setattr(vs, "embed_query", lambda q: emb([q])[0])
    vs.build_index(CHUNKS, tmp_path)
    flt = RetrievalFilter(active_sha256=frozenset({NEW}))
    ids = [h["chunk_id"] for h in vs.search("pension 3000", k=4, path=tmp_path, flt=flt)]
    assert "v1:0" not in ids and "v2:0" in ids


def test_bm25_search_skips_stale_version(monkeypatch):
    monkeypatch.setattr(hybrid, "_bm25_over_chunks", lambda: (CHUNKS, BM25Index([c["text"] for c in CHUNKS])))
    flt = RetrievalFilter(active_sha256=frozenset({NEW}))
    ids = [h["chunk_id"] for h in hybrid.bm25_search("pension 3000 per month", 4, flt)]
    assert ids and "v1:0" not in ids


def test_real_registry_marks_every_indexed_document_active():
    active = active_versions()
    chunks = vs.load_chunks()
    if not chunks:  # chunks are built locally / on deploy, not committed
        return
    assert {c["metadata"]["sha256"] for c in chunks} <= active
