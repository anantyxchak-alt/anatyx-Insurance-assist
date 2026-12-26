"""Unit & golden dataset tests for Anatyx core modules (zero external deps)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.clause_search import match_clauses_for_bill
from app.core.letter_generator import generate_letter
from app.core.ocr_pipeline import check_scan_quality, extract_text_from_pdf
from app.core.pii_masker import assert_no_raw_pii, mask_pii, restore_pii
from app.core.rules_engine import evaluate_bill
from app.db.store import DemoStore


class TestAnatyxCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        golden_path = ROOT / "sample_data" / "golden" / "ground_truth.json"
        clauses_path = ROOT / "sample_data" / "golden" / "policy_clauses.json"
        cls.ground_truth = json.loads(golden_path.read_text(encoding="utf-8"))
        cls.clauses = json.loads(clauses_path.read_text(encoding="utf-8"))

    def test_all_five_golden_scenarios_match_hand_worked_totals(self) -> None:
        for scenario in self.ground_truth["scenarios"]:
            with self.subTest(scenario=scenario["id"]):
                matched = match_clauses_for_bill(
                    bill_items=scenario["items"],
                    clauses=self.clauses,
                    policy_limits=scenario["policy_limits"],
                    daily_room_rate=float(scenario["daily_room_rate"]),
                )
                result = evaluate_bill(
                    policy_limits=scenario["policy_limits"],
                    bill_items=scenario["items"],
                    matched_clauses=matched,
                    daily_room_rate=scenario["daily_room_rate"],
                )
                expected = scenario["expected"]
                summary = result["summary"]

                self.assertEqual(summary["total_billed"], expected["total_billed"])
                self.assertEqual(summary["total_likely_covered"], expected["total_likely_covered"])
                self.assertEqual(summary["total_likely_cut"], expected["total_likely_cut"])
                self.assertEqual(summary["total_needs_checking"], expected["total_needs_checking"])
                self.assertEqual(summary["deductible_applied"], expected["deductible_applied"])
                self.assertEqual(summary["copay_applied"], expected["copay_applied"])

                for verdict in result["verdicts"]:
                    item_id = verdict["bill_item_id"]
                    self.assertEqual(verdict["status"], expected["statuses"][item_id])
                    exp_clause = expected["expected_clauses"][item_id]
                    if exp_clause is None:
                        self.assertEqual(verdict["status"], "needs_checking")
                    else:
                        self.assertTrue(verdict["citations"], f"Missing citation for {item_id}")
                        self.assertEqual(verdict["citations"][0]["clause_code"], exp_clause)

    def test_pii_masking_blocks_all_indian_identifiers(self) -> None:
        sample = (
            "Patient Name: Rahul Sharma | Policyholder Name: Rahul Sharma | "
            "Phone: +91 98765 43210 | PAN: ABCDE1234F | Aadhaar: 2345 6789 0123 | "
            "Email: rahul.sharma@example.com | UHID: UHID-2026-88412 | "
            "Policy No: DEMO-POL-2026-004192 | DOB: 12/05/1990"
        )
        res = mask_pii(sample, extra_names=["Rahul Sharma"])
        forbidden = [
            "Rahul Sharma",
            "98765 43210",
            "ABCDE1234F",
            "2345 6789 0123",
            "rahul.sharma@example.com",
            "UHID-2026-88412",
            "DEMO-POL-2026-004192",
            "12/05/1990",
        ]
        self.assertTrue(assert_no_raw_pii(res.masked_text, forbidden))
        self.assertGreaterEqual(res.total_redactions, 7)

        restored = restore_pii(res.masked_text, res.token_map)
        self.assertIn("Rahul Sharma", restored)
        self.assertIn("ABCDE1234F", restored)

    def test_unreadable_scan_quality_gate_rejects_blank_pdf(self) -> None:
        gate = check_scan_quality(0.20, ["  "])
        self.assertFalse(gate["readable"])
        self.assertIn("clearer", gate["message"].lower())

    def test_generated_sample_pdfs_are_readable(self) -> None:
        pdf_path = ROOT / "sample_data" / "bills" / "bill_01_worked_example.pdf"
        pages, quality, engine = extract_text_from_pdf(pdf_path.read_bytes())
        gate = check_scan_quality(quality, pages)
        self.assertTrue(gate["readable"], f"PDF failed readability gate via {engine}")
        self.assertIn("70,000", pages[0])
        self.assertIn("Surgeon Fee", pages[0])

    def test_letter_generator_cites_exact_worked_example_amounts(self) -> None:
        scenario = self.ground_truth["scenarios"][0]
        matched = match_clauses_for_bill(
            scenario["items"], self.clauses, scenario["policy_limits"], float(scenario["daily_room_rate"])
        )
        evaluation = evaluate_bill(
            scenario["policy_limits"], scenario["items"], matched, scenario["daily_room_rate"]
        )
        letter = generate_letter(
            {"patient_name": "Rahul Sharma", "hospital_name": scenario["hospital_name"], "uhid": scenario["uhid"]},
            scenario["policy_limits"],
            evaluation,
            letter_type="appeal",
        )
        self.assertIn("₹70,000", letter["content_md"])
        self.assertIn("₹40,000", letter["content_md"])
        self.assertIn("₹30,000", letter["content_md"])
        self.assertIn("CL-3.1", letter["content_md"])
        self.assertIn("CL-3.2", letter["content_md"])
        self.assertIn("CL-5.1", letter["content_md"])
        self.assertIn("not a claim decision", letter["content_md"].lower())

    def test_store_delete_purges_case(self) -> None:
        s = DemoStore()
        created = s.create_case({"title": "Temp Delete Test", "is_sample": True})
        cid = created["id"]
        self.assertIsNotNone(s.get_case(cid))
        self.assertTrue(s.delete_case(cid))
        self.assertIsNone(s.get_case(cid))

    def test_missing_room_cap_marks_needs_checking(self) -> None:
        limits = {"sum_insured": "500000", "room_rent_daily_cap": None, "excluded_categories": []}
        items = [
            {
                "id": "r1",
                "description": "Room rent (2 days)",
                "category": "room_rent",
                "quantity": "2",
                "unit_price": "7000",
                "billed_amount": "14000",
                "days": 2,
            }
        ]
        matched = match_clauses_for_bill(items, self.clauses, limits)
        res = evaluate_bill(limits, items, matched)
        self.assertEqual(res["verdicts"][0]["status"], "needs_checking")
        self.assertEqual(res["summary"]["total_needs_checking"], "14000")


if __name__ == "__main__":
    unittest.main()
