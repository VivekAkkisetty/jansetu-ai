import pymupdf
import pytest

from backend.ingestion.pdf_extractor import clean_text, extract_pdf, sha256_of


def make_pdf(path, pages):
    doc = pymupdf.open()
    for text in pages:
        doc.new_page().insert_text((72, 72), text)
    doc.save(path)
    doc.close()


def test_page_numbers_are_one_based_and_ordered(tmp_path):
    pdf = tmp_path / "doc.pdf"
    make_pdf(pdf, ["first page", "second page"])
    pages = extract_pdf(pdf)
    assert [p.page_number for p in pages] == [1, 2]
    assert "second" in pages[1].text
    assert pages[0].doc_id == "doc"


def test_rejects_non_pdf(tmp_path):
    fake = tmp_path / "fake.pdf"
    fake.write_bytes(b"<html>not a pdf</html>")
    with pytest.raises(ValueError):
        extract_pdf(fake)


def test_clean_text_joins_hyphenated_words_and_collapses_space():
    assert clean_text("bene-\nfit   amount\n\n\n\nnext") == "benefit amount\n\nnext"


def test_sha256_is_stable(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"abc")
    assert sha256_of(f) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
