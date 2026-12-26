"""Settlement / Deduction Sheet Comparator.

Compares an insurer or TPA's actual deduction sheet (CSV or structured JSON)
against Anatyx's policy-backed deterministic verdict for each line item, and
flags over-deductions, under-deductions, and unmatched lines.
"""

from __future__ import annotations

import csv
import io
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any


TWO_PLACES = Decimal("0.01")
TOLERANCE = Decimal("1.00")


def _d(val: Any) -> Decimal:
    clean = re.sub(r"[₹,\s]", "", str(val or "0"))
    try:
        dec = Decimal(clean)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid deduction amount: {val!r}") from exc
    if not dec.is_finite() or dec < 0:
        raise ValueError(f"Amount must be finite and non-negative: {val!r}")
    return dec.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _fmt(val: Decimal) -> str:
    if val == val.to_integral_value():
        return str(int(val))
    return format(val, "f")


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2}


def parse_deduction_csv(csv_text: str) -> list[dict[str, Any]]:
    """Parse an insurer deduction sheet CSV (`description,billed,deducted,approved,reason`)."""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        raise ValueError("CSV deduction sheet has no header row.")

    rows: list[dict[str, Any]] = []
    for raw in reader:
        norm = {k.strip().lower(): (v or "").strip() for k, v in raw.items() if k}
        desc = (
            norm.get("description")
            or norm.get("item")
            or norm.get("particulars")
            or norm.get("line_item")
            or ""
        )
        if not desc:
            continue
        billed = _d(norm.get("billed") or norm.get("billed_amount") or norm.get("claimed") or "0")
        deducted_raw = norm.get("deducted") or norm.get("deduction") or norm.get("cut") or ""
        approved_raw = norm.get("approved") or norm.get("paid") or norm.get("admissible") or ""
        if deducted_raw != "":
            deducted = _d(deducted_raw)
        elif approved_raw != "" and billed >= _d(approved_raw):
            deducted = billed - _d(approved_raw)
        else:
            deducted = Decimal("0")
        rows.append(
            {
                "description": desc,
                "billed_amount": _fmt(billed),
                "insurer_deducted": _fmt(deducted),
                "insurer_reason": norm.get("reason") or norm.get("remarks") or "",
            }
        )
    if not rows:
        raise ValueError("No deduction rows found in the CSV file.")
    return rows


def compare_settlement(
    evaluation: dict[str, Any],
    insurer_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare each insurer deduction line against policy-backed verdicts."""
    verdicts = evaluation.get("verdicts", [])
    comparisons: list[dict[str, Any]] = []
    total_insurer_deducted = Decimal("0")
    total_policy_expected_cut = Decimal("0")
    total_over_deducted = Decimal("0")

    for row in insurer_rows:
        desc = str(row.get("description", "")).strip()
        insurer_deducted = _d(row.get("insurer_deducted", "0"))
        insurer_billed = _d(row.get("billed_amount", "0"))
        insurer_reason = str(row.get("insurer_reason", "")).strip()
        total_insurer_deducted += insurer_deducted

        # Best token-overlap match against evaluation verdicts
        row_tokens = _tokens(desc)
        best_v = None
        best_score = 0.0
        for v in verdicts:
            v_tokens = _tokens(v.get("description", ""))
            if not row_tokens or not v_tokens:
                continue
            overlap = len(row_tokens & v_tokens) / max(len(row_tokens | v_tokens), 1)
            if desc.lower() in v.get("description", "").lower() or v.get("description", "").lower() in desc.lower():
                overlap = max(overlap, 0.85)
            if overlap > best_score:
                best_score = overlap
                best_v = v

        if best_v is None or best_score < 0.25:
            comparisons.append(
                {
                    "description": desc,
                    "insurer_billed": _fmt(insurer_billed),
                    "insurer_deducted": _fmt(insurer_deducted),
                    "insurer_reason": insurer_reason,
                    "matched_item": None,
                    "expected_policy_cut": None,
                    "discrepancy": None,
                    "clause_code": None,
                    "flag": "unmatched",
                    "explanation": "Could not match this deduction line to any bill item — review manually.",
                }
            )
            continue

        if best_v.get("status") == "needs_checking":
            comparisons.append(
                {
                    "description": desc,
                    "insurer_billed": _fmt(insurer_billed),
                    "insurer_deducted": _fmt(insurer_deducted),
                    "insurer_reason": insurer_reason,
                    "matched_item": best_v["description"],
                    "expected_policy_cut": None,
                    "discrepancy": None,
                    "clause_code": best_v["citations"][0]["clause_code"] if best_v.get("citations") else None,
                    "flag": "needs_checking",
                    "explanation": "Policy verdict for this item is uncertain (missing rider/clause). Verify manually.",
                }
            )
            continue

        expected_cut = _d(best_v.get("cut_amount", "0"))
        total_policy_expected_cut += expected_cut
        diff = (insurer_deducted - expected_cut).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        clause_code = best_v["citations"][0]["clause_code"] if best_v.get("citations") else None

        if diff > TOLERANCE:
            flag = "over_deducted"
            total_over_deducted += diff
            explanation = (
                f"Insurer deducted ₹{_fmt(insurer_deducted)}, which is ₹{_fmt(diff)} more than "
                f"our policy estimate (₹{_fmt(expected_cut)}) under {clause_code or 'policy terms'}. "
                f"Consider challenging this line in an appeal."
            )
        elif diff < -TOLERANCE:
            flag = "under_deducted"
            explanation = (
                f"Insurer deducted ₹{_fmt(insurer_deducted)}, which is ₹{_fmt(abs(diff))} less than "
                f"estimated (₹{_fmt(expected_cut)})."
            )
        else:
            flag = "aligned"
            explanation = (
                f"Insurer deduction (₹{_fmt(insurer_deducted)}) matches our policy estimate "
                f"(₹{_fmt(expected_cut)}) under {clause_code or 'policy terms'}."
            )

        comparisons.append(
            {
                "description": desc,
                "insurer_billed": _fmt(insurer_billed),
                "insurer_deducted": _fmt(insurer_deducted),
                "insurer_reason": insurer_reason,
                "matched_item": best_v["description"],
                "expected_policy_cut": _fmt(expected_cut),
                "discrepancy": _fmt(diff),
                "clause_code": clause_code,
                "flag": flag,
                "explanation": explanation,
            }
        )

    return {
        "comparisons": comparisons,
        "summary": {
            "total_lines": len(comparisons),
            "over_deducted_count": sum(1 for c in comparisons if c["flag"] == "over_deducted"),
            "aligned_count": sum(1 for c in comparisons if c["flag"] == "aligned"),
            "unmatched_count": sum(1 for c in comparisons if c["flag"] in ("unmatched", "needs_checking")),
            "total_insurer_deducted": _fmt(total_insurer_deducted),
            "total_policy_expected_cut": _fmt(total_policy_expected_cut),
            "potential_dispute_amount": _fmt(total_over_deducted),
        },
    }
