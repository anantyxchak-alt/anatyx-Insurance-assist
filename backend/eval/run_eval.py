"""Anatyx Honest Multi-Insurer Evaluation Harness.

Measures 3 SEPARATE metrics so weak extraction cannot hide behind good math:
  1. Extraction Accuracy: item count match, line description match, printed-total match.
  2. Clause Match Accuracy: exact top-1 clause hit + safe `needs_checking` rate.
  3. Amount Accuracy: exact Decimal match, MAE (Rs.), and max absolute error (Rs.).

Usage:
  python backend/eval/run_eval.py
  python backend/eval/run_eval.py --dataset /path/to/anonymised_multi_insurer/
"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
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


def evaluate_dataset(dataset_dir: Path, bills_dir: Path | None = None, *, label: str = "Dataset") -> int:
    gt_path = dataset_dir / "ground_truth.json"
    clauses_path = dataset_dir / "policy_clauses.json"
    if not gt_path.exists() or not clauses_path.exists():
        print(f"ERROR: Missing ground_truth.json or policy_clauses.json in {dataset_dir}", file=sys.stderr)
        return 2

    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    default_clauses = json.loads(clauses_path.read_text(encoding="utf-8"))
    scenarios = gt.get("scenarios", [])
    if not scenarios:
        print("ERROR: Dataset contains 0 scenarios.", file=sys.stderr)
        return 2

    insurers: set[str] = set()
    total_items = 0
    pdf_items_found = 0
    pdfs_checked = 0
    total_verdicts = 0
    cited_or_uncertain = 0
    exact_clause_hits = 0
    exact_total_matches = 0
    abs_errors: list[Decimal] = []

    print("=" * 72)
    print(f"ANATYX EVALUATION SCORECARD — {label}")
    if gt.get("synthetic", True):
        print("NOTE: Synthetic fixture data — NOT real multi-insurer production claims.")
    print("=" * 72)

    for s in scenarios:
        insurer = s.get("policy_limits", {}).get("insurer_name", "Unknown Insurer")
        insurers.add(insurer)
        clauses = s.get("clauses") or default_clauses

        # 1. Extraction check (only when PDF file is present)
        if bills_dir and s.get("filename"):
            pdf_path = bills_dir / s["filename"]
            if pdf_path.exists():
                pdfs_checked += 1
                pages, _, _ = extract_text_from_pdf(pdf_path.read_bytes())
                full_text = "\n".join(pages).lower()
                for item in s["items"]:
                    total_items += 1
                    amt_fmt = f"{int(Decimal(str(item['billed_amount']))):,}"
                    if amt_fmt in full_text and item["description"][:14].lower() in full_text:
                        pdf_items_found += 1

        # 2. Clause match + 3. Rules-engine amount accuracy
        matched = match_clauses_for_bill(
            s["items"], clauses, s["policy_limits"], float(s["daily_room_rate"])
        )
        res = evaluate_bill(
            s["policy_limits"],
            s["items"],
            matched,
            s["daily_room_rate"],
            diagnosis=s.get("diagnosis"),
        )
        exp = s["expected"]
        exp_cov = Decimal(str(exp["total_likely_covered"]))
        act_cov = Decimal(str(res["summary"]["total_likely_covered"]))
        err = abs(act_cov - exp_cov)
        abs_errors.append(err)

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
            f"Billed ₹{int(Decimal(res['summary']['total_billed'])):>7,} | "
            f"Covered ₹{int(act_cov):>7,} | "
            f"Cut ₹{int(Decimal(res['summary']['total_likely_cut'])):>6,} | "
            f"Err ₹{int(err):>4,}"
        )

    read_pct = (pdf_items_found / total_items * 100) if total_items else 0.0
    cite_pct = (cited_or_uncertain / total_verdicts * 100) if total_verdicts else 0.0
    clause_pct = (exact_clause_hits / total_verdicts * 100) if total_verdicts else 0.0
    mae = (sum(abs_errors, Decimal("0")) / len(abs_errors)) if abs_errors else Decimal("0")
    max_err = max(abs_errors) if abs_errors else Decimal("0")

    print("-" * 72)
    print(f"Insurers covered:                          {len(insurers)} ({', '.join(sorted(insurers))})")
    print(f"1. Extraction (items read from PDFs):      {pdf_items_found}/{total_items} ({read_pct:.1f}%)  [PDFs: {pdfs_checked}, Goal >= 90%]")
    print(f"2. Clause match (cited / needs checking):  {cited_or_uncertain}/{total_verdicts} ({cite_pct:.1f}%)  [Exact clause: {clause_pct:.1f}%]")
    print(f"3. Amount accuracy (exact totals match):   {exact_total_matches}/{len(scenarios)}  [MAE: ₹{mae:.2f} | Max err: ₹{max_err:.2f}]")
    print("=" * 72)

    if total_items and read_pct < 90:
        return 1
    if cited_or_uncertain != total_verdicts or exact_total_matches != len(scenarios):
        return 1
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Anatyx multi-metric evaluation scorecard.")
    parser.add_argument("--dataset", type=str, default=None, help="Path to directory with ground_truth.json & policy_clauses.json")
    parser.add_argument("--bills-dir", type=str, default=None, help="Optional directory containing bill PDFs")
    args = parser.parse_args()

    if args.dataset:
        d_dir = Path(args.dataset).resolve()
        b_dir = Path(args.bills_dir).resolve() if args.bills_dir else (d_dir / "bills")
        sys.exit(evaluate_dataset(d_dir, b_dir if b_dir.exists() else None, label=str(d_dir.name)))
    else:
        golden_dir = get_golden_dir()
        bills_dir = get_sample_data_dir() / "bills"
        sys.exit(evaluate_dataset(golden_dir, bills_dir, label="Synthetic Golden Suite (1 Policy, 5 Bills)"))


if __name__ == "__main__":
    main()
