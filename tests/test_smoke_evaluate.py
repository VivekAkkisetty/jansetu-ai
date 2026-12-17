from backend.rag.naive.pipeline import Citation, RagAnswer
from evaluation.run_smoke import evaluate

ITEM = {"should_abstain": False, "expected_doc": "g", "expected_pages": [10], "keywords": ["6000", "three|3"]}


def ans(text, cites, abstained=False):
    return RagAnswer(text, abstained, cites)


def test_pass_needs_keywords_and_page_citation():
    ok, problems = evaluate(ITEM, ans("Rs 6,000 in 3 parts", [Citation("S1", "g", 9, 10, "u")]))
    assert ok, problems


def test_wrong_page_fails():
    ok, problems = evaluate(ITEM, ans("Rs 6000 in three", [Citation("S1", "g", 2, 3, "u")]))
    assert not ok and "expected document/pages" in problems[0]


def test_missing_keyword_fails():
    ok, problems = evaluate(ITEM, ans("Rs 6000", [Citation("S1", "g", 10, 10, "u")]))
    assert not ok and problems == ["missing keyword: three|3"]


def test_abstention_items():
    item = {"should_abstain": True}
    assert evaluate(item, ans("x", [], abstained=True))[0]
    assert not evaluate(item, ans("x", [Citation("S1", "g", 1, 1, "u")]))[0]
