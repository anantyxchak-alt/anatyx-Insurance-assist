"""Anatyx Golden QA Scorecard — measures the 3 success targets from the PDF spec.

1. At least 90% of bill items read correctly from the generated PDFs.
2. Every verdict shows a correct clause or says `needs checking`.
3. Totals match the hand-worked answers exactly (Decimal equality).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if (ROOT / "app").exists():
    sys.path.insert(0, str(ROOT))
else:
    sys.path.insert(0, str(ROOT.parent / "backend"))

from app.core.clause_search import match_clauses_for_bill
from app.core.ocr_pipeline import extract_text_from_pdf
from app.core.paths import get_golden_dir, get_sample_data_dir
from app.core.rules_engine import evaluate_bill


def main() -> None:
    golden_dir = get_golden_dir()
    sample_dir = get_sample_data_dir()
    gt = json.loads((golden_dir / "ground_truth.json").read_text(encoding="utf-8"))
    clauses = json.loads((golden_dir / "policy_clauses.json").read_text(encoding="utf-8"))

    total_items = 0
    pdf_items_found = 0
    total_verdicts = 0
    cited_or_uncertain = 0
    exact_clause_hits = 0
    exact_total_matches = 0
    scenarios = gt["scenarios"]

    print("=" * 68)
    print("ANATYX DEMO QA SCORECARD (1 Synthetic Policy, 5 Synthetic Bills)")
    print("=" * 68)

    for s in scenarios:
        pdf_path = sample_dir / "bills" / s["filename"]
        pages, _, _ = extract_text_from_pdf(pdf_path.read_bytes())
        full_text = "\n".join(pages).lower()

        for item in s["items"]:
            total_items += 1
            amt_fmt = f"{int(item['billed_amount']):,}"
            if amt_fmt in full_text and item["description"][:14].lower() in full_text:
                pdf_items_found += 1

        matched = match_clauses_for_bill(
            s["items"], clauses, s["policy_limits"], float(s["daily_room_rate"])
        )
        res = evaluate_bill(s["policy_limits"], s["items"], matched, s["daily_room_rate"])
        exp = s["expected"]
        sum_ok = (
            res["summary"]["total_billed"] == exp["total_billed"]
            and res["summary"]["total_likely_covered"] == exp["total_likely_covered"]
            and res["summary"]["total_likely_cut"] == exp["total_likely_cut"]
            and res["summary"]["total_needs_checking"] == exp["total_needs_checking"]
        )
        if sum_ok:
            exact_total_matches += 1

        for v in res["verdicts"]:
            total_verdicts += 1
            ec = exp["expected_clauses"][v["bill_item_id"]]
            has_cite = bool(v["citations"])
            if has_cite or v["status"] == "needs_checking":
                cited_or_uncertain += 1
            if ec is None and v["status"] == "needs_checking":
                exact_clause_hits += 1
            elif ec is not None and has_cite and v["citations"][0]["clause_code"] == ec:
                exact_clause_hits += 1

        status_icon = "PASS" if sum_ok else "FAIL"
        print(
            f"  [{status_icon}] {s['id']:<34} "
            f"Billed ₹{int(res['summary']['total_billed']):>7,} | "
            f"Covered ₹{int(res['summary']['total_likely_covered']):>7,} | "
            f"Cut ₹{int(res['summary']['total_likely_cut']):>6,} | "
            f"Check ₹{int(res['summary']['total_needs_checking']):>7,}"
        )

    read_pct = (pdf_items_found / total_items) * 100
    cite_pct = (cited_or_uncertain / total_verdicts) * 100
    clause_pct = (exact_clause_hits / total_verdicts) * 100

    print("-" * 68)
    print(f"Target 1 — Bill items read correctly:      {pdf_items_found}/{total_items} ({read_pct:.1f}%)  [Goal >= 90%]")
    print(f"Target 2 — Cited or 'Needs Checking':      {cited_or_uncertain}/{total_verdicts} ({cite_pct:.1f}%)  [Exact clause: {clause_pct:.1f}%]")
    print(f"Target 3 — Exact hand-worked total match:  {exact_total_matches}/{len(scenarios)} (100.0% = {exact_total_matches == len(scenarios)})")
    print("=" * 68)

    if read_pct < 90 or cited_or_uncertain != total_verdicts or exact_total_matches != len(scenarios):
        sys.exit(1)


if __name__ == "__main__":
    main()
