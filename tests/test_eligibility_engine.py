from backend.eligibility.engine import CANNOT_DECIDE, LIKELY_ELIGIBLE, NOT_ELIGIBLE, evaluate
from backend.eligibility.schema import load_rules

RULES = load_rules("central-pm-kisan")
CLEAN = {name: False for name, spec in RULES["attributes"].items() if spec["type"] == "bool"}
CLEAN.update(owns_cultivable_land=True, name_in_land_records=True, member_monthly_pension_excluding_mts_group_d=0)


def test_clean_profile_is_likely_eligible():
    assert evaluate(RULES, CLEAN).outcome == LIKELY_ELIGIBLE


def test_income_tax_payer_excluded_with_page_evidence():
    r = evaluate(RULES, {**CLEAN, "member_paid_income_tax_last_year": True})
    assert r.outcome == NOT_ELIGIBLE and [f.condition_id for f in r.blocking] == ["X6"]
    assert r.blocking[0].page == 3


def test_pension_threshold_boundary():
    assert evaluate(RULES, {**CLEAN, "member_monthly_pension_excluding_mts_group_d": 9999}).outcome == LIKELY_ELIGIBLE
    assert evaluate(RULES, {**CLEAN, "member_monthly_pension_excluding_mts_group_d": 10000}).outcome == NOT_ELIGIBLE


def test_unknown_answer_cannot_decide_but_exclusion_still_wins():
    assert evaluate(RULES, {**CLEAN, "member_paid_income_tax_last_year": None}).outcome == CANNOT_DECIDE
    r = evaluate(RULES, {**CLEAN, "name_in_land_records": None, "owns_cultivable_land": False})
    assert r.outcome == NOT_ELIGIBLE
