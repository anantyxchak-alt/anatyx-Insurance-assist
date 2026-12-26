"""Pure-Python generator for Anatyx synthetic health insurance policy PDFs,
5 synthetic hospital bill PDFs, structured clause bank, and hand-worked ground truth.

Zero external dependencies required — writes standards-compliant PDF 1.4 documents.
ALL DATA IS 100% SYNTHETIC / MADE-UP FOR DEMO USE ONLY.
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POLICIES_DIR = ROOT / "policies"
BILLS_DIR = ROOT / "bills"
GOLDEN_DIR = ROOT / "golden"


# ---------------------------------------------------------------------------
# Minimal standards-compliant PDF 1.4 writer (Helvetica + Helvetica-Bold)
# ---------------------------------------------------------------------------

def _pdf_escape(text: str) -> str:
    safe = (
        text.replace("\u20b9", "Rs.")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u00d7", "x")
        .replace("\u00f7", "/")
        .replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
    )
    return safe.encode("latin-1", errors="replace").decode("latin-1")


def write_pdf(path: Path, pages: list[list[tuple[str, int, bool, int]]]) -> None:
    """Write a clean multi-page PDF.

    Each page is a list of (line_text, font_size, is_bold, y_offset_step) tuples,
    or rendered starting from top margin.
    """
    objects: list[bytes] = []

    def add_obj(content: bytes) -> int:
        objects.append(content)
        return len(objects)

    # 1: Catalog (placeholder, updated later)
    # 2: Pages (placeholder, updated later)
    font_regular_id = 3
    font_bold_id = 4

    objects.append(b"")  # placeholder 1
    objects.append(b"")  # placeholder 2
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")

    page_ids: list[int] = []
    page_w, page_h = 595, 842  # A4

    for page_idx, lines in enumerate(pages, start=1):
        cmds: list[str] = []
        # Subtle header bar
        cmds.append("0.043 0.122 0.227 rg")
        cmds.append(f"0 {page_h - 36} {page_w} 36 re f")
        cmds.append("1 1 1 rg")
        cmds.append("BT /F2 9 Tf 42 818 Td (ANATYX SYNTHETIC DEMO DOCUMENT - NOT A REAL POLICY OR BILL) Tj ET")

        # Body text
        cmds.append("0.11 0.15 0.22 rg")
        y = page_h - 68
        for text, size, bold, lead in lines:
            if y < 56:
                break
            font_tag = "/F2" if bold else "/F1"
            escaped = _pdf_escape(text)
            if escaped == "---":
                cmds.append("0.82 0.86 0.90 RG 0.6 w")
                cmds.append(f"42 {y + 4} m {page_w - 42} {y + 4} l S")
                y -= lead
                continue
            cmds.append(f"BT {font_tag} {size} Tf 42 {y} Td ({escaped}) Tj ET")
            y -= lead

        # Footer with page number
        cmds.append("0.45 0.50 0.58 rg")
        footer = f"Synthetic Sample Data for Anatyx Demo   |   Page {page_idx} of {len(pages)}"
        cmds.append(f"BT /F1 8 Tf 42 28 Td ({_pdf_escape(footer)}) Tj ET")

        stream_bytes = "\n".join(cmds).encode("latin-1", errors="replace")
        content_id = add_obj(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        page_id = add_obj(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w} {page_h}] "
            f"/Resources << /Font << /F1 {font_regular_id} 0 R /F2 {font_bold_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>".encode("ascii")
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")

    # Assemble PDF with accurate byte offsets
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{i} 0 obj\n".encode("ascii"))
        out.extend(obj)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(out))


def wrap_lines(text: str, width: int = 86, size: int = 10, bold: bool = False, lead: int = 14):
    return [(line, size, bold, lead) for line in textwrap.wrap(text, width=width)]


# ---------------------------------------------------------------------------
# Synthetic Policy Clause Bank (1 policy, 6 pages, 12 clauses)
# ---------------------------------------------------------------------------

POLICY_CLAUSES = [
    {
        "clause_code": "CL-1.1",
        "title": "Scope of Policy & Definitions",
        "page_number": 1,
        "category": "general",
        "rule_type": "info",
        "keywords": ["policy", "insured", "hospitalisation", "sum insured", "schedule", "in-patient"],
        "text": (
            "This Arogya Shield Retail Health Insurance Policy (Synthetic Demo Edition) indemnifies "
            "reasonable and customary medical expenses incurred by the Insured Person during medically "
            "necessary in-patient hospitalisation exceeding 24 consecutive hours, subject to the Sum Insured, "
            "sub-limits, deductibles, co-payments, riders, and exclusions stated in the Policy Schedule."
        ),
    },
    {
        "clause_code": "CL-2.1",
        "title": "In-Patient Medical Practitioner & Surgical Fees",
        "page_number": 2,
        "category": "professional_fee",
        "rule_type": "covered",
        "keywords": ["surgeon", "doctor", "specialist", "consultation", "anaesthetist", "ot", "operation theatre", "physician"],
        "text": (
            "We cover fees charged by qualified Medical Practitioners, Surgeons, Anaesthetists, Consultants, "
            "and Operation Theatre charges directly linked to an admissible in-patient surgical or medical "
            "procedure. Where the Insured occupies a room above the eligible Room Rent limit, associated "
            "charges under this clause are subject to proportionate deduction under Clause CL-3.2."
        ),
    },
    {
        "clause_code": "CL-2.2",
        "title": "In-Patient Medicines, Diagnostics & Nursing",
        "page_number": 2,
        "category": "medicines_diagnostics",
        "rule_type": "covered",
        "keywords": ["medicine", "pharmacy", "drugs", "diagnostic", "blood", "lab", "imaging", "x-ray", "nursing"],
        "text": (
            "Reasonable expenses for prescribed in-patient medicines, pharmacy drugs, diagnostic tests, "
            "pathology, blood tests, imaging, and routine nursing care incurred during admissible "
            "hospitalisation are covered up to the remaining Sum Insured, excluding items listed in "
            "Non-Payable Consumables (Clause CL-5.1)."
        ),
    },
    {
        "clause_code": "CL-3.1",
        "title": "Room Rent Daily Cap",
        "page_number": 3,
        "category": "room_rent",
        "rule_type": "room_cap",
        "keywords": ["room rent", "room", "bed", "deluxe", "private", "twin-sharing", "ward", "daily cap", "nursing"],
        "text": (
            "Room Rent (including boarding and routine room nursing charges) is capped at the daily limit "
            "specified in the Policy Schedule (Rs.5,000 per day under the Base Plan). Any room tariff "
            "charged above this daily cap shall be borne by the Insured Person."
        ),
    },
    {
        "clause_code": "CL-3.2",
        "title": "Proportionate Deduction for Higher Room Category",
        "page_number": 3,
        "category": "proportionate_deduction",
        "rule_type": "proportionate",
        "keywords": ["proportionate", "deduction", "surgeon", "ot", "operation theatre", "anaesthetist", "associated charges", "higher room"],
        "text": (
            "If the Insured Person occupies a room whose daily tariff exceeds the eligible Room Rent limit "
            "in Clause CL-3.1, all associated medical expenses billed at room-category differential rates "
            "(including Surgeon fees, Anaesthetist fees, Specialist visits, and Operation Theatre charges) "
            "shall be payable strictly in the ratio of (Eligible Room Rent Limit / Actual Daily Room Rent Billed)."
        ),
    },
    {
        "clause_code": "CL-3.3",
        "title": "Items Exempt from Proportionate Deduction",
        "page_number": 3,
        "category": "implant",
        "rule_type": "fixed_exempt",
        "keywords": ["implant", "stent", "cardiac stent", "prosthesis", "fixed cost", "mrp", "exempt", "pharmacy"],
        "text": (
            "No proportionate deduction under Clause CL-3.2 shall be applied to fixed-MRP medical implants "
            "(such as cardiac stents, intraocular lenses, and orthopaedic prostheses), pharmacy medicines, "
            "or diagnostics billed at uniform non-room-linked hospital rates."
        ),
    },
    {
        "clause_code": "CL-3.4",
        "title": "Intensive Care Unit (ICU) Daily Limit",
        "page_number": 4,
        "category": "icu",
        "rule_type": "icu_cap",
        "keywords": ["icu", "intensive care", "ccu", "iccu", "critical care", "bed"],
        "text": (
            "Intensive Care Unit (ICU) or Intensive Cardiac Care Unit (ICCU) bed charges are capped at "
            "Rs.10,000 per day as specified in the Policy Schedule. Charges exceeding this daily ICU limit "
            "shall be deducted from the admissible claim amount."
        ),
    },
    {
        "clause_code": "CL-4.1",
        "title": "Annual Aggregate Deductible",
        "page_number": 4,
        "category": "deductible",
        "rule_type": "deductible",
        "keywords": ["deductible", "threshold", "aggregate", "out-of-pocket"],
        "text": (
            "Where a Deductible amount is opted in the Policy Schedule, the Insured Person must bear "
            "the deductible amount from the admissible claim subtotal before insurer liability begins. "
            "The deductible applies after exclusions, room caps, and proportionate deductions."
        ),
    },
    {
        "clause_code": "CL-4.2",
        "title": "Co-Payment Percentage",
        "page_number": 4,
        "category": "copay",
        "rule_type": "copay",
        "keywords": ["co-pay", "copay", "co-payment", "percentage", "cost sharing", "senior"],
        "text": (
            "Where a Co-Payment percentage is stated on the Policy Schedule (for example, 10% on optional "
            "Senior Care plans), the Insured Person shall bear that percentage of the net admissible claim "
            "amount after deducting exclusions, sub-limits, and any applicable deductible."
        ),
    },
    {
        "clause_code": "CL-5.1",
        "title": "Exclusion: Non-Payable Consumables & Disposables",
        "page_number": 5,
        "category": "consumables",
        "rule_type": "exclusion",
        "keywords": ["consumables", "disposables", "ppe", "gloves", "syringes", "cotton", "gauze", "non-payable", "exclusion", "kit"],
        "text": (
            "Non-payable administrative items and single-use consumables (including PPE kits, examination "
            "gloves, disposable syringes, bandages, cotton, hygiene kits, admission files, and housekeeping "
            "supplies) are excluded from base coverage unless an explicit Consumables Waiver Rider is active "
            "on the Policy Schedule."
        ),
    },
    {
        "clause_code": "CL-7.1",
        "title": "Modern & Robotic-Assisted Treatments (Subject to Rider)",
        "page_number": 6,
        "category": "modern_treatment",
        "rule_type": "needs_checking",
        "keywords": ["robotic", "robotic-assisted", "cyberknife", "modern treatment", "balloon sinuplasty", "rider", "sub-limit"],
        "text": (
            "Robotic-assisted surgeries and specified modern treatments are admissible only up to the "
            "sub-limit listed in the optional Modern Treatment Rider or Policy Schedule annexure. If the "
            "relevant rider or annexure is not provided, coverage cannot be confirmed automatically."
        ),
    },
    {
        "clause_code": "CL-8.1",
        "title": "Grievance Redressal & Escalation Reference",
        "page_number": 6,
        "category": "escalation",
        "rule_type": "info",
        "keywords": ["grievance", "appeal", "ombudsman", "bima bharosa", "complaint", "dispute", "settlement"],
        "text": (
            "If the Insured Person disputes a deduction or claim settlement, they may submit a written "
            "query or appeal citing the disputed item, bill copy, and relevant policy clause to the "
            "insurer's Grievance Redressal Officer. (Current regulatory timelines and eligibility for "
            "Bima Bharosa and the Insurance Ombudsman must be verified separately before escalation.)"
        ),
    },
]


BASE_POLICY_LIMITS = {
    "policy_name": "Arogya Shield Retail Health Plan (Synthetic)",
    "insurer_name": "SampleCare General Insurance Co. Ltd.",
    "policy_number": "DEMO-POL-2026-004192",
    "sum_insured": "500000",
    "room_rent_daily_cap": "5000",
    "icu_daily_cap": "10000",
    "proportionate_deduction_applies": True,
    "deductible_amount": "0",
    "copay_pct": "0",
    "excluded_categories": ["consumables"],
    "missing_fields": [],
    "consumables_rider_active": False,
}


# ---------------------------------------------------------------------------
# 5 Synthetic Hospital Bill Scenarios + Hand-Worked Ground Truth
# ---------------------------------------------------------------------------

SCENARIOS = [
    {
        "id": "bill_01_worked_example",
        "title": "Worked Example: Room Cap + Proportionate Cut",
        "subtitle": "3 days in Rs.8,000 Deluxe Room (Rs.5,000 cap) + Surgeon + Consumables",
        "badge": "Classic Case",
        "filename": "bill_01_worked_example.pdf",
        "hospital_name": "Apex Care Multispeciality Hospital (Synthetic)",
        "patient_name": "Rahul Sharma",
        "patient_phone": "+91 98765 43210",
        "patient_pan": "ABCDE1234F",
        "uhid": "UHID-2026-88412",
        "admission_date": "2026-11-10",
        "discharge_date": "2026-11-13",
        "room_days": 3,
        "daily_room_rate": "8000",
        "scan_quality_score": 0.96,
        "policy_limits": {**BASE_POLICY_LIMITS},
        "items": [
            {
                "id": "item-1",
                "source_page": 1,
                "description": "Deluxe Private Room Rent (3 days x Rs.8,000)",
                "category": "room_rent",
                "quantity": "3",
                "unit_price": "8000",
                "billed_amount": "24000",
                "room_linked": False,
                "days": 3,
                "ocr_confidence": 0.98,
            },
            {
                "id": "item-2",
                "source_page": 1,
                "description": "Surgeon Fee (Laparoscopic Procedure)",
                "category": "professional_fee",
                "quantity": "1",
                "unit_price": "40000",
                "billed_amount": "40000",
                "room_linked": True,
                "days": None,
                "ocr_confidence": 0.96,
            },
            {
                "id": "item-3",
                "source_page": 1,
                "description": "Hospital Consumables & Disposables",
                "category": "consumables",
                "quantity": "1",
                "unit_price": "6000",
                "billed_amount": "6000",
                "room_linked": False,
                "days": None,
                "ocr_confidence": 0.95,
            },
        ],
        "expected": {
            "total_billed": "70000",
            "total_likely_covered": "40000",
            "total_likely_cut": "30000",
            "total_needs_checking": "0",
            "deductible_applied": "0",
            "copay_applied": "0",
            "statuses": {
                "item-1": "likely_not_covered",
                "item-2": "likely_not_covered",
                "item-3": "likely_not_covered",
            },
            "expected_clauses": {
                "item-1": "CL-3.1",
                "item-2": "CL-3.2",
                "item-3": "CL-5.1",
            },
        },
    },
    {
        "id": "bill_02_clean_covered",
        "title": "Clean Stay: Fully Within Policy Limits",
        "subtitle": "2 days in Rs.4,500 Twin-Sharing Room — zero unexpected deductions",
        "badge": "All Covered",
        "filename": "bill_02_clean_covered.pdf",
        "hospital_name": "CityLife General Hospital (Synthetic)",
        "patient_name": "Ananya Nair",
        "patient_phone": "+91 91234 56789",
        "patient_pan": "FGHIJ5678K",
        "uhid": "UHID-2026-44109",
        "admission_date": "2026-10-02",
        "discharge_date": "2026-10-04",
        "room_days": 2,
        "daily_room_rate": "4500",
        "scan_quality_score": 0.98,
        "policy_limits": {**BASE_POLICY_LIMITS},
        "items": [
            {
                "id": "item-1",
                "source_page": 1,
                "description": "Twin-Sharing Room Rent (2 days x Rs.4,500)",
                "category": "room_rent",
                "quantity": "2",
                "unit_price": "4500",
                "billed_amount": "9000",
                "room_linked": False,
                "days": 2,
                "ocr_confidence": 0.99,
            },
            {
                "id": "item-2",
                "source_page": 1,
                "description": "Surgeon Fee",
                "category": "professional_fee",
                "quantity": "1",
                "unit_price": "30000",
                "billed_amount": "30000",
                "room_linked": True,
                "days": None,
                "ocr_confidence": 0.97,
            },
            {
                "id": "item-3",
                "source_page": 1,
                "description": "Anaesthetist Fee",
                "category": "professional_fee",
                "quantity": "1",
                "unit_price": "8000",
                "billed_amount": "8000",
                "room_linked": True,
                "days": None,
                "ocr_confidence": 0.96,
            },
            {
                "id": "item-4",
                "source_page": 1,
                "description": "In-Patient Medicines & Pharmacy",
                "category": "medicines_diagnostics",
                "quantity": "1",
                "unit_price": "5000",
                "billed_amount": "5000",
                "room_linked": False,
                "days": None,
                "ocr_confidence": 0.96,
            },
            {
                "id": "item-5",
                "source_page": 1,
                "description": "Diagnostic Blood Panel & Imaging",
                "category": "medicines_diagnostics",
                "quantity": "1",
                "unit_price": "3000",
                "billed_amount": "3000",
                "room_linked": False,
                "days": None,
                "ocr_confidence": 0.95,
            },
        ],
        "expected": {
            "total_billed": "55000",
            "total_likely_covered": "55000",
            "total_likely_cut": "0",
            "total_needs_checking": "0",
            "deductible_applied": "0",
            "copay_applied": "0",
            "statuses": {
                "item-1": "likely_covered",
                "item-2": "likely_covered",
                "item-3": "likely_covered",
                "item-4": "likely_covered",
                "item-5": "likely_covered",
            },
            "expected_clauses": {
                "item-1": "CL-3.1",
                "item-2": "CL-2.1",
                "item-3": "CL-2.1",
                "item-4": "CL-2.2",
                "item-5": "CL-2.2",
            },
        },
    },
    {
        "id": "bill_03_copay_deductible",
        "title": "Deductible + 10% Co-Pay Scenario",
        "subtitle": "Rs.10,000 aggregate deductible + 10% co-pay + excluded consumables",
        "badge": "Cost Sharing",
        "filename": "bill_03_copay_deductible.pdf",
        "hospital_name": "Sunrise Care Hospital (Synthetic)",
        "patient_name": "Suresh Menon",
        "patient_phone": "+91 99887 76655",
        "patient_pan": "KLMNO9012P",
        "uhid": "UHID-2026-30918",
        "admission_date": "2026-09-14",
        "discharge_date": "2026-09-16",
        "room_days": 2,
        "daily_room_rate": "5000",
        "scan_quality_score": 0.94,
        "policy_limits": {
            **BASE_POLICY_LIMITS,
            "policy_name": "Arogya Shield Senior Care Variant (Synthetic)",
            "deductible_amount": "10000",
            "copay_pct": "10",
        },
        "items": [
            {
                "id": "item-1",
                "source_page": 1,
                "description": "Standard Private Room (2 days x Rs.5,000)",
                "category": "room_rent",
                "quantity": "2",
                "unit_price": "5000",
                "billed_amount": "10000",
                "room_linked": False,
                "days": 2,
                "ocr_confidence": 0.96,
            },
            {
                "id": "item-2",
                "source_page": 1,
                "description": "Orthopaedic Surgeon Fee",
                "category": "professional_fee",
                "quantity": "1",
                "unit_price": "50000",
                "billed_amount": "50000",
                "room_linked": True,
                "days": None,
                "ocr_confidence": 0.95,
            },
            {
                "id": "item-3",
                "source_page": 1,
                "description": "In-Patient Medicines & IV Fluids",
                "category": "medicines_diagnostics",
                "quantity": "1",
                "unit_price": "15000",
                "billed_amount": "15000",
                "room_linked": False,
                "days": None,
                "ocr_confidence": 0.94,
            },
            {
                "id": "item-4",
                "source_page": 1,
                "description": "Non-Payable Consumables & Hygiene Kit",
                "category": "consumables",
                "quantity": "1",
                "unit_price": "5000",
                "billed_amount": "5000",
                "room_linked": False,
                "days": None,
                "ocr_confidence": 0.93,
            },
        ],
        "expected": {
            "total_billed": "80000",
            "total_likely_covered": "58500",
            "total_likely_cut": "21500",
            "total_needs_checking": "0",
            "deductible_applied": "10000",
            "copay_applied": "6500",
            "statuses": {
                "item-1": "likely_covered",
                "item-2": "likely_covered",
                "item-3": "likely_covered",
                "item-4": "likely_not_covered",
            },
            "expected_clauses": {
                "item-1": "CL-3.1",
                "item-2": "CL-2.1",
                "item-3": "CL-2.2",
                "item-4": "CL-5.1",
            },
        },
    },
    {
        "id": "bill_04_needs_checking",
        "title": "Ambiguous Bill: Missing Rider & Unclear Clause",
        "subtitle": "Demonstrates 'Needs Checking' safety — never guesses when uncertain",
        "badge": "Needs Checking",
        "filename": "bill_04_needs_checking.pdf",
        "hospital_name": "Metro Horizon Medical Centre (Synthetic)",
        "patient_name": "Priya Verma",
        "patient_phone": "+91 97654 32109",
        "patient_pan": "QRSTU3456V",
        "uhid": "UHID-2026-55201",
        "admission_date": "2026-11-21",
        "discharge_date": "2026-11-23",
        "room_days": 2,
        "daily_room_rate": "4000",
        "scan_quality_score": 0.92,
        "policy_limits": {
            **BASE_POLICY_LIMITS,
            "missing_fields": ["modern_treatment_rider_annexure", "genomic_assay_endorsement"],
        },
        "items": [
            {
                "id": "item-1",
                "source_page": 1,
                "description": "Twin-Sharing Room (2 days x Rs.4,000)",
                "category": "room_rent",
                "quantity": "2",
                "unit_price": "4000",
                "billed_amount": "8000",
                "room_linked": False,
                "days": 2,
                "ocr_confidence": 0.96,
            },
            {
                "id": "item-2",
                "source_page": 1,
                "description": "Specialist Consultation Fee",
                "category": "professional_fee",
                "quantity": "1",
                "unit_price": "4000",
                "billed_amount": "4000",
                "room_linked": True,
                "days": None,
                "ocr_confidence": 0.95,
            },
            {
                "id": "item-3",
                "source_page": 1,
                "description": "Robotic-Assisted Procedure Add-on",
                "category": "modern_treatment",
                "quantity": "1",
                "unit_price": "85000",
                "billed_amount": "85000",
                "room_linked": False,
                "days": None,
                "ocr_confidence": 0.89,
            },
            {
                "id": "item-4",
                "source_page": 1,
                "description": "Experimental Gene Expression Assay",
                "category": "unknown",
                "quantity": "1",
                "unit_price": "18000",
                "billed_amount": "18000",
                "room_linked": False,
                "days": None,
                "ocr_confidence": 0.84,
            },
        ],
        "expected": {
            "total_billed": "115000",
            "total_likely_covered": "12000",
            "total_likely_cut": "0",
            "total_needs_checking": "103000",
            "deductible_applied": "0",
            "copay_applied": "0",
            "statuses": {
                "item-1": "likely_covered",
                "item-2": "likely_covered",
                "item-3": "needs_checking",
                "item-4": "needs_checking",
            },
            "expected_clauses": {
                "item-1": "CL-3.1",
                "item-2": "CL-2.1",
                "item-3": "CL-7.1",
                "item-4": None,
            },
        },
    },
    {
        "id": "bill_05_mixed_icu_proportionate",
        "title": "Complex Stay: ICU + Ward + Exempt Implant",
        "subtitle": "Room & ICU caps + 5/10 proportionate cut + fixed-cost stent kept safe",
        "badge": "Complex Case",
        "filename": "bill_05_mixed_icu_proportionate.pdf",
        "hospital_name": "HeartLine Institute (Synthetic)",
        "patient_name": "Vikram Rao",
        "patient_phone": "+91 90123 45678",
        "patient_pan": "WXYZB7890C",
        "uhid": "UHID-2026-77310",
        "admission_date": "2026-12-01",
        "discharge_date": "2026-12-05",
        "room_days": 3,
        "daily_room_rate": "10000",
        "scan_quality_score": 0.91,
        "policy_limits": {**BASE_POLICY_LIMITS},
        "items": [
            {
                "id": "item-1",
                "source_page": 1,
                "description": "Single Private Room (3 days x Rs.10,000)",
                "category": "room_rent",
                "quantity": "3",
                "unit_price": "10000",
                "billed_amount": "30000",
                "room_linked": False,
                "days": 3,
                "ocr_confidence": 0.95,
            },
            {
                "id": "item-2",
                "source_page": 1,
                "description": "ICU Bed Charges (1 day x Rs.12,000)",
                "category": "icu",
                "quantity": "1",
                "unit_price": "12000",
                "billed_amount": "12000",
                "room_linked": False,
                "days": 1,
                "ocr_confidence": 0.94,
            },
            {
                "id": "item-3",
                "source_page": 1,
                "description": "Cardiothoracic Surgeon Fee",
                "category": "professional_fee",
                "quantity": "1",
                "unit_price": "60000",
                "billed_amount": "60000",
                "room_linked": True,
                "days": None,
                "ocr_confidence": 0.95,
            },
            {
                "id": "item-4",
                "source_page": 1,
                "description": "Operation Theatre Charges",
                "category": "professional_fee",
                "quantity": "1",
                "unit_price": "20000",
                "billed_amount": "20000",
                "room_linked": True,
                "days": None,
                "ocr_confidence": 0.93,
            },
            {
                "id": "item-5",
                "source_page": 1,
                "description": "Cardiac Stent Implant (Fixed MRP)",
                "category": "implant",
                "quantity": "1",
                "unit_price": "40000",
                "billed_amount": "40000",
                "room_linked": False,
                "days": None,
                "ocr_confidence": 0.96,
            },
            {
                "id": "item-6",
                "source_page": 1,
                "description": "PPE Kit, Gloves & Disposable Syringes",
                "category": "consumables",
                "quantity": "1",
                "unit_price": "8000",
                "billed_amount": "8000",
                "room_linked": False,
                "days": None,
                "ocr_confidence": 0.90,
            },
        ],
        "expected": {
            "total_billed": "170000",
            "total_likely_covered": "105000",
            "total_likely_cut": "65000",
            "total_needs_checking": "0",
            "deductible_applied": "0",
            "copay_applied": "0",
            "statuses": {
                "item-1": "likely_not_covered",
                "item-2": "likely_not_covered",
                "item-3": "likely_not_covered",
                "item-4": "likely_not_covered",
                "item-5": "likely_covered",
                "item-6": "likely_not_covered",
            },
            "expected_clauses": {
                "item-1": "CL-3.1",
                "item-2": "CL-3.4",
                "item-3": "CL-3.2",
                "item-4": "CL-3.2",
                "item-5": "CL-3.3",
                "item-6": "CL-5.1",
            },
        },
    },
]


def build_policy_wording_pdf() -> None:
    pages_by_num: dict[int, list[tuple[str, int, bool, int]]] = {}
    for p in range(1, 7):
        pages_by_num[p] = []

    pages_by_num[1].extend([
        ("AROGYA SHIELD RETAIL HEALTH INSURANCE POLICY", 16, True, 24),
        ("Policy Wording Document (Synthetic Demo Edition - English)", 11, False, 18),
        ("---", 10, False, 14),
        ("Insurer: SampleCare General Insurance Co. Ltd.", 10, True, 16),
        ("Product Code: DEMO-HLTH-2026-V1", 10, False, 18),
        ("Important Notice: This is a fictional policy created solely for the Anatyx", 9, False, 13),
        ("software demonstration. It does not represent any real insurer or contract.", 9, False, 20),
    ])

    for clause in POLICY_CLAUSES:
        p = clause["page_number"]
        pages_by_num[p].append((f"{clause['clause_code']}  {clause['title']}", 12, True, 18))
        pages_by_num[p].extend(wrap_lines(clause["text"], width=86, size=10, bold=False, lead=14))
        pages_by_num[p].append(("", 10, False, 14))

    write_pdf(POLICIES_DIR / "arogya_shield_wording.pdf", [pages_by_num[i] for i in range(1, 7)])


def build_policy_schedule_pdf() -> None:
    page = [
        ("POLICY SCHEDULE - AROGYA SHIELD (SYNTHETIC)", 16, True, 24),
        ("Summary of Benefits, Caps & Cost-Sharing Terms", 11, False, 18),
        ("---", 10, False, 16),
        ("Insurer: SampleCare General Insurance Co. Ltd.", 10, True, 15),
        ("Policy Number: DEMO-POL-2026-004192", 10, False, 15),
        ("Policyholder Name: Rahul Sharma (Synthetic Demo Record)", 10, False, 15),
        ("PAN: ABCDE1234F   |   Mobile: +91 98765 43210", 10, False, 15),
        ("Policy Period: 01 Jan 2026 to 31 Dec 2026", 10, False, 20),
        ("---", 10, False, 14),
        ("BENEFIT LIMITS (BASE PLAN)", 12, True, 18),
        ("Sum Insured (Annual):                     Rs. 5,00,000", 10, False, 15),
        ("Room Rent Daily Cap (Clause CL-3.1):      Rs. 5,000 / day", 10, False, 15),
        ("ICU Daily Limit (Clause CL-3.4):          Rs. 10,000 / day", 10, False, 15),
        ("Proportionate Deduction (Clause CL-3.2):  APPLICABLE", 10, True, 15),
        ("Fixed-Cost Implants Exempt (CL-3.3):      YES (Stents, Lenses, Prostheses)", 10, False, 15),
        ("Annual Deductible (Clause CL-4.1):        Rs. 0 (Rs. 10,000 on Senior Variant)", 10, False, 15),
        ("Co-Payment (Clause CL-4.2):               0% (10% on Senior Variant)", 10, False, 15),
        ("Consumables Waiver Rider (CL-5.1):        NOT OPTED (Excluded)", 10, False, 15),
        ("Modern Treatment Rider Annexure (CL-7.1): NOT ATTACHED", 10, False, 22),
        ("---", 10, False, 14),
        ("Read with the Arogya Shield Policy Wording PDF. Missing riders or annexures", 9, False, 13),
        ("cannot be verified automatically and will be flagged as Needs Checking.", 9, False, 13),
    ]
    write_pdf(POLICIES_DIR / "arogya_shield_schedule.pdf", [page])


def build_bill_pdfs() -> None:
    for s in SCENARIOS:
        total = sum(int(item["billed_amount"]) for item in s["items"])
        lines: list[tuple[str, int, bool, int]] = [
            (s["hospital_name"].upper(), 14, True, 20),
            ("ITEMISED IN-PATIENT HOSPITAL BILL (SYNTHETIC DEMO)", 10, False, 18),
            ("---", 10, False, 14),
            (f"Patient Name: {s['patient_name']}    |    UHID: {s['uhid']}", 10, False, 15),
            (f"Phone: {s['patient_phone']}    |    PAN: {s['patient_pan']}", 10, False, 15),
            (f"Policy No: {s['policy_limits']['policy_number']}", 10, False, 15),
            (f"Admission: {s['admission_date']}    |    Discharge: {s['discharge_date']}", 10, False, 15),
            (f"Primary Room Tariff: Rs. {s['daily_room_rate']} / day ({s['room_days']} days)", 10, True, 18),
            ("---", 10, False, 14),
            ("ITEM DESCRIPTION                                    QTY      RATE       AMOUNT (Rs.)", 9, True, 16),
            ("---", 10, False, 12),
        ]
        for item in s["items"]:
            desc = item["description"][:48].ljust(49)
            qty = str(item["quantity"]).rjust(3)
            rate = f"{int(item['unit_price']):,}".rjust(10)
            amt = f"{int(item['billed_amount']):,}".rjust(13)
            lines.append((f"{desc} {qty} {rate} {amt}", 9, False, 16))
        lines.extend([
            ("---", 10, False, 14),
            (f"TOTAL BILLED AMOUNT: Rs. {total:,}", 12, True, 22),
            ("---", 10, False, 16),
            ("NOTE: All names, IDs, phones, PANs, hospitals, and amounts are completely", 9, False, 13),
            ("synthetic and generated for Anatyx testing and demonstration.", 9, False, 13),
        ])
        if s["policy_limits"].get("missing_fields"):
            lines.extend([
                ("", 9, False, 10),
                ("Policy Note: Optional rider annexures are NOT included in this packet:", 9, True, 13),
                (", ".join(s["policy_limits"]["missing_fields"]), 9, False, 13),
            ])
        write_pdf(BILLS_DIR / s["filename"], [lines])


def write_golden_json() -> None:
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    (GOLDEN_DIR / "policy_clauses.json").write_text(
        json.dumps(POLICY_CLAUSES, indent=2), encoding="utf-8"
    )
    (GOLDEN_DIR / "ground_truth.json").write_text(
        json.dumps(
            {
                "policy_name": BASE_POLICY_LIMITS["policy_name"],
                "wording_pdf": "sample_data/policies/arogya_shield_wording.pdf",
                "schedule_pdf": "sample_data/policies/arogya_shield_schedule.pdf",
                "scenarios": SCENARIOS,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def main() -> None:
    build_policy_wording_pdf()
    build_policy_schedule_pdf()
    build_bill_pdfs()
    write_golden_json()
    print("Generated Anatyx synthetic sample dataset:")
    print(f"  - {POLICIES_DIR / 'arogya_shield_wording.pdf'} (6 pages, {len(POLICY_CLAUSES)} clauses)")
    print(f"  - {POLICIES_DIR / 'arogya_shield_schedule.pdf'} (1 page)")
    print(f"  - {len(SCENARIOS)} bill PDFs in {BILLS_DIR}")
    print(f"  - {GOLDEN_DIR / 'policy_clauses.json'}")
    print(f"  - {GOLDEN_DIR / 'ground_truth.json'}")


if __name__ == "__main__":
    main()
