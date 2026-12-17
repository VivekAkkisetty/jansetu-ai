from backend.ingestion.versioning import (
    DUPLICATE,
    NEW,
    NEW_VERSION,
    UNCHANGED,
    active_sha256s,
    load_registry,
    register_document,
    save_registry,
)


def reg():
    return {"documents": {}}


def test_first_registration_is_new_and_active():
    r = reg()
    assert register_document(r, "u1", "aaa", "p1", "2026-12-17") == NEW
    assert r["documents"]["u1"][0]["status"] == "active"
    assert r["documents"]["u1"][0]["version"] == 1


def test_same_checksum_is_unchanged():
    r = reg()
    register_document(r, "u1", "aaa", "p1", "d1")
    assert register_document(r, "u1", "aaa", "p1", "d2") == UNCHANGED
    assert len(r["documents"]["u1"]) == 1


def test_changed_content_supersedes_old_version():
    r = reg()
    register_document(r, "u1", "aaa", "p1", "d1")
    assert register_document(r, "u1", "bbb", "p1", "d2") == NEW_VERSION
    old, new = r["documents"]["u1"]
    assert old["status"] == "superseded" and old["superseded_on"] == "d2"
    assert new["status"] == "active" and new["version"] == 2
    assert active_sha256s(r) == {"bbb"}  # stale version is excluded


def test_same_content_under_other_url_is_duplicate():
    r = reg()
    register_document(r, "u1", "aaa", "p1", "d1")
    assert register_document(r, "u2", "aaa", "p2", "d1") == DUPLICATE
    assert "u2" not in r["documents"]


def test_save_and_load_roundtrip(tmp_path):
    r = reg()
    register_document(r, "u1", "aaa", "p1", "d1")
    path = tmp_path / "meta" / "registry.json"
    save_registry(r, path)
    assert load_registry(path) == r
    assert load_registry(tmp_path / "missing.json") == {"documents": {}}
