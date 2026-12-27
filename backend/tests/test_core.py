"""Unit, validation, security, DB, policy parser, and golden dataset tests for Anatyx."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.auth import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.core.clause_search import match_clauses_for_bill
from app.core.letter_generator import generate_letter
from app.core.ocr_pipeline import check_scan_quality, extract_text_from_pdf
from app.core.paths import get_golden_dir, get_sample_data_dir
from app.core.pii_masker import assert_no_raw_pii, mask_pii, restore_pii, sanitize_for_llm
from app.core.policy_parser import parse_policy_wording_into_clauses
from app.core.rules_engine import evaluate_bill
from app.db.database import SQLStore
from app.models.schemas import BillItemIn, PolicyLimitsIn


class TestAnatyxCore(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        golden_dir = get_golden_dir()
        cls.ground_truth = json.loads((golden_dir / "ground_truth.json").read_text(encoding="utf-8"))
        cls.clauses = json.loads((golden_dir / "policy_clauses.json").read_text(encoding="utf-8"))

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

    def test_consumables_waiver_rider_covers_consumables(self) -> None:
        """Regression test: consumables_rider_active=True must override CL-5.1 exclusion."""
        items = [
            {
                "id": "c1",
                "description": "PPE Kit, Gloves & Disposable Syringes",
                "category": "consumables",
                "quantity": "1",
                "unit_price": "6000",
                "billed_amount": "6000",
                "room_linked": False,
            }
        ]
        limits_without = {
            "sum_insured": "500000",
            "room_rent_daily_cap": "5000",
            "excluded_categories": ["consumables"],
            "consumables_rider_active": False,
        }
        matched = match_clauses_for_bill(items, self.clauses, limits_without)
        res_without = evaluate_bill(limits_without, items, matched)
        self.assertEqual(res_without["verdicts"][0]["status"], "likely_not_covered")
        self.assertEqual(res_without["summary"]["total_likely_cut"], "6000")
        self.assertEqual(res_without["summary"]["total_likely_covered"], "0")

        limits_with = {**limits_without, "consumables_rider_active": True}
        matched_with = match_clauses_for_bill(items, self.clauses, limits_with)
        res_with = evaluate_bill(limits_with, items, matched_with)
        self.assertEqual(res_with["verdicts"][0]["status"], "likely_covered")
        self.assertEqual(res_with["verdicts"][0]["rule_applied"], "consumables_rider_waiver")
        self.assertEqual(res_with["summary"]["total_likely_covered"], "6000")
        self.assertEqual(res_with["summary"]["total_likely_cut"], "0")

    def test_amount_validation_rejects_invalid_values(self) -> None:
        """Validate amounts in both Pydantic schemas and deterministic rules engine."""
        # Pydantic schema rejections
        for bad_amount in ("-100", "NaN", "Infinity", "not-a-number"):
            with self.assertRaises(ValidationError):
                BillItemIn(id="b1", description="Test", category="room_rent", billed_amount=bad_amount)

        with self.assertRaises(ValidationError):
            BillItemIn(id="b1", description="Test", category="room_rent", billed_amount="100", days=0)

        with self.assertRaises(ValidationError):
            PolicyLimitsIn(copay_pct="150")

        with self.assertRaises(ValidationError):
            PolicyLimitsIn(deductible_amount="-500")

        with self.assertRaises(ValidationError):
            PolicyLimitsIn(room_rent_daily_cap="0")

        # Direct rules_engine rejections
        bad_item = [{"id": "x1", "description": "Neg", "category": "room_rent", "billed_amount": "-500"}]
        with self.assertRaises(ValueError):
            evaluate_bill({"sum_insured": "500000", "room_rent_daily_cap": "5000"}, bad_item, {})

        with self.assertRaises(ValueError):
            evaluate_bill({"sum_insured": "500000", "copay_pct": "101"}, [], {})

        with self.assertRaises(ValueError):
            evaluate_bill({"sum_insured": "500000", "deductible_amount": "NaN"}, [], {})

        with self.assertRaises(ValueError):
            evaluate_bill({"sum_insured": "0"}, [], {})

    def test_pii_masking_blocks_expanded_indian_identifiers(self) -> None:
        sample = (
            "Patient Name: Rahul Sharma | Policyholder Name: Priya Sharma | "
            "Treating Dr. Amit Verma | Nominee: Kiran Sharma | "
            "Phone: +91 98765 43210 | Landline: 022-24567890 | "
            "PAN: ABCDE1234F | Aadhaar: 2345 6789 0123 | Masked: XXXX XXXX 9012 | "
            "ABHA: 12-3456-7890-1234 | Passport No: J1234567 | "
            "IFSC: HDFC0001234 | Account No: 123456789012 | UPI: rahul.sharma@okaxis | "
            "Email: rahul.sharma@example.com | UHID: UHID-2026-88412 | "
            "Policy No: DEMO-POL-2026-004192 | Emp ID: EMP-4421 | "
            "Address: 42 MG Road, Indiranagar, Bengaluru | Pincode: 560038 | "
            "DOB: 1990-05-12"
        )
        res = sanitize_for_llm(sample, extra_names=["Rahul Sharma"])
        forbidden = [
            "Rahul Sharma",
            "Priya Sharma",
            "Amit Verma",
            "Kiran Sharma",
            "98765 43210",
            "022-24567890",
            "ABCDE1234F",
            "2345 6789 0123",
            "12-3456-7890-1234",
            "J1234567",
            "HDFC0001234",
            "123456789012",
            "rahul.sharma@okaxis",
            "rahul.sharma@example.com",
            "UHID-2026-88412",
            "DEMO-POL-2026-004192",
            "EMP-4421",
            "42 MG Road",
            "560038",
            "1990-05-12",
        ]
        self.assertTrue(assert_no_raw_pii(res.masked_text, forbidden), res.masked_text)
        self.assertGreaterEqual(res.total_redactions, 15)

        restored = restore_pii(res.masked_text, res.token_map)
        self.assertIn("Rahul Sharma", restored)
        self.assertIn("ABCDE1234F", restored)

    def test_policy_wording_parser_extracts_structured_clauses(self) -> None:
        pages = [
            (
                "Clause 3.1 Room Rent Daily Cap\n"
                "Room rent charges are capped at Rs. 6,000 per day under this custom policy.\n"
                "Clause 3.2 Proportionate Deduction for Higher Room Category\n"
                "If the insured stays above the eligible room rent cap, associated medical expenses are reduced proportionately.\n"
            ),
            (
                "Exclusion 5.1 Non-Payable Consumables\n"
                "Single-use gloves, syringes, PPE kits and disposable consumables are excluded unless waived by rider.\n"
            ),
        ]
        parsed = parse_policy_wording_into_clauses(pages)
        self.assertEqual(len(parsed), 3)
        by_code = {c["clause_code"]: c for c in parsed}
        self.assertEqual(by_code["CL-3.1"]["category"], "room_rent")
        self.assertEqual(by_code["CL-3.1"]["rule_type"], "room_cap")
        self.assertEqual(by_code["CL-3.1"]["page_number"], 1)
        self.assertEqual(by_code["CL-3.2"]["rule_type"], "proportionate")
        self.assertEqual(by_code["CL-5.1"]["category"], "consumables")
        self.assertEqual(by_code["CL-5.1"]["rule_type"], "exclusion")
        self.assertEqual(by_code["CL-5.1"]["page_number"], 2)

        # Unstructured text yields empty list rather than fake clauses
        self.assertEqual(parse_policy_wording_into_clauses(["Random brochure text without clauses."]), [])

    def test_auth_password_hashing_and_jwt_roundtrip(self) -> None:
        pw_hash = hash_password("StrongPass!23")
        self.assertTrue(verify_password("StrongPass!23", pw_hash))
        self.assertFalse(verify_password("WrongPass", pw_hash))

        user = {"id": "u-1", "email": "test@example.com", "name": "Test User", "role": "patient"}
        token = create_access_token(user, ttl_seconds=60)
        claims = decode_access_token(token)
        self.assertEqual(claims["sub"], "u-1")
        self.assertEqual(claims["email"], "test@example.com")

        with self.assertRaises(ValueError):
            decode_access_token(token + "tampered")

    def test_sql_store_persistence_and_cascading_delete(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_url = f"sqlite:///{Path(tmp) / 'test.db'}"
            s = SQLStore(database_url=db_url)
            user = s.create_user(
                email="alice@example.com",
                password_hash=hash_password("SecretPass1!"),
                name="Alice",
                role="patient",
            )
            custom_clauses = [
                {
                    "clause_code": "CL-3.1",
                    "title": "Custom Room Cap",
                    "category": "room_rent",
                    "rule_type": "room_cap",
                    "page_number": 1,
                    "text": "Custom cap Rs 7000 per day.",
                    "keywords": ["room", "rent", "cap"],
                }
            ]
            created = s.create_case(
                {
                    "user_id": user["id"],
                    "title": "SQL Persistence Test",
                    "is_sample": False,
                    "policy_limits": {"sum_insured": "500000", "room_rent_daily_cap": "7000"},
                    "bill_items": [{"id": "i1", "description": "Room", "category": "room_rent", "billed_amount": "7000"}],
                },
                custom_clauses=custom_clauses,
            )
            cid = created["id"]
            self.assertEqual(created["clause_source"], "uploaded_policy")
            self.assertEqual(created["parsed_clause_count"], 1)

            # Re-open DB from disk to verify real persistence (not in-memory)
            s2 = SQLStore(database_url=db_url)
            reloaded = s2.get_case(cid)
            self.assertIsNotNone(reloaded)
            self.assertEqual(reloaded["user_id"], user["id"])
            self.assertEqual(len(s2.get_case_clauses(cid)), 1)
            self.assertEqual(len(s2.list_cases_for_user(user["id"])), 1)

            self.assertTrue(s2.delete_case(cid))
            self.assertIsNone(s2.get_case(cid))

    def test_unreadable_scan_quality_gate_rejects_blank_pdf(self) -> None:
        gate = check_scan_quality(0.20, ["  "])
        self.assertFalse(gate["readable"])
        self.assertIn("clearer", gate["message"].lower())

    def test_generated_sample_pdfs_are_readable(self) -> None:
        pdf_path = get_sample_data_dir() / "bills" / "bill_01_worked_example.pdf"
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

    def test_docker_paths_respect_env_override(self) -> None:
        prev = os.environ.get("SAMPLE_DATA_DIR")
        try:
            os.environ["SAMPLE_DATA_DIR"] = "/app/sample_data"
            self.assertEqual(str(get_sample_data_dir()), "/app/sample_data")
            self.assertEqual(str(get_golden_dir()), "/app/sample_data/golden")
        finally:
            if prev is None:
                os.environ.pop("SAMPLE_DATA_DIR", None)
            else:
                os.environ["SAMPLE_DATA_DIR"] = prev

    def test_gemini_fallback_handles_503_unavailable(self) -> None:
        from unittest.mock import patch
        from app.core.gemini_client import _generate_with_fallback

        calls: list[str] = []

        class _BusyError(Exception):
            code = 503

        class _FakeModels:
            def generate_content(self, *, model, contents, config):
                calls.append(model)
                if model == "gemini-3.5-flash-lite":
                    raise _BusyError("503 UNAVAILABLE high demand")
                return {"ok": model}

        class _FakeClient:
            models = _FakeModels()

        with patch("app.core.gemini_client.time.sleep"):
            res = _generate_with_fallback(_FakeClient(), "hello", {"temperature": 0})
        self.assertEqual(res, {"ok": "gemini-3.5-flash"})
        self.assertEqual(calls, ["gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash"])

    def test_five_faults_deterministic_classification_and_math(self) -> None:
        """Regression suite covering devices, cath lab, nursing, room GST, admin fees, robotic, and unknown."""
        from app.core.item_classifier import classify_item_description

        self.assertEqual(classify_item_description("PTCA Balloon Catheter"), ("device", False))
        self.assertEqual(classify_item_description("Coronary Guidewire"), ("device", False))
        self.assertEqual(classify_item_description("Cath Lab Procedure Charges"), ("professional_fee", True))
        self.assertEqual(classify_item_description("Nursing Charges"), ("professional_fee", True))
        self.assertEqual(classify_item_description("GST on Deluxe Room Rent"), ("gst", False))
        self.assertEqual(classify_item_description("Registration & Documentation Fee"), ("consumables", False))
        self.assertEqual(classify_item_description("Robotic Surgery Charges"), ("modern_treatment", False))
        self.assertEqual(classify_item_description("Mystery Unlisted Hospital Surcharge"), ("unknown", False))

        limits = {
            "sum_insured": "500000",
            "room_rent_daily_cap": "5000",
            "icu_daily_cap": "10000",
            "proportionate_deduction_applies": True,
            "deductible_amount": "10000",
            "copay_pct": "10",
            "excluded_categories": ["consumables"],
            "consumables_rider_active": False,
        }
        items = [
            {"id": "room", "description": "Deluxe Room Rent (2 days)", "quantity": "2", "unit_price": "8000", "billed_amount": "16000", "days": 2},
            {"id": "gst_room", "description": "GST on Deluxe Room Rent", "quantity": "1", "unit_price": "800", "billed_amount": "800"},
            {"id": "nursing", "description": "Nursing Charges (2 days)", "quantity": "2", "unit_price": "1200", "billed_amount": "2400", "days": 2},
            {"id": "cath_lab", "description": "Cath Lab Procedure Charges", "quantity": "1", "unit_price": "55000", "billed_amount": "55000"},
            {"id": "balloons", "description": "Coronary Balloons", "quantity": "2", "unit_price": "9500", "billed_amount": "19000"},
            {"id": "admin", "description": "Registration & Documentation Fee", "quantity": "1", "unit_price": "850", "billed_amount": "850"},
        ]
        matched = match_clauses_for_bill(items, self.clauses, limits, daily_room_rate=8000)
        res = evaluate_bill(limits, items, matched, daily_room_rate="8000")
        by_id = {v["bill_item_id"]: v for v in res["verdicts"]}

        # 1. Medical devices covered in full under CL-3.3/CL-2.2
        self.assertEqual(by_id["balloons"]["category"], "device")
        self.assertEqual(by_id["balloons"]["status"], "likely_covered")
        self.assertEqual(by_id["balloons"]["covered_amount"], "19000")

        # 2. Cath lab is room-linked (NOT modern/robotic CL-7.1): 55,000 * 5/8 = 34,375
        self.assertEqual(by_id["cath_lab"]["covered_amount"], "34375")
        self.assertEqual(by_id["cath_lab"]["rule_applied"], "proportionate_deduction")

        # 3. Nursing is room-linked (NOT room cap): 2,400 * 5/8 = 1,500
        self.assertEqual(by_id["nursing"]["covered_amount"], "1500")
        self.assertEqual(by_id["nursing"]["rule_applied"], "proportionate_deduction")

        # 4. GST on room inherits parent ratio: 800 * (10,000 / 16,000) = 500
        self.assertEqual(by_id["gst_room"]["covered_amount"], "500")
        self.assertEqual(by_id["gst_room"]["cut_amount"], "300")
        self.assertEqual(by_id["gst_room"]["rule_applied"], "gst_parent_ratio")

        # 5. Admin fees excluded under CL-5.1 (NOT unresolved)
        self.assertEqual(by_id["admin"]["status"], "likely_not_covered")
        self.assertEqual(by_id["admin"]["rule_applied"], "exclusion")
        self.assertEqual(by_id["admin"]["citations"][0]["clause_code"], "CL-5.1")
        self.assertEqual(by_id["admin"]["cut_amount"], "850")

        # Negative case: Robotic Surgery Charges without rider -> needs_checking (NOT paid!)
        robot_items = [
            {"id": "rob", "description": "Robotic Surgery Charges", "quantity": "1", "unit_price": "90000", "billed_amount": "90000"}
        ]
        robot_matched = match_clauses_for_bill(robot_items, self.clauses, limits)
        robot_res = evaluate_bill(limits, robot_items, robot_matched)
        self.assertEqual(robot_res["verdicts"][0]["status"], "needs_checking")
        self.assertEqual(robot_res["verdicts"][0]["covered_amount"], "0")

        # Unknown item stays under Needs Checking instead of being guessed
        unk_items = [
            {"id": "unk", "description": "Quantum Wellness Harmony Charge", "quantity": "1", "unit_price": "1500", "billed_amount": "1500"}
        ]
        unk_matched = match_clauses_for_bill(unk_items, self.clauses, limits)
        unk_res = evaluate_bill(limits, unk_items, unk_matched)
        self.assertEqual(unk_res["verdicts"][0]["status"], "needs_checking")
        self.assertEqual(unk_res["verdicts"][0]["covered_amount"], "0")
        self.assertEqual(unk_res["verdicts"][0]["citations"], [])

    def test_exact_admissible_and_insurer_payout_with_deductible_and_copay(self) -> None:
        """Exact Decimal check: admissible 195285.33 -> deductible 10k -> 10% copay -> insurer 166756.80."""
        limits = {
            "sum_insured": "500000",
            "room_rent_daily_cap": "5000",
            "icu_daily_cap": "10000",
            "proportionate_deduction_applies": True,
            "deductible_amount": "10000",
            "copay_pct": "10",
            "excluded_categories": ["consumables"],
            "consumables_rider_active": False,
        }
        # Admissible sum: 10000 + 500 + 1500 + 34375 + 19000 + 129910.33 = 195285.33
        items = [
            {"id": "room", "description": "Deluxe Room Rent (2 days)", "quantity": "2", "unit_price": "8000", "billed_amount": "16000", "days": 2},
            {"id": "gst_room", "description": "GST on Deluxe Room Rent", "quantity": "1", "unit_price": "800", "billed_amount": "800"},
            {"id": "nursing", "description": "Nursing Charges (2 days)", "quantity": "2", "unit_price": "1200", "billed_amount": "2400", "days": 2},
            {"id": "cath_lab", "description": "Cath Lab Procedure Charges", "quantity": "1", "unit_price": "55000", "billed_amount": "55000"},
            {"id": "balloons", "description": "Coronary Balloons", "quantity": "2", "unit_price": "9500", "billed_amount": "19000"},
            {"id": "stent", "description": "Cardiac Stent Implant", "quantity": "1", "unit_price": "129910.33", "billed_amount": "129910.33"},
            {"id": "admin", "description": "Registration & Documentation Fee", "quantity": "1", "unit_price": "850", "billed_amount": "850"},
        ]
        matched = match_clauses_for_bill(items, self.clauses, limits, daily_room_rate=8000)
        res = evaluate_bill(limits, items, matched, daily_room_rate="8000")
        self.assertEqual(res["summary"]["eligible_subtotal"], "195285.33")
        self.assertEqual(res["summary"]["deductible_applied"], "10000")
        self.assertEqual(res["summary"]["copay_applied"], "18528.53")
        self.assertEqual(res["summary"]["total_likely_covered"], "166756.80")

    def test_ocr_never_calls_gemini_vision_without_consent(self) -> None:
        from unittest.mock import patch
        from app.core.ocr_pipeline import extract_text_from_document

        fake_png = b"\x89PNG\r\n\x1a\nfakeimagebytes"
        with (
            patch("app.core.ocr_pipeline._ocr_image_bytes_with_tesseract", return_value=None) as mock_tess,
            patch("app.core.ocr_pipeline._ocr_image_bytes_with_gemini") as mock_gem,
        ):
            pages, score, engine = extract_text_from_document(
                fake_png,
                filename="bill_photo.png",
                content_type="image/png",
                allow_unmasked_image_ocr=False,
            )
            mock_tess.assert_called_once()
            mock_gem.assert_not_called()
            self.assertEqual(engine, "ocr_consent_required")
            self.assertEqual(score, 0.0)
            self.assertEqual(pages, [""])

            gate = check_scan_quality(score, pages, engine=engine)
            self.assertFalse(gate["readable"])
            self.assertEqual(gate["code"], "image_ocr_consent_required")

    def test_ocr_prefers_local_tesseract_over_gemini_even_with_consent(self) -> None:
        from unittest.mock import patch
        from app.core.ocr_pipeline import extract_text_from_document

        fake_png = b"\x89PNG\r\n\x1a\nfakeimagebytes"
        long_text = "Hospital Bill Deluxe Room Rent Rs. 8000 per day Surgeon Fee Rs. 40000 Total Rs. 48000"
        with (
            patch("app.core.ocr_pipeline._ocr_image_bytes_with_tesseract", return_value=(long_text, 0.91)) as mock_tess,
            patch("app.core.ocr_pipeline._ocr_image_bytes_with_gemini") as mock_gem,
        ):
            pages, score, engine = extract_text_from_document(
                fake_png,
                filename="bill_photo.png",
                content_type="image/png",
                allow_unmasked_image_ocr=True,
            )
            mock_tess.assert_called_once()
            mock_gem.assert_not_called()
            self.assertEqual(engine, "tesseract_ocr")
            self.assertEqual(pages[0], long_text)
            self.assertEqual(score, 0.91)

    def test_ocr_calls_gemini_only_after_tesseract_fails_and_user_consents(self) -> None:
        from unittest.mock import patch
        from app.core.ocr_pipeline import extract_text_from_document

        fake_png = b"\x89PNG\r\n\x1a\nfakeimagebytes"
        ocr_text = "Scanned Hospital Bill Deluxe Room Rent Rs. 8000 per day Total Rs. 24000"
        with (
            patch("app.core.ocr_pipeline._ocr_image_bytes_with_tesseract", return_value=None) as mock_tess,
            patch("app.core.ocr_pipeline._ocr_image_bytes_with_gemini", return_value=(ocr_text, 0.88)) as mock_gem,
        ):
            pages, score, engine = extract_text_from_document(
                fake_png,
                filename="bill_photo.png",
                content_type="image/png",
                allow_unmasked_image_ocr=True,
            )
            mock_tess.assert_called_once()
            mock_gem.assert_called_once()
            self.assertEqual(engine, "gemini_vision_ocr")
            self.assertEqual(pages[0], ocr_text)
            self.assertEqual(score, 0.88)


if __name__ == "__main__":
    unittest.main()
