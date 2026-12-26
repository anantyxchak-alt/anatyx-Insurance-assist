"""Local PII Masking Middleware (Indian Healthcare & Identity Patterns).

Redacts personal identifiers *before* any document text is sent to Gemini API.
Maintains a local, session-scoped replacement map so the draft letter can
re-insert the user's own details locally without ever exposing them to an LLM.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


# Compiled Indian PII patterns
PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("AADHAAR", re.compile(r"\b[2-9]\d{3}[\s-]?\d{4}[\s-]?\d{4}\b")),
    ("PAN", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")),
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("PHONE", re.compile(r"(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b")),
    ("POLICY_NO", re.compile(r"\b(?:DEMO-)?POL-[A-Z0-9-]{4,24}\b", re.IGNORECASE)),
    ("UHID", re.compile(r"\bUHID-[A-Z0-9-]{4,24}\b", re.IGNORECASE)),
    (
        "PATIENT_NAME",
        re.compile(r"(?<=Patient Name:\s)[A-Za-z][A-Za-z .]{1,40}(?=\s{2,}|\||$|\n)"),
    ),
    (
        "POLICYHOLDER_NAME",
        re.compile(r"(?<=Policyholder Name:\s)[A-Za-z][A-Za-z .]{1,40}(?=\s*\(|\s{2,}|\||$|\n)"),
    ),
    (
        "DOB",
        re.compile(r"\b(?:DOB|Date of Birth)\s*[:\-]?\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", re.IGNORECASE),
    ),
]


@dataclass
class RedactionResult:
    masked_text: str
    token_map: dict[str, str] = field(default_factory=dict)
    counts_by_type: dict[str, int] = field(default_factory=dict)

    @property
    def total_redactions(self) -> int:
        return sum(self.counts_by_type.values())


def mask_pii(text: str, extra_names: list[str] | None = None) -> RedactionResult:
    """Mask PII locally and return masked text + reversible token map."""
    masked = text
    token_map: dict[str, str] = {}
    counts: dict[str, int] = {}
    value_to_token: dict[str, str] = {}

    def _replace(label: str, raw_val: str) -> str:
        clean = raw_val.strip()
        if clean in value_to_token:
            return value_to_token[clean]
        idx = counts.get(label, 0) + 1
        counts[label] = idx
        token = f"[{label}_{idx}]"
        value_to_token[clean] = token
        token_map[token] = clean
        return token

    # Explicit known names first (longest first to avoid partial hits)
    if extra_names:
        for name in sorted({n.strip() for n in extra_names if n and len(n.strip()) >= 3}, key=len, reverse=True):
            pattern = re.compile(re.escape(name), re.IGNORECASE)
            if pattern.search(masked):
                masked = pattern.sub(lambda m: _replace("NAME", m.group(0)), masked)

    for label, pattern in PATTERNS:
        masked = pattern.sub(lambda m, lbl=label: _replace(lbl, m.group(0)), masked)

    return RedactionResult(
        masked_text=masked,
        token_map=token_map,
        counts_by_type=counts,
    )


def restore_pii(masked_text: str, token_map: dict[str, str]) -> str:
    """Restore local tokens into a user-reviewed draft letter (never sent to LLM)."""
    restored = masked_text
    for token, original in token_map.items():
        restored = restored.replace(token, original)
    return restored


def assert_no_raw_pii(text: str, forbidden_values: list[str]) -> bool:
    """Safety check used in middleware & tests: confirm zero raw PII leaks."""
    lowered = text.lower()
    for val in forbidden_values:
        if val and val.strip() and val.strip().lower() in lowered:
            return False
    return True
