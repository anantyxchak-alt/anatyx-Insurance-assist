"""Local PII Masking Middleware (Indian Healthcare & Identity Patterns).

Redacts personal identifiers *before* any document text is sent to Gemini API.
Maintains a local, session-scoped replacement map so the draft letter can
re-insert the user's own details locally without ever exposing them to an LLM.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


# Patterns use either:
# - 0 capturing groups: entire match is replaced with [LABEL_N]
# - 2 capturing groups: (prefix)(secret_value) -> prefix + [LABEL_N]
# (Avoids Python re's fixed-width lookbehind limitation.)
PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ABHA", re.compile(r"\b\d{2}-\d{4}-\d{4}-\d{4}\b")),
    (
        "ABHA",
        re.compile(r"(?i)(\bABHA(?:\s*(?:ID|No|Number))?[\s:\-#]{1,3})(\d{14}\b)"),
    ),
    ("AADHAAR", re.compile(r"\b[2-9]\d{3}[\s-]?\d{4}[\s-]?\d{4}\b")),
    ("AADHAAR", re.compile(r"\b(?:X{4}|x{4}|\*{4})[\s-]?(?:X{4}|x{4}|\*{4})[\s-]?\d{4}\b")),
    ("PAN", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")),
    ("IFSC", re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")),
    (
        "PASSPORT",
        re.compile(r"(?i)(\bPassport(?:\s*(?:No|Number))?[\s:\-#]{1,3})([A-Z][0-9]{7}\b)"),
    ),
    (
        "UPI",
        re.compile(
            r"(?i)(\bUPI(?:\s*(?:ID|Handle))?[\s:\-]{1,3})([A-Za-z0-9._-]{2,}@[A-Za-z0-9]{2,}\b)"
        ),
    ),
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    (
        "PHONE",
        re.compile(r"(?<!\d)(?:\+91[\s.-]?|0)?[6-9]\d{4}[\s.-]?\d{5}(?!\d)"),
    ),
    (
        "PHONE",
        re.compile(r"(?<!\d)(?:\+91[\s.-]?)?0\d{2,4}[\s.-]\d{6,8}(?!\d)"),
    ),
    (
        "BANK_ACCOUNT",
        re.compile(
            r"(?i)(\b(?:Account|A/C|Acct)(?:\s*(?:No|Number|#))?[\s:\-]{1,3})(\d{9,18}\b)"
        ),
    ),
    ("POLICY_NO", re.compile(r"\b(?:DEMO-)?POL-[A-Z0-9-]{4,24}\b", re.IGNORECASE)),
    (
        "POLICY_NO",
        re.compile(
            r"(?i)(\bPolicy\s*(?:No|Number|#)\.?\s*[:\-]\s*)([A-Z0-9][A-Z0-9/\-]{4,28}\b)"
        ),
    ),
    ("UHID", re.compile(r"\b(?:UHID|MRN|TPA|IPD|CLM)-[A-Z0-9-]{4,24}\b", re.IGNORECASE)),
    (
        "UHID",
        re.compile(
            r"(?i)(\b(?:UHID|MRN|IP\s*No|IPD\s*No|Claim\s*No|TPA\s*ID|Member\s*ID)\.?\s*[:\-#]\s*)([A-Z0-9][A-Z0-9/\-]{3,28}\b)"
        ),
    ),
    (
        "EMPLOYEE_ID",
        re.compile(
            r"(?i)(\b(?:Employee|Emp)\s*(?:ID|No|Code)\.?\s*[:\-#]\s*)([A-Z0-9][A-Z0-9/\-]{2,20}\b)"
        ),
    ),
    (
        "PATIENT_NAME",
        re.compile(
            r"(?i)(\bPatient(?:\s*Name)?[\s:\-]{1,3})((?:(?:Mr|Mrs|Ms|Miss|Master|Baby)\.?\s+)?[^\W\d_][^\W\d_ .'\-]{0,50}(?:\s+[^\W\d_][^\W\d_ .'\-]{0,50}){0,3})(?=\s*(?:\||,|;|$|\n)|\s{2,})"
        ),
    ),
    (
        "POLICYHOLDER_NAME",
        re.compile(
            r"(?i)(\b(?:Policyholder|Proposer|Insured)(?:\s*Name)?[\s:\-]{1,3})((?:(?:Mr|Mrs|Ms|Miss)\.?\s+)?[^\W\d_][^\W\d_ .'\-]{0,50}(?:\s+[^\W\d_][^\W\d_ .'\-]{0,50}){0,3})(?=\s*(?:\(|\||,|;|$|\n)|\s{2,})"
        ),
    ),
    (
        "DOCTOR_NAME",
        re.compile(
            r"(?i)(\b(?:Treating\s+)?Dr\.?\s+)([^\W\d_][^\W\d_ .'\-]{1,45}(?:\s+[^\W\d_][^\W\d_ .'\-]{0,45}){0,3})(?=\s*(?:\(|\||,|;|$|\n)|\s{2,})"
        ),
    ),
    (
        "NOMINEE_NAME",
        re.compile(
            r"(?i)(\b(?:Nominee|Guardian|Attendant)(?:\s*Name)?[\s:\-]{1,3})((?:(?:Mr|Mrs|Ms|Miss)\.?\s+)?[^\W\d_][^\W\d_ .'\-]{0,50}(?:\s+[^\W\d_][^\W\d_ .'\-]{0,50}){0,3})(?=\s*(?:\(|\||,|;|$|\n)|\s{2,})"
        ),
    ),
    (
        "ADDRESS",
        re.compile(
            r"(?i)(\b(?:Residential\s+)?Address[\s:\-]{1,3})([^\n|]{8,140})(?=\||\n|$)"
        ),
    ),
    (
        "PINCODE",
        re.compile(
            r"(?i)(\b(?:PIN|Pincode|Postal\s*Code)[\s:\-]{1,3})([1-9]\d{5}\b)"
        ),
    ),
    (
        "DOB",
        re.compile(
            r"\b(?:DOB|Date of Birth)\s*[:\-]?\s*(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})\b",
            re.IGNORECASE,
        ),
    ),
]

# High-confidence residual checks verified before any text leaves the server
RESIDUAL_ID_CHECKS: list[tuple[str, re.Pattern[str]]] = [
    ("PAN", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")),
    ("AADHAAR", re.compile(r"\b[2-9]\d{3}[\s-]?\d{4}[\s-]?\d{4}\b")),
    ("ABHA", re.compile(r"\b\d{2}-\d{4}-\d{4}-\d{4}\b")),
    ("IFSC", re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")),
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("PHONE", re.compile(r"(?<!\d)(?:\+91[\s.-]?|0)?[6-9]\d{4}[\s.-]?\d{5}(?!\d)")),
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
        if not clean:
            return raw_val
        if clean.startswith("[") and clean.endswith("]"):
            return raw_val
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
        for name in sorted(
            {n.strip() for n in extra_names if n and len(n.strip()) >= 3},
            key=len,
            reverse=True,
        ):
            pattern = re.compile(re.escape(name), re.IGNORECASE)
            if pattern.search(masked):
                masked = pattern.sub(lambda m: _replace("NAME", m.group(0)), masked)

    for label, pattern in PATTERNS:
        if pattern.groups == 2:
            masked = pattern.sub(
                lambda m, lbl=label: f"{m.group(1)}{_replace(lbl, m.group(2))}",
                masked,
            )
        else:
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


def assert_no_raw_pii(text: str, forbidden_values: list[str] | None = None) -> bool:
    """Safety check used in middleware & tests: confirm zero raw PII leaks."""
    lowered = text.lower()
    if forbidden_values:
        for val in forbidden_values:
            if val and val.strip() and val.strip().lower() in lowered:
                return False
    for _, pattern in RESIDUAL_ID_CHECKS:
        if pattern.search(text):
            return False
    return True


def sanitize_for_llm(text: str, extra_names: list[str] | None = None) -> RedactionResult:
    """Mask PII and abort if any raw identifier survives before calling an LLM."""
    result = mask_pii(text, extra_names=extra_names)
    if not assert_no_raw_pii(result.masked_text, extra_names):
        raise ValueError("PII safety check failed: raw identifier remained after masking.")
    return result
