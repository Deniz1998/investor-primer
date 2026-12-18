"""Strict wire contracts plus local validation; no dependency required."""
import re
from decimal import Decimal, InvalidOperation


def obj(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


TEXT = {"type": "string"}
BOOL = {"type": "boolean"}
IDS = {"type": "array", "items": {"type": "integer"}}
STRINGS = {"type": "array", "items": TEXT}


CLAIM = obj({
    "statement": TEXT, "quote": TEXT, "metric": TEXT, "value": TEXT, "unit": TEXT,
    "period": TEXT, "scope": TEXT, "published_at": TEXT,
    "kind": {"type": "string", "enum": ["fact", "opinion"]},
    "authority": {"type": "string", "enum": ["primary", "expert", "secondary", "unknown"]},
    "direct": BOOL, "incentives": TEXT, "trust_reason": TEXT,
    "impact": {"type": "string", "enum": ["high", "medium", "low"]},
    "durable": BOOL, "question_relevant": BOOL, "relevance_reason": TEXT,
})
EXTRACTION = obj({"claims": {"type": "array", "items": CLAIM}})
SECTION = obj({"heading": TEXT, "assessment": TEXT, "supporting": IDS,
               "opposing": IDS, "unknowns": STRINGS, "watch": STRINGS})
PRIMER = obj({"company": TEXT, "identity": TEXT, "overview": TEXT, "overview_claims": IDS,
              "sections": {"type": "array", "items": SECTION}, "coverage_gaps": STRINGS})
REVIEW = obj({"approved": BOOL, "issues": STRINGS})


def validate_schema(value, schema, path="root"):
    kind = schema["type"]
    expected = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool}[kind]
    if type(value) is not expected:
        raise ValueError(path + ": expected " + kind)
    if "enum" in schema and value not in schema["enum"]:
        raise ValueError(path + ": invalid enum")
    if kind == "object":
        if set(value) != set(schema["properties"]):
            raise ValueError(path + ": missing or unexpected fields")
        for key, child in schema["properties"].items():
            validate_schema(value[key], child, path + "." + key)
    if kind == "array":
        for index, item in enumerate(value):
            validate_schema(item, schema["items"], path + "[" + str(index) + "]")


def normalize(text):
    return " ".join(text.split())


def numbers(text):
    return set(re.findall(r"(?<![\w.])-?\d+(?:,\d{3})*(?:\.\d+)?", text.replace("−", "-")))


def validate_claim(claim, document):
    validate_schema(claim, CLAIM)
    quote = normalize(claim["quote"])
    if len(quote) < 20 or quote not in normalize(document):
        raise ValueError("Evidence passage is absent or too short")
    # No inferred conversions: store the number as it appears in the passage.
    quoted_numbers = {n.replace(",", "") for n in numbers(quote)}
    for field in ("value", "statement"):
        if any(n.replace(",", "") not in quoted_numbers for n in numbers(claim[field])):
            raise ValueError("Numeric claim is not supported by its passage")
    if not claim["statement"].strip() or not claim["metric"].strip():
        raise ValueError("Empty statement or metric")
    return claim


def trust(claim):
    """An inspectable tier, not a calibrated probability or truth score."""
    if claim.get("kind") == "opinion":
        return "interpretation"
    if claim.get("authority") == "primary" and claim.get("direct"):
        return "primary-evidence"
    if claim.get("authority") == "expert" and claim.get("direct"):
        return "expert-evidence"
    return "needs-corroboration"


def relevant(claim):
    return claim.get("impact") == "high" or (
        claim.get("impact") == "medium" and (claim.get("durable") or claim.get("question_relevant")))


def contradictions(claims):
    groups = {}
    for claim in claims:
        if claim.get("superseded") or not claim.get("value") or claim.get("kind") != "fact":
            continue
        # Missing scopes/periods must not silently become comparable.
        keys = [claim.get(k, "").strip().lower() for k in ("metric", "period", "unit", "scope")]
        if any(k in ("", "unknown", "not disclosed") for k in keys):
            continue
        groups.setdefault(tuple(keys), []).append(claim)
    result = []
    for key, group in groups.items():
        values = set()
        for claim in group:
            raw = claim["value"].replace(",", "").strip()
            try:
                values.add(str(Decimal(raw).normalize()))
            except InvalidOperation:
                values.add(raw.lower())
        if len(values) <= 1:
            continue
        primary = [c for c in group if trust(c) == "primary-evidence" and c.get("state", "available") == "available"]
        preferred = primary[0]["id"] if len(primary) == 1 else None
        result.append({"key": list(key), "claim_ids": [c["id"] for c in group], "preferred": preferred,
                       "reason": "One direct primary claim; competing claim retained, not proven false." if preferred else
                       "No unique available primary claim; unresolved. Do not average incompatible reports."})
    return result


def validate_primer(primer, claims, company):
    validate_schema(primer, PRIMER)
    if primer["company"].casefold() != company.casefold():
        raise ValueError("Company mismatch")
    by_id = {c["id"]: c for c in claims}
    blocks = [(primer["overview"], primer["overview_claims"])]
    if not primer["sections"]:
        raise ValueError("No research questions")
    for section in primer["sections"]:
        if set(section["supporting"]) & set(section["opposing"]):
            raise ValueError("Same claim cannot support and oppose an assessment")
        blocks.append((section["assessment"], section["supporting"] + section["opposing"]))
    for text, ids in blocks:
        if not ids or any(i not in by_id for i in ids):
            raise ValueError("Missing or invalid evidence references")
        if any(by_id[i].get("superseded") for i in ids):
            raise ValueError("Superseded evidence cannot support the current primer")
        if any(by_id[i].get('state') == 'quarantined' for i in ids):
            raise ValueError('Semantically rejected evidence cannot support the current primer')
        supported = set()
        for i in ids:
            supported.update(n.replace(",", "") for n in numbers(by_id[i]["quote"]))
        def citation_marker(match):
            references = [int(n.strip()) for n in match.group(1).split(",")]
            if any(reference not in ids for reference in references):
                raise ValueError("Inline citation is absent from the block's evidence references")
            return ""
        prose = re.sub(r"\[(\d+(?:\s*,\s*\d+)*)\]", citation_marker, text)
        unsupported = sorted(n for n in numbers(prose) if n.replace(",", "") not in supported)
        if unsupported:
            raise ValueError("Primer includes numbers absent from cited passages: " + ", ".join(unsupported))
    return primer