"""Deterministic eligibility check: rules + answers -> result. No LLM involved.

Answers use None for "I don't know". Outcomes:
  not_eligible    - an exclusion applies, or a required condition is clearly not met
  likely_eligible - every required condition met and no exclusion applies
  cannot_decide   - some needed answer is unknown
Each outcome lists the conditions behind it, with page evidence, so the user can check.
"""

from __future__ import annotations

from dataclasses import dataclass, field

NOT_ELIGIBLE, LIKELY_ELIGIBLE, CANNOT_DECIDE = "not_eligible", "likely_eligible", "cannot_decide"


@dataclass
class Finding:
    condition_id: str
    description: str
    page: int
    clause: str


@dataclass
class EligibilityResult:
    outcome: str
    blocking: list[Finding] = field(default_factory=list)  # why not eligible
    unknown: list[Finding] = field(default_factory=list)   # answers still missing
    rules_status: str = "draft"


def _holds(operator: str, actual, expected) -> bool:
    if operator == "eq":
        return actual == expected
    if operator == "ne":
        return actual != expected
    if operator == "gte":
        return actual >= expected
    if operator == "lte":
        return actual <= expected
    if operator == "in":
        return actual in expected
    raise ValueError(f"unknown operator {operator}")


def evaluate(rules: dict, answers: dict) -> EligibilityResult:
    blocking: list[Finding] = []
    unknown: list[Finding] = []
    for cond in rules["conditions"]:
        f = Finding(cond["id"], cond["description"], cond["evidence"]["page"], cond["evidence"]["clause"])
        actual = answers.get(cond["attribute"])
        if actual is None:
            unknown.append(f)
            continue
        holds = _holds(cond["operator"], actual, cond["value"])
        if (cond["effect"] == "required" and not holds) or (cond["effect"] == "excludes" and holds):
            blocking.append(f)
    outcome = NOT_ELIGIBLE if blocking else (CANNOT_DECIDE if unknown else LIKELY_ELIGIBLE)
    return EligibilityResult(outcome, blocking, unknown, rules.get("status", "draft"))
