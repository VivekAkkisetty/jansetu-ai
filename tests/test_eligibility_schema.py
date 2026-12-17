import copy

from backend.eligibility.schema import load_rules, validate_rules


def test_pm_kisan_rules_file_is_valid_and_draft():
    doc = load_rules("central-pm-kisan")
    assert doc["status"] == "draft"  # must stay draft until a human verifies it
    assert {c["effect"] for c in doc["conditions"]} == {"required", "excludes"}


def test_every_condition_has_page_evidence():
    doc = load_rules("central-pm-kisan")
    assert all(c["evidence"]["page"] >= 1 and c["evidence"]["clause"] for c in doc["conditions"])


def test_validator_catches_problems():
    doc = copy.deepcopy(load_rules("central-pm-kisan"))
    doc["conditions"][0]["operator"] = "approx"
    doc["conditions"][1]["attribute"] = "aadhaar_number"
    doc["conditions"][2]["evidence"] = {}
    doc["conditions"].append(dict(doc["conditions"][3]))  # duplicate id
    problems = validate_rules(doc)
    assert any("bad operator" in p for p in problems)
    assert any("unknown attribute aadhaar_number" in p for p in problems)
    assert any("evidence" in p for p in problems)
    assert any("duplicate condition id" in p for p in problems)


def test_missing_top_level_field():
    assert validate_rules({"scheme_id": "x"})[0].startswith("missing field")
