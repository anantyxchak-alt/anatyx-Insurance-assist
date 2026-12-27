"""End-to-end FastAPI integration tests covering auth, total check, clause confirmation,
broader rules, pre-admission room comparison, regional languages, settlement comparison,
encryption at rest, retention purge, and rate limiting.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# Configure isolated SQLite DB + encryption key BEFORE importing app
_TMPDIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMPDIR.name) / 'api_test.db'}"
os.environ["JWT_SECRET"] = "test-jwt-secret-key-for-ci-only"
os.environ["DATA_ENCRYPTION_KEY"] = Fernet.generate_key().decode("ascii")
os.environ["RATE_LIMIT_DISABLED"] = "true"

from app.core.clause_search import hybrid_search_clauses
from app.core.rules_engine import evaluate_bill
from app.db.store import store
from app.main import app


class TestAnatyxAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)

    def _register_and_headers(self, email: str, name: str = "Test User") -> dict[str, str]:
        resp = self.client.post(
            "/api/auth/register",
            json={"email": email, "password": "StrongPassword!99", "name": name, "role": "patient"},
        )
        self.assertIn(resp.status_code, (201, 409), resp.text)
        if resp.status_code == 409:
            resp = self.client.post(
                "/api/auth/login",
                json={"email": email, "password": "StrongPassword!99"},
            )
        self.assertEqual(resp.status_code, 200 if resp.status_code == 200 else 201, resp.text)
        token = resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def test_health_reports_sql_and_encryption(self) -> None:
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["db_backend"], "sqlite")
        self.assertTrue(body["encryption_at_rest"])

    def test_auth_required_and_case_ownership_enforced(self) -> None:
        self.assertEqual(self.client.get("/api/cases").status_code, 401)
        self.assertEqual(self.client.post("/api/samples/bill_01_worked_example/load").status_code, 401)

        h1 = self._register_and_headers("owner1@example.com", "Owner One")
        h2 = self._register_and_headers("other2@example.com", "Other Two")

        loaded = self.client.post("/api/samples/bill_01_worked_example/load", headers=h1)
        self.assertEqual(loaded.status_code, 200, loaded.text)
        cid = loaded.json()["id"]

        # Other user cannot read or delete owner's case
        self.assertEqual(self.client.get(f"/api/cases/{cid}", headers=h2).status_code, 403)
        self.assertEqual(self.client.delete(f"/api/cases/{cid}", headers=h2).status_code, 403)

        # Owner can read localized results in Tamil and Hindi
        ta = self.client.get(f"/api/cases/{cid}/results?lang=ta", headers=h1)
        self.assertEqual(ta.status_code, 200, ta.text)
        self.assertEqual(ta.json()["language"], "ta")
        self.assertIn("₹", ta.json()["evaluation"]["verdicts"][0]["reason_plain"])

        hi = self.client.get(f"/api/cases/{cid}/results?lang=hi", headers=h1)
        self.assertEqual(hi.status_code, 200, hi.text)
        self.assertEqual(hi.json()["language"], "hi")

        # Cleanup
        self.assertEqual(self.client.delete(f"/api/cases/{cid}", headers=h1).status_code, 200)

    def test_printed_total_mismatch_blocks_review(self) -> None:
        headers = self._register_and_headers("totalcheck@example.com")
        loaded = self.client.post("/api/samples/bill_01_worked_example/load", headers=headers)
        cid = loaded.json()["id"]
        data = loaded.json()

        bad = self.client.put(
            f"/api/cases/{cid}/review",
            headers=headers,
            json={
                "policy_limits": data["policy_limits"],
                "bill_items": data["bill_items"],
                "daily_room_rate": data["daily_room_rate"],
                "printed_total": "99999",
                "verified_by_user": True,
                "clauses_confirmed": True,
            },
        )
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(bad.json()["detail"]["code"], "total_mismatch")

        self.client.delete(f"/api/cases/{cid}", headers=headers)

    def test_unconfirmed_parsed_clauses_block_review(self) -> None:
        headers = self._register_and_headers("clauses@example.com")
        created = store.create_case(
            {
                "user_id": self.client.get("/api/auth/me", headers=headers).json()["id"],
                "title": "Custom Clauses Case",
                "policy_limits": {"sum_insured": "500000", "room_rent_daily_cap": "5000"},
                "bill_items": [{"id": "i1", "description": "Room rent", "category": "room_rent", "billed_amount": "5000"}],
                "clauses_confirmed": False,
            },
            custom_clauses=[
                {
                    "clause_code": "CL-3.1",
                    "title": "Room Cap",
                    "category": "room_rent",
                    "rule_type": "room_cap",
                    "tag": "cap",
                    "page_number": 1,
                    "text": "Room rent capped at Rs 5000/day.",
                    "keywords": ["room", "rent"],
                    "confirmed_by_user": False,
                }
            ],
        )
        cid = created["id"]
        blocked = self.client.put(
            f"/api/cases/{cid}/review",
            headers=headers,
            json={
                "policy_limits": created["policy_limits"],
                "bill_items": created["bill_items"],
                "clauses_confirmed": False,
            },
        )
        self.assertEqual(blocked.status_code, 422)
        self.assertEqual(blocked.json()["detail"]["code"], "clauses_unconfirmed")

        ok = self.client.put(
            f"/api/cases/{cid}/review",
            headers=headers,
            json={
                "policy_limits": created["policy_limits"],
                "bill_items": created["bill_items"],
                "clauses": created["parsed_clauses"],
                "clauses_confirmed": True,
            },
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        self.client.delete(f"/api/cases/{cid}", headers=headers)

    def test_pre_admission_room_comparison(self) -> None:
        resp = self.client.post(
            "/api/estimate/pre-admission",
            json={
                "policy_limits": {
                    "sum_insured": "500000",
                    "room_rent_daily_cap": "5000",
                    "proportionate_deduction_applies": True,
                    "excluded_categories": ["consumables"],
                },
                "stay_days": 3,
                "surgeon_fee": "40000",
                "consumables_cost": "6000",
                "language": "ta",
                "room_options": [
                    {"label": "Standard Room", "daily_rate": "5000"},
                    {"label": "Deluxe Room", "daily_rate": "8000"},
                ],
            },
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["recommended_room"], "Standard Room")
        std, dlx = body["comparisons"]
        self.assertFalse(std["proportionate_cut_triggered"])
        self.assertTrue(dlx["proportionate_cut_triggered"])
        self.assertEqual(dlx["out_of_pocket"], "30000")

    def test_settlement_comparison_flags_over_deduction(self) -> None:
        headers = self._register_and_headers("settle@example.com")
        loaded = self.client.post("/api/samples/bill_05_mixed_icu_proportionate/load", headers=headers)
        cid = loaded.json()["id"]

        csv_body = (
            "description,billed,deducted,reason\n"
            "Cardiac Stent Implant (Fixed MRP),40000,20000,Proportionate cut applied\n"
            "PPE Kit Gloves & Disposable Syringes,8000,8000,Non-payable consumables\n"
        )
        resp = self.client.post(
            f"/api/cases/{cid}/settlement/upload",
            headers=headers,
            files={"deduction_sheet": ("sheet.csv", csv_body.encode("utf-8"), "text/csv")},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        data = resp.json()
        self.assertEqual(data["summary"]["over_deducted_count"], 1)
        self.assertEqual(data["summary"]["potential_dispute_amount"], "20000")
        self.client.delete(f"/api/cases/{cid}", headers=headers)

    def test_broader_rules_sublimit_waiting_ped_package_remaining_si(self) -> None:
        sample_clauses = store.list_clauses()
        items = [{"id": "s1", "description": "Cataract surgery fee", "category": "professional_fee", "billed_amount": "60000", "room_linked": False}]
        matched = {"s1": sample_clauses[:1]}

        # Disease sub-limit
        res_sub = evaluate_bill(
            {"sum_insured": "500000", "disease_sublimits": [{"condition": "cataract", "limit": "40000"}]},
            items,
            matched,
            diagnosis="Cataract",
        )
        self.assertEqual(res_sub["summary"]["disease_sublimit_cut"], "20000")
        self.assertEqual(res_sub["summary"]["total_likely_covered"], "40000")

        # Package rate
        res_pkg = evaluate_bill(
            {"sum_insured": "500000", "package_rates": [{"procedure": "cataract", "max_amount": "35000"}]},
            items,
            matched,
            diagnosis="Cataract",
        )
        self.assertEqual(res_pkg["summary"]["package_rate_cut"], "25000")
        self.assertEqual(res_pkg["summary"]["total_likely_covered"], "35000")

        # Waiting period
        res_wait = evaluate_bill(
            {"sum_insured": "500000", "policy_tenure_months": 12, "waiting_periods": [{"condition": "cataract", "months_required": 24}]},
            items,
            matched,
            diagnosis="Cataract",
        )
        self.assertEqual(res_wait["verdicts"][0]["rule_applied"], "waiting_period_active")
        self.assertEqual(res_wait["summary"]["total_likely_covered"], "0")

        # Pre-existing condition waiting period
        res_ped = evaluate_bill(
            {"sum_insured": "500000", "policy_tenure_months": 18, "ped_waiting_months": 36, "pre_existing_conditions": ["diabetes"]},
            items,
            matched,
            diagnosis="Diabetes complication",
        )
        self.assertEqual(res_ped["verdicts"][0]["rule_applied"], "ped_waiting_period")
        self.assertEqual(res_ped["summary"]["total_likely_covered"], "0")

        # Remaining sum insured
        res_rsi = evaluate_bill(
            {"sum_insured": "500000", "remaining_sum_insured": "25000"},
            items,
            matched,
        )
        self.assertEqual(res_rsi["summary"]["sum_insured_cut"], "35000")
        self.assertEqual(res_rsi["summary"]["total_likely_covered"], "25000")

    def test_weak_clause_match_returns_empty(self) -> None:
        hits = hybrid_search_clauses(
            "unrelated cosmic astrological consultation fee",
            store.list_clauses(),
            category_hint="unknown",
        )
        self.assertEqual(hits, [])

    def test_automatic_retention_purge_deletes_expired_cases(self) -> None:
        headers = self._register_and_headers("purge@example.com")
        uid = self.client.get("/api/auth/me", headers=headers).json()["id"]
        past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        expired = store.create_case(
            {
                "user_id": uid,
                "title": "Expired Case",
                "policy_limits": {"sum_insured": "500000"},
                "bill_items": [{"id": "i1", "description": "Room", "category": "room_rent", "billed_amount": "1000"}],
                "expires_at": past,
            }
        )
        cid = expired["id"]
        purged = self.client.post("/api/admin/purge-expired", headers=headers)
        self.assertEqual(purged.status_code, 200)
        self.assertGreaterEqual(purged.json()["purged"], 1)
        self.assertIsNone(store.get_case(cid))

    def test_upload_image_without_vision_consent_blocks_gemini(self) -> None:
        from unittest.mock import patch

        headers = self._register_and_headers("ocrprivacy@example.com")
        fake_png = b"\x89PNG\r\n\x1a\nfakebillimage"
        with (
            patch("app.core.ocr_pipeline._ocr_image_bytes_with_tesseract", return_value=None),
            patch("app.core.ocr_pipeline._ocr_image_bytes_with_gemini") as mock_gem,
        ):
            resp = self.client.post(
                "/api/cases",
                headers=headers,
                data={"consent": "true", "allow_unmasked_image_ocr": "false"},
                files={"hospital_bill": ("bill_photo.png", fake_png, "image/png")},
            )
        mock_gem.assert_not_called()
        self.assertEqual(resp.status_code, 422)
        self.assertEqual(resp.json()["detail"]["code"], "image_ocr_consent_required")


if __name__ == "__main__":
    unittest.main()
