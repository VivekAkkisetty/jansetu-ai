from backend.rag.naive import vector_store as vs


def fake_embed(texts):
    # tiny deterministic 2-d "embedding": [mentions 'tax', mentions 'land']
    return [[float("tax" in t), float("land" in t)] for t in texts]


def test_index_and_search_returns_cited_metadata(tmp_path, monkeypatch):
    monkeypatch.setattr(vs, "embed_passages", fake_embed)
    monkeypatch.setattr(vs, "embed_query", lambda q: fake_embed([q])[0])
    chunks = [
        {"chunk_id": "d:0", "doc_id": "d", "page_start": 1, "page_end": 1,
         "text": "income tax payers are excluded", "metadata": {"scheme_id": "s1"}},
        {"chunk_id": "d:1", "doc_id": "d", "page_start": 2, "page_end": 3,
         "text": "land holding farmers", "metadata": {"scheme_id": "s1"}},
    ]
    assert vs.build_index(chunks, tmp_path) == 2
    assert vs.build_index(chunks, tmp_path) == 2  # re-run is idempotent (upsert)
    top = vs.search("tax", k=1, path=tmp_path)[0]
    assert top["chunk_id"] == "d:0"
    assert top["metadata"]["page_start"] == 1 and top["metadata"]["scheme_id"] == "s1"


def test_rebuild_removes_stale_chunks(tmp_path, monkeypatch):
    monkeypatch.setattr(vs, "embed_passages", fake_embed)
    old = [{"chunk_id": "old:0", "doc_id": "old", "page_start": 1, "page_end": 1,
            "text": "tax rule superseded", "metadata": {}}]
    new = [{"chunk_id": "new:0", "doc_id": "new", "page_start": 1, "page_end": 1,
            "text": "land rule current", "metadata": {}}]
    vs.build_index(old, tmp_path)
    assert vs.build_index(new, tmp_path) == 1
    assert vs._collection(tmp_path).get()["ids"] == ["new:0"]
