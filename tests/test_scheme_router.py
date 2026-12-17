from backend.retrieval.scheme_router import collapse, detect_schemes


def test_collapse_spelling_variants():
    assert collapse("PM Kisan Maan-Dhan") == collapse("pm-kisan maandhan")


def test_longest_alias_wins():
    assert detect_schemes("Who is eligible to join PM Kisan Maandhan?") == ["central-pm-kmy"]
    assert detect_schemes("PM-KISAN lo entha dabbu istaru?") == ["central-pm-kisan"]


def test_state_and_none():
    assert detect_schemes("Rythu Bharosa per acre entha?") == ["ts-rythu-bharosa"]
    assert detect_schemes("Annadatha Sukhibhava eligibility") == ["ap-annadata-sukhibhava"]
    assert detect_schemes("What schemes exist for farmers?") == []


def test_multiple_schemes():
    assert set(detect_schemes("Compare PMAY-G and PMAY Urban")) == {"central-pmay-g", "central-pmay-u"}
