"""Deterministic Query & Appeal Letter Generator.

Drafts formal billing clarification queries and claim deduction appeals with
EXACT verified rupee figures and policy clause citations. Users always review
and edit before sending — Anatyx never auto-sends letters.
"""

from __future__ import annotations

from datetime import date
from typing import Any


def _inr(val: str | int | float) -> str:
    n = float(val)
    if n.is_integer():
        return f"₹{int(n):,}"
    return f"₹{n:,.2f}"


def generate_letter(
    case_meta: dict[str, Any],
    policy_limits: dict[str, Any],
    evaluation: dict[str, Any],
    letter_type: str = "query",
) -> dict[str, Any]:
    """Generate a ready-to-review query or appeal letter in Markdown."""
    today_str = date.today().strftime("%d %B %Y")
    patient_name = case_meta.get("patient_name", "[Patient Name]")
    hospital_name = case_meta.get("hospital_name", "[Hospital Name]")
    policy_number = policy_limits.get("policy_number", "[Policy Number]")
    insurer_name = policy_limits.get("insurer_name", "[Insurer / TPA Name]")
    uhid = case_meta.get("uhid", "[UHID / Claim ID]")
    summary = evaluation["summary"]

    disputed = [
        v for v in evaluation["verdicts"] if v["status"] in ("likely_not_covered", "needs_checking")
    ]

    if letter_type == "appeal":
        subject = f"Request for Reconsideration of Claim Deductions — Policy {policy_number}"
        recipient = f"To,\nThe Grievance Redressal Officer / Claims Review Team,\n{insurer_name}"
        opening = (
            f"I am writing to request a written review and item-wise justification for the "
            f"estimated deductions on hospitalisation bill (UHID: {uhid}) at {hospital_name} "
            f"under Policy No. {policy_number}."
        )
    else:
        subject = f"Clarification Query on Bill Coverage & Deductions — Policy {policy_number}"
        recipient = f"To,\nThe Claims Helpdesk / TPA Coordinator,\n{insurer_name}\n(Copy: Billing Desk, {hospital_name})"
        opening = (
            f"I would like to confirm the expected admissible amount and item-wise basis for "
            f"any deductions on the itemised bill (UHID: {uhid}) at {hospital_name} "
            f"under Policy No. {policy_number}."
        )

    rows = []
    for v in disputed:
        cite = (
            f"{v['citations'][0]['clause_code']} (p.{v['citations'][0]['page_number']})"
            if v.get("citations")
            else "No conclusive clause"
        )
        amt = (
            f"Cut: {_inr(v['cut_amount'])}"
            if v["status"] == "likely_not_covered"
            else f"Needs Check: {_inr(v['needs_checking_amount'])}"
        )
        rows.append(f"- **{v['description']}** — Billed: {_inr(v['billed_amount'])} | {amt} | Ref: {cite}\n  _{v['reason_plain']}_")

    items_block = "\n".join(rows) if rows else "- No major disputed or uncertain items were flagged in this review."

    adjustments_block = ""
    if evaluation.get("claim_adjustments"):
        adj_lines = [
            f"- {adj['label']} ({adj['clause_code']}): {_inr(adj['amount'])} — {adj['note']}"
            for adj in evaluation["claim_adjustments"]
        ]
        adjustments_block = "\n\n### Claim-Level Adjustments Noted\n" + "\n".join(adj_lines)

    checklist = [
        "Copy of Policy Schedule and relevant rider annexures (if any)",
        "Final itemised hospital bill with unit rates and room-day breakup",
        "Discharge summary and surgeon / operation theatre notes",
        "Insurer/TPA settlement or deduction sheet (for final appeals)",
        "Fixed-MRP invoices for implants/stents (if exempt from proportionate deduction)",
    ]

    content_md = f"""**Date:** {today_str}

{recipient}

**Subject:** {subject}

Dear Sir/Madam,

{opening}

### Summary of Estimate Reviewed
- **Total Billed:** {_inr(summary['total_billed'])}
- **Likely Covered (Estimate):** {_inr(summary['total_likely_covered'])}
- **Likely Cut (Estimate):** {_inr(summary['total_likely_cut'])}
- **Needs Checking (Uncertain):** {_inr(summary['total_needs_checking'])}

### Items Requiring Clarification / Review
{items_block}{adjustments_block}

### Specific Request
Please provide a written, item-wise response citing:
1. The exact policy clause and page number supporting each deduction.
2. Whether fixed-MRP items (such as implants, stents, or pharmacy drugs) were kept exempt from any proportionate deduction.
3. Confirmation of whether any optional rider or annexure changes the coverage of items marked "Needs Checking."

### Supporting Documents Attached / Ready
""" + "\n".join(f"- [ ] {c}" for c in checklist) + f"""

Thank you for your prompt assistance. I look forward to your written clarification.

Sincerely,  
**{patient_name}**  
Policy No.: {policy_number}  
Contact: [Insert Phone / Email Before Sending]

---
*Draft prepared with Anatyx for user review. Figures are estimates based on user-confirmed inputs — not a claim decision, legal advice, or medical advice. Please review and edit carefully before sending.*
"""

    return {
        "letter_type": letter_type,
        "subject": subject,
        "content_md": content_md,
        "supporting_checklist": checklist,
        "disputed_item_count": len(disputed),
    }
