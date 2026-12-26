"""Generate a ready-to-upload synthetic test pack for Anatyx upload testing.

Creates in `sample_data/upload_test_pack/`:
  1. 1_policy_wording_mediplus_synthetic.pdf   (2-page Policy Wording PDF)
  2. 2_policy_schedule_mediplus_synthetic.pdf  (1-page Policy Schedule PDF)
  3. 3_hospital_bill_mediplus_synthetic.pdf    (1-page Itemised Hospital Bill PDF, exact total Rs. 1,10,000)
  4. 4_insurer_deduction_sheet_synthetic.csv   (CSV for Settlement Comparison testing)

All names, policy numbers, PAN, Aadhaar, ABHA, phone numbers, and amounts are
100% synthetic demo data created solely for software testing.
"""

from __future__ import annotations

from pathlib import Path


def _pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_pdf(pages: list[list[str]]) -> bytes:
    """Create a valid multi-page Helvetica PDF using only the Python stdlib."""
    objects: list[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    catalog_id = add_obj(b"")  # placeholder
    pages_id = add_obj(b"")    # placeholder
    font_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    font_bold_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

    page_ids: list[int] = []
    for lines in pages:
        cmds: list[str] = ["BT", "/F2 11 Tf", "50 790 Td"]
        for idx, line in enumerate(lines):
            if idx == 0:
                cmds.append(f"/F2 12 Tf ({_pdf_escape(line)}) Tj")
                cmds.append("/F1 9.5 Tf")
            elif line.startswith(("CL-", "BENEFIT ", "PATIENT ", "ITEM ", "SECTION ", "TOTAL", "IMPORTANT")):
                cmds.append("0 -14 Td")
                cmds.append(f"/F2 9.5 Tf ({_pdf_escape(line)}) Tj")
                cmds.append("/F1 9 Tf")
            else:
                cmds.append("0 -12.5 Td")
                cmds.append(f"({_pdf_escape(line)}) Tj")
        cmds.append("ET")
        stream_data = "\n".join(cmds).encode("latin-1", errors="replace")
        content_id = add_obj(
            f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream"
        )
        page_id = add_obj(
            (
                f"<< /Type /Page /Parent {pages_id} 0 R "
                f"/MediaBox [0 0 595 842] "
                f"/Resources << /Font << /F1 {font_id} 0 R /F2 {font_bold_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("ascii")
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")
    objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii")

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for obj_num, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{obj_num} 0 obj\n".encode("ascii"))
        out.extend(body)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


WORDING_PAGES = [
    [
        "MEDIPLUS CARE SYNTHETIC HEALTH INSURANCE POLICY - WORDING",
        "IMPORTANT: Synthetic demo policy for Anatyx testing only. Not a real contract.",
        "Insurer: SampleCare General Insurance Co. Ltd. | Product: MEDIPLUS-TEST-2026",
        "",
        "CL-1.1  Sum Insured Limit",
        "The total aggregate liability of the Company during the policy period shall not",
        "exceed the Sum Insured or remaining Sum Insured shown on the Policy Schedule.",
        "",
        "CL-2.1  In-Patient Surgeon, Anaesthetist & OT Fees",
        "Reasonable fees for Surgeons, Anaesthetists, Consultants, and Operation Theatre",
        "charges for an admissible in-patient hospitalisation are covered as per policy.",
        "",
        "CL-2.2  In-Patient Medicines, Diagnostics & Nursing",
        "Prescribed in-patient medicines, pharmacy drugs, pathology, imaging, and routine",
        "nursing care are admissible up to the remaining Sum Insured.",
        "",
        "CL-3.1  Room Rent Daily Cap",
        "Room rent including boarding charges is capped at the daily room limit stated in",
        "the Policy Schedule (Rs. 5,000 per day). Excess room rent is borne by the insured.",
        "",
        "CL-3.2  Proportionate Deduction for Higher Room Category",
        "If the insured occupies a room with a daily tariff exceeding the eligible room",
        "rent limit, associated medical expenses billed at room-category differential",
        "rates are payable strictly in the ratio (Eligible Room Cap / Actual Daily Room Rate).",
        "",
        "CL-3.3  Items Exempt from Proportionate Deduction",
        "Fixed-MRP medical implants including cardiac stents, intraocular lenses, and",
        "orthopaedic prostheses are exempt from proportionate deduction.",
        "",
        "CL-3.4  Intensive Care Unit (ICU) Daily Cap",
        "ICU and ICCU bed charges are capped at Rs. 10,000 per day per the Policy Schedule.",
    ],
    [
        "MEDIPLUS CARE SYNTHETIC POLICY WORDING - PAGE 2",
        "Insurer: SampleCare General Insurance Co. Ltd. | Product: MEDIPLUS-TEST-2026",
        "",
        "CL-4.1  Annual Aggregate Deductible",
        "A deductible amount as stated in the Policy Schedule shall be deducted once per",
        "policy year from eligible claim expenses before calculating net payout.",
        "",
        "CL-4.2  Co-Payment Percentage",
        "Where applicable on the Policy Schedule, the insured shall bear the stated",
        "co-payment percentage of admissible claim expenses.",
        "",
        "CL-5.1  Exclusion: Non-Payable Consumables",
        "Single-use consumables including PPE kits, gloves, syringes, cotton, gauze, and",
        "hygiene kits are excluded unless a Consumables Waiver Rider is active.",
        "",
        "CL-6.1  Disease-Wise Sub-Limit for Cataract",
        "Cataract treatment is subject to a disease-wise sub-limit of Rs. 40,000 per eye",
        "unless a higher limit is endorsed on the Policy Schedule.",
        "",
        "CL-6.2  Waiting Period for Specified Conditions",
        "Specified procedures such as hernia, cataract, and joint replacement carry a",
        "24-month waiting period from continuous policy inception.",
        "",
        "CL-6.3  Pre-Existing Condition Waiting Period",
        "Declared pre-existing conditions (PED) such as diabetes or hypertension are",
        "subject to a 36-month waiting period before admissibility.",
        "",
        "CL-6.4  Agreed Hospital Package Rates",
        "Where an agreed package rate exists for a listed procedure, admissible expenses",
        "shall not exceed the contracted package rate.",
        "",
        "CL-7.1  Modern & Robotic Treatments (Optional Rider)",
        "Robotic-assisted surgeries and modern treatments are payable only up to the",
        "sub-limit shown in an attached optional rider annexure.",
    ],
]

SCHEDULE_PAGES = [
    [
        "MEDIPLUS CARE POLICY SCHEDULE (SYNTHETIC TEST DOCUMENT)",
        "IMPORTANT: Fictional demo schedule for Anatyx testing. Zero real patient data.",
        "Insurer: SampleCare General Insurance Co. Ltd.",
        "Policy No: DEMO-POL-2026-990145",
        "Policy Period: 01 Jan 2026 to 31 Dec 2026 (Policy Tenure: 18 months continuous)",
        "",
        "PATIENT & POLICYHOLDER DETAILS (SYNTHETIC)",
        "Policyholder Name: Meera Krishnan",
        "Patient Name: Meera Krishnan",
        "Phone: +91 98400 12345 | Email: meera.demo@example.com",
        "PAN: ZYXWV9876K | Aadhaar: 3456 7890 1234 | ABHA: 14-2233-4455-6677",
        "UHID: UHID-2026-77120 | IFSC: HDFC0004321",
        "Address: 18 Anna Nagar East, Chennai | Pincode: 600102",
        "DOB: 1984-08-21",
        "",
        "BENEFIT LIMITS, CAPS & RIDERS",
        "Sum Insured (Annual):                         Rs. 5,00,000",
        "Remaining Sum Insured:                        Rs. 4,50,000",
        "Room Rent Daily Cap (CL-3.1):                 Rs. 5,000 / day",
        "ICU Daily Cap (CL-3.4):                       Rs. 10,000 / day",
        "Proportionate Deduction (CL-3.2):             YES (Applicable above room cap)",
        "Annual Aggregate Deductible (CL-4.1):         Rs. 10,000",
        "Co-Payment Percentage (CL-4.2):               10%",
        "Consumables Waiver Rider:                     INACTIVE (Excluded per CL-5.1)",
        "Modern Treatment Rider Annexure:              NOT ATTACHED",
        "Cataract Disease Sub-Limit (CL-6.1):          Rs. 40,000 per eye",
        "Pre-Existing Condition (PED) Waiting Period:  36 months (Declared: None)",
        "Specified Disease Waiting Period (CL-6.2):    24 months (Cataract, Hernia)",
    ],
]

BILL_PAGES = [
    [
        "APOLLO DEMO MULTISPECIALITY HOSPITAL (SYNTHETIC)",
        "ITEMISED IN-PATIENT HOSPITAL BILL - FOR SOFTWARE TESTING ONLY",
        "Patient Name: Meera Krishnan | UHID: UHID-2026-77120",
        "Phone: +91 98400 12345 | PAN: ZYXWV9876K | Email: meera.demo@example.com",
        "Policy No: DEMO-POL-2026-990145 | Treating Dr. Suresh Nair",
        "Admission: 2026-12-10 | Discharge: 2026-12-13 (3 days)",
        "Diagnosis: Coronary Angioplasty (Synthetic Test Case)",
        "Primary Room Tariff: Rs. 8,000 / day (Deluxe Private Room)",
        "",
        "ITEM DESCRIPTION                              QTY     RATE (Rs.)    AMOUNT (Rs.)",
        "--------------------------------------------------------------------------------",
        "1. Deluxe Private Room Rent (3 days)           3        8,000          24,000",
        "2. Surgeon Fee (Cardiology Procedure)          1       40,000          40,000",
        "3. Anaesthetist Fee                            1       10,000          10,000",
        "4. In-Patient Medicines & Diagnostics          1       12,000          12,000",
        "5. Cardiac Stent Implant (Fixed MRP)           1       18,000          18,000",
        "6. Non-Payable Consumables, PPE & Gloves       1        6,000           6,000",
        "--------------------------------------------------------------------------------",
        "TOTAL BILLED AMOUNT (PRINTED GRAND TOTAL):                        Rs. 1,10,000",
        "Less: Advance Paid at Admission:                                  Rs.   10,000",
        "Net Balance Displayed:                                            Rs. 1,00,000",
        "",
        "NOTES:",
        "- Line items 2 & 3 are billed at room-category differential rates (room-linked).",
        "- Line item 5 is a fixed-MRP medical implant exempt from proportionate cuts.",
        "- Check sum: 24,000 + 40,000 + 10,000 + 12,000 + 18,000 + 6,000 = 1,10,000.",
    ],
]

SETTLEMENT_CSV = """description,billed,deducted,reason
Deluxe Private Room Rent (3 days),24000,9000,Room rent capped at Rs 5000/day (CL-3.1)
Surgeon Fee (Cardiology Procedure),40000,15000,Proportionate deduction 5/8 (CL-3.2)
Anaesthetist Fee,10000,3750,Proportionate deduction 5/8 (CL-3.2)
In-Patient Medicines & Diagnostics,12000,0,Admissible under CL-2.2
Cardiac Stent Implant (Fixed MRP),18000,6750,Proportionate deduction wrongly applied to implant
Non-Payable Consumables PPE & Gloves,6000,6000,Excluded non-payable consumables (CL-5.1)
"""


def main() -> None:
    out_dir = Path(__file__).resolve().parent / "upload_test_pack"
    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "1_policy_wording_mediplus_synthetic.pdf").write_bytes(_build_pdf(WORDING_PAGES))
    (out_dir / "2_policy_schedule_mediplus_synthetic.pdf").write_bytes(_build_pdf(SCHEDULE_PAGES))
    (out_dir / "3_hospital_bill_mediplus_synthetic.pdf").write_bytes(_build_pdf(BILL_PAGES))
    (out_dir / "4_insurer_deduction_sheet_synthetic.csv").write_text(SETTLEMENT_CSV, encoding="utf-8")

    print(f"Generated upload test pack in {out_dir}")
    for p in sorted(out_dir.iterdir()):
        print(f"  - {p.name} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
