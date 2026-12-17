"""Rule-based query expansion for retrieval (a light, deterministic form of query rewriting).

Users ask "who cannot get X?" while guidelines say "Exclusion criteria". We append
the official vocabulary to the *retrieval* query only; the LLM still sees the
user's original question. Rules are small, readable and unit-tested.
"""

from __future__ import annotations

import re

# (pattern in the user's question, official terms to add)
RULES: list[tuple[str, str]] = [
    (r"\b(not eligible|ineligible|cannot get|can't get|cant get|who can ?not|excluded|exclusions?|"
     r"evariki raadu|evariki radu|raadu)\b", "exclusion criteria excluded not eligible"),
    (r"\b(eligible|eligibility|who can|qualify|arhulu|evariki)\b", "eligibility criteria eligible beneficiaries"),
    (r"\b(how (much|many)|amount|entha|dabbu|money|benefit)\b", "amount benefit Rs financial assistance per year"),
    (r"\b(apply|application|register|registration|enrol|enroll|ela apply)\b", "application process registration enrolment"),
    (r"\b(documents?|papers?|patralu)\b", "documents required"),
]


def expand_query(question: str) -> str:
    q = question.lower()
    extra = [terms for pattern, terms in RULES if re.search(pattern, q)]
    return question if not extra else f"{question} {' '.join(extra)}"
