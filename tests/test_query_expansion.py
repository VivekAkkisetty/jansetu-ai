from backend.retrieval.query_expansion import expand_query


def test_exclusion_vocabulary_added():
    assert "exclusion criteria" in expand_query("Who cannot get PM-KISAN?")
    assert "exclusion criteria" in expand_query("Who is not eligible for PM-KISAN?")


def test_original_question_kept_first():
    q = "PM-KISAN lo entha dabbu istaru?"
    assert expand_query(q).startswith(q) and "amount" in expand_query(q)


def test_unrelated_question_unchanged():
    assert expand_query("What is a Soil Health Card?") == "What is a Soil Health Card?"
