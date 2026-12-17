"""Eligibility rule schema (Stage 1). The rule *engine* comes in Stage 5.

Why structured rules: eligibility must be decided by deterministic code, not
guessed by an LLM. Every condition points to the exact page/clause it came from,
and a rule file stays "draft" until a human has checked it against the source.

Result categories the engine will produce: eligible / not_eligible / unknown
(unknown = a needed attribute was not provided; we ask instead of guessing).
"""

from __future__ import annotations

import json
from pathlib import Path

RULES_DIR = Path(__file__).resolve().parents[2] / "data" / "metadata" / "rules"

OPERATORS = {"eq", "ne", "gte", "lte", "in"}
EFFECTS = {"required", "excludes"}  # required: must be true to be eligible; excludes: if true -> not eligible
STATUSES = {"draft", "verified", "superseded"}
ATTRIBUTE_TYPES = {"bool", "number", "enum"}


def validate_rules(doc: dict) -> list[str]:
    """Return a list of problems; empty list means the rule file is structurally valid."""
    problems: list[str] = []
    for key in ("scheme_id", "rules_version", "status", "source", "attributes", "conditions"):
        if key not in doc:
            problems.append(f"missing field: {key}")
    if problems:
        return problems
    if doc["status"] not in STATUSES:
        problems.append(f"bad status: {doc['status']}")
    for key in ("doc_id", "sha256"):
        if not doc["source"].get(key):
            problems.append(f"source.{key} missing")

    attributes = doc["attributes"]
    for name, spec in attributes.items():
        if spec.get("type") not in ATTRIBUTE_TYPES:
            problems.append(f"attribute {name}: bad type")
        if not spec.get("question"):
            problems.append(f"attribute {name}: missing user-facing question")

    seen_ids: set[str] = set()
    for cond in doc["conditions"]:
        cid = cond.get("id", "?")
        if cid in seen_ids:
            problems.append(f"duplicate condition id: {cid}")
        seen_ids.add(cid)
        if cond.get("attribute") not in attributes:
            problems.append(f"{cid}: unknown attribute {cond.get('attribute')}")
        if cond.get("operator") not in OPERATORS:
            problems.append(f"{cid}: bad operator {cond.get('operator')}")
        if cond.get("effect") not in EFFECTS:
            problems.append(f"{cid}: bad effect {cond.get('effect')}")
        if "value" not in cond:
            problems.append(f"{cid}: missing value")
        evidence = cond.get("evidence", {})
        if not (isinstance(evidence.get("page"), int) and evidence["page"] >= 1 and evidence.get("clause")):
            problems.append(f"{cid}: evidence needs page >= 1 and clause")
    return problems


def load_rules(scheme_id: str, rules_dir: Path = RULES_DIR) -> dict:
    doc = json.loads((rules_dir / f"{scheme_id}.json").read_text(encoding="utf-8"))
    problems = validate_rules(doc)
    if problems:
        raise ValueError(f"invalid rules for {scheme_id}: {problems}")
    return doc
