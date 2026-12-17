import pytest

from backend.ingestion.chunker import chunk_pages
from backend.ingestion.pdf_extractor import PageText


def pages(*texts):
    return [PageText("doc", i, t) for i, t in enumerate(texts, start=1)]


def test_small_doc_is_single_chunk_with_metadata():
    chunks = chunk_pages(pages("one two three."), {"scheme_id": "s1"})
    assert len(chunks) == 1
    assert chunks[0].metadata == {"scheme_id": "s1"}
    assert chunks[0].chunk_id == "doc:0000"


def test_chunks_overlap_and_cover_all_words():
    text = " ".join(f"w{i}" for i in range(100))
    chunks = chunk_pages(pages(text), chunk_words=30, overlap_words=10)
    assert len(chunks) > 1
    assert chunks[0].text.split()[-1] in chunks[1].text.split()  # overlap exists
    assert chunks[-1].text.split()[-1] == "w99"  # nothing lost at the end
    assert all(c.word_count <= 30 for c in chunks)


def test_page_range_is_tracked_across_pages():
    chunks = chunk_pages(pages("a b c d", "e f g h"), chunk_words=100, overlap_words=0)
    assert (chunks[0].page_start, chunks[0].page_end) == (1, 2)


def test_prefers_sentence_end():
    text = " ".join(["word"] * 25) + " end. " + " ".join(["more"] * 30)
    chunks = chunk_pages(pages(text), chunk_words=30, overlap_words=5)
    assert chunks[0].text.endswith("end.")


def test_invalid_settings_rejected():
    with pytest.raises(ValueError):
        chunk_pages(pages("x"), chunk_words=10, overlap_words=10)


def test_empty_input():
    assert chunk_pages([]) == []
