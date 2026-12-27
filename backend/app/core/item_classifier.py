"""Deterministic Pre-Retrieval Line-Item Classifier.

CRITICAL RULE:
Ordered keyword rules run FIRST before any LLM category guess or RAG search.
Only unmatched items fall back to `unknown` (`needs_checking`) or LLM review.
"""

from __future__ import annotations

import re
from typing import Any


# Order matters: more specific rules run first.
# Tuple: (canonical_category, room_linked, compiled_pattern)
ORDERED_RULES: list[tuple[str, bool, re.Pattern[str]]] = [
    ("gst", False, re.compile(r"\bgst\b", re.I)),
    (
        "consumables",
        False,
        re.compile(
            r"glove|\bppe\b|syringe|cotton|gauze|(?:hygiene|admission)\s*kit|admission\s*file|registration|documentation",
            re.I,
        ),
    ),
    ("modern_treatment", False, re.compile(r"\brobotic\b", re.I)),
    ("implant", False, re.compile(r"stent|intraocular\s*lens|prosthes", re.I)),
    ("device", False, re.compile(r"catheter|guidewire|balloon", re.I)),
    ("icu", False, re.compile(r"\b(?:icu|iccu|ccu)\b|cardiac\s*care\s*unit|intensive\s*care", re.I)),
    (
        "room_rent",
        False,
        re.compile(
            r"room\s*rent|deluxe\s*(?:private\s*)?room|twin[- ]sharing\s*room|single\s*(?:private\s*)?room|standard\s*(?:private\s*)?room",
            re.I,
        ),
    ),
    (
        "professional_fee",
        True,
        re.compile(
            r"nursing|consultant|\brmo\b|cardiologist|surgeon|anaesthetist|anesthetist|cath\s*lab|\bot\b|operation\s*theatre",
            re.I,
        ),
    ),
    (
        "medicines_diagnostics",
        False,
        re.compile(
            r"pharmacy|laboratory|\becg\b|echocardio|blood\s*panel|diagnostic|medicine|iv\s*fluid|imaging",
            re.I,
        ),
    ),
]

EXCLUSION_TERM_RE = ORDERED_RULES[1][2]
ADMIN_EXCLUSION_RE = re.compile(r"registration|documentation|admission\s*file|admission\s*kit", re.I)
EXPLICIT_MODERN_RE = re.compile(
    r"\brobotic\b|cyberknife|immunotherapy|stem\s*cell|modern\s*treatment",
    re.I,
)


def classify_item_description(description: str) -> tuple[str, bool]:
    """Return `(category, room_linked)` using ordered deterministic rules."""
    text = description or ""
    for category, room_linked, pattern in ORDERED_RULES:
        if pattern.search(text):
            return category, room_linked
    return "unknown", False


def is_exclusion_term(description: str) -> bool:
    return bool(EXCLUSION_TERM_RE.search(description or ""))


def is_admin_exclusion_term(description: str) -> bool:
    return bool(ADMIN_EXCLUSION_RE.search(description or ""))


def is_explicit_modern_trigger(description: str) -> bool:
    return bool(EXPLICIT_MODERN_RE.search(description or ""))


def apply_deterministic_rules(item: dict[str, Any]) -> dict[str, Any]:
    """Override/set item `category` and `room_linked` when a deterministic rule matches."""
    desc = str(item.get("description", ""))
    cat, room_linked = classify_item_description(desc)
    updated = dict(item)
    if cat != "unknown":
        updated["category"] = cat
        updated["room_linked"] = room_linked
    else:
        updated.setdefault("category", "unknown")
        updated.setdefault("room_linked", False)
    return updated
