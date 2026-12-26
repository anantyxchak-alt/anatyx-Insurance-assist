"""Deterministic Policy Wording Clause Parser & Tagger.

Splits uploaded policy wording PDF text into structured clauses with page
numbers, category, tag/rule_type (`cap`, `exclusion`, `copay`, `sub_limit`,
`waiting_period`, `pre_existing`, `package_rate`, `proportionate`,
`fixed_exempt`, `covered`, `needs_checking`), and keywords so the user can
review and confirm every clause before running the rules engine.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any


CLAUSE_HEADER_RE = re.compile(
    r"^(?:(?:Clause|Section|Exclusion|Condition|Benefit|Part|Article)\s+)?"
    r"((?:CL|EX|SEC)?[- ]?\d{1,2}(?:\.\d{1,2}){1,3})"
    r"[\s:.\-]+(.{3,110})$",
    re.IGNORECASE,
)

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "not", "but", "into", "per", "day", "days", "rs", "inr",
    "under", "shall", "may", "any", "all", "will", "its", "their", "such",
    "policy", "insured", "person", "company", "covered", "expenses", "clause",
}


def _extract_keywords(title: str, text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", f"{title} {text}".lower())
    counts = Counter(t for t in tokens if len(t) > 2 and t not in STOPWORDS)
    return [tok for tok, _ in counts.most_common(12)]


def _has_term(hay: str, terms: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(term)}\b", hay) for term in terms)


def _classify_clause(code: str, title: str, text: str) -> tuple[str, str]:
    title_l = title.lower()
    hay = f"{code} {title} {text}".lower()

    def _match(haystack: str) -> tuple[str, str] | None:
        if _has_term(haystack, ("exempt from proportionate", "exemptions", "fixed-mrp", "fixed mrp", "items exempt")):
            return "implant", "fixed_exempt"
        if _has_term(haystack, ("pre-existing", "pre existing", "ped")):
            return "pre_existing", "pre_existing"
        if _has_term(haystack, ("waiting period", "waiting periods", "initial waiting")):
            return "waiting_period", "waiting_period"
        if _has_term(haystack, ("package rate", "package rates", "agreed package")):
            return "package_rate", "package_rate"
        if _has_term(haystack, ("sub-limit", "sublimit", "sub limit", "cataract", "knee replacement", "disease-wise", "disease wise")):
            if not _has_term(haystack, ("robotic", "modern treatment", "modern treatments", "optional rider")):
                return "sub_limit", "sub_limit"
        if _has_term(haystack, ("proportionate deduction", "associated medical expenses", "room-category differential", "room category differential")):
            return "proportionate_deduction", "proportionate"
        if _has_term(haystack, ("cardiac stent", "intraocular lens", "implant", "implants", "prosthesis", "prostheses")):
            return "implant", "fixed_exempt"
        if _has_term(haystack, ("robotic", "modern treatment", "modern treatments", "optional rider", "sub-limit annexure", "gene expression", "immunotherapy")):
            return "modern_treatment", "needs_checking"
        if _has_term(haystack, ("consumable", "consumables", "non-payable", "non payable", "disposable", "disposables", "ppe", "gloves", "syringes", "gauze")):
            return "consumables", "exclusion"
        if _has_term(haystack, ("intensive care", "icu", "iccu")):
            return "icu", "icu_cap"
        if _has_term(haystack, ("room rent", "boarding", "daily room limit", "room tariff")):
            return "room_rent", "room_cap"
        if _has_term(haystack, ("co-pay", "copay", "co-payment", "copayment")):
            return "copay", "copay"
        if _has_term(haystack, ("deductible", "deductibles")):
            return "deductible", "deductible"
        if _has_term(haystack, ("sum insured", "aggregate limit")):
            return "sum_insured", "sum_insured"
        if _has_term(haystack, ("surgeon", "anaesthetist", "anesthetist", "medical practitioner", "consultant", "operation theatre")):
            return "professional_fee", "covered"
        if _has_term(haystack, ("medicine", "medicines", "pharmacy", "diagnostic", "diagnostics", "pathology", "imaging", "blood test", "nursing")):
            return "medicines_diagnostics", "covered"
        if _has_term(haystack, ("exclusion", "excluded", "not payable")):
            return "unknown", "exclusion"
        return None

    # Prefer clause title first so cross-references in body text don't override the clause's own topic
    return _match(title_l) or _match(hay) or ("general", "covered")


def _human_tag(rule_type: str) -> str:
    tag_map = {
        "room_cap": "cap",
        "icu_cap": "cap",
        "exclusion": "exclusion",
        "copay": "co-pay",
        "deductible": "deductible",
        "sub_limit": "sub-limit",
        "waiting_period": "waiting_period",
        "pre_existing": "pre_existing",
        "package_rate": "package_rate",
        "proportionate": "proportionate",
        "fixed_exempt": "exempt",
        "needs_checking": "needs_checking",
        "sum_insured": "cap",
        "covered": "covered",
    }
    return tag_map.get(rule_type, "other")


def parse_policy_wording_into_clauses(pages_text: list[str]) -> list[dict[str, Any]]:
    """Extract structured, tagged policy clauses from page-indexed PDF text."""
    clauses: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    def _flush() -> None:
        nonlocal current
        if not current:
            return
        body = re.sub(r"\s+", " ", " ".join(current["lines"])).strip()
        if len(body) >= 20:
            category, rule_type = _classify_clause(current["clause_code"], current["title"], body)
            clauses.append({
                "clause_code": current["clause_code"],
                "title": current["title"],
                "category": category,
                "rule_type": rule_type,
                "tag": _human_tag(rule_type),
                "page_number": current["page_number"],
                "text": body,
                "keywords": _extract_keywords(current["title"], body),
                "confirmed_by_user": False,
            })
        current = None

    for page_idx, page_text in enumerate(pages_text, start=1):
        for raw_line in page_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            m = CLAUSE_HEADER_RE.match(line)
            if m:
                _flush()
                raw_code = m.group(1).upper().replace(" ", "-")
                if not raw_code.startswith(("CL-", "EX-", "SEC-")):
                    clause_code = f"CL-{raw_code}"
                else:
                    clause_code = raw_code
                title = m.group(2).strip(" -:\t")
                current = {
                    "clause_code": clause_code,
                    "title": title,
                    "page_number": page_idx,
                    "lines": [],
                }
            elif current is not None:
                current["lines"].append(line)

    _flush()

    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for c in clauses:
        code = c["clause_code"]
        if code in seen:
            suffix = 2
            while f"{code}-{suffix}" in seen:
                suffix += 1
            c = {**c, "clause_code": f"{code}-{suffix}"}
        seen.add(c["clause_code"])
        unique.append(c)

    return unique
