"""Anatyx FastAPI Application.

Routes:
- GET    /api/health
- GET    /api/samples
- POST   /api/samples/{sample_id}/load
- POST   /api/cases                 (upload docs + consent + scan gate + PII mask)
- GET    /api/cases/{case_id}
- PUT    /api/cases/{case_id}/review (Step 3 human confirm -> hybrid RAG + rules engine)
- GET    /api/cases/{case_id}/results
- POST   /api/cases/{case_id}/letter
- DELETE /api/cases/{case_id}       (one-click Delete Data)
- POST   /api/pii/preview           (live PII redaction tester)
- POST   /api/pilots                (Hospital, Agent, Employer pilot inquiries)
"""

from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.core.clause_search import match_clauses_for_bill
from app.core.gemini_client import (
    extract_bill_items_with_gemini,
    extract_policy_limits_with_gemini,
    gemini_enabled,
)
from app.core.letter_generator import generate_letter
from app.core.ocr_pipeline import check_scan_quality, extract_text_from_pdf
from app.core.pii_masker import mask_pii
from app.core.rules_engine import evaluate_bill
from app.db.store import store
from app.models.schemas import (
    LetterRequest,
    PiiPreviewRequest,
    PilotInquiryRequest,
    ReviewSubmitRequest,
)


app = FastAPI(
    title="Anatyx Insurance Bill Coverage Assistant API",
    version="0.1.0",
    description=(
        "Startup MVP API for checking hospital bills against health insurance policies "
        "with deterministic Python math, hybrid clause retrieval, and mandatory PII masking."
    ),
)

allowed_origins = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _evaluate_and_save(case_id: str, case_record: dict[str, Any]) -> dict[str, Any]:
    limits = case_record["policy_limits"]
    items = case_record["bill_items"]
    daily_rate = case_record.get("daily_room_rate")
    clauses = store.list_clauses()

    matched = match_clauses_for_bill(
        bill_items=items,
        clauses=clauses,
        policy_limits=limits,
        daily_room_rate=float(daily_rate) if daily_rate else None,
    )
    evaluation = evaluate_bill(
        policy_limits=limits,
        bill_items=items,
        matched_clauses=matched,
        daily_room_rate=daily_rate,
    )
    store.update_case(
        case_id,
        {"evaluation": evaluation, "status": "completed"},
        event="evaluated",
    )
    return evaluation


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "anatyx-backend",
        "gemini_live": gemini_enabled(),
        "clause_count": len(store.list_clauses()),
        "sample_count": len(store.list_scenarios()),
    }


@app.get("/api/samples")
def list_samples() -> list[dict[str, Any]]:
    return [
        {
            "id": s["id"],
            "title": s["title"],
            "subtitle": s["subtitle"],
            "badge": s["badge"],
            "hospital_name": s["hospital_name"],
            "item_count": len(s["items"]),
            "total_billed": s["expected"]["total_billed"],
            "total_likely_covered": s["expected"]["total_likely_covered"],
            "total_likely_cut": s["expected"]["total_likely_cut"],
            "total_needs_checking": s["expected"]["total_needs_checking"],
        }
        for s in store.list_scenarios()
    ]


@app.post("/api/samples/{sample_id}/load")
def load_sample_case(sample_id: str) -> dict[str, Any]:
    scenario = store.get_scenario(sample_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Sample bill not found.")

    redaction = mask_pii(
        f"Patient Name: {scenario['patient_name']} | Phone: {scenario['patient_phone']} "
        f"| PAN: {scenario['patient_pan']} | UHID: {scenario['uhid']} | "
        f"Policy No: {scenario['policy_limits']['policy_number']}",
        extra_names=[scenario["patient_name"]],
    )

    record = store.create_case(
        {
            "is_sample": True,
            "sample_id": scenario["id"],
            "title": scenario["title"],
            "consent_ack": True,
            "hospital_name": scenario["hospital_name"],
            "patient_name": scenario["patient_name"],
            "uhid": scenario["uhid"],
            "admission_date": scenario["admission_date"],
            "discharge_date": scenario["discharge_date"],
            "daily_room_rate": scenario["daily_room_rate"],
            "policy_limits": dict(scenario["policy_limits"]),
            "bill_items": [dict(i) for i in scenario["items"]],
            "verified_by_user": False,
            "pii_redactions": redaction.counts_by_type,
            "masked_sample_preview": redaction.masked_text,
            "quality_gate": {
                "readable": True,
                "quality_score": scenario["scan_quality_score"],
                "message": "Synthetic demo bill verified and ready for review.",
            },
            "evaluation": None,
            "letter": None,
        }
    )
    # Pre-evaluate so user can either review in Step 3 OR jump straight to results
    _evaluate_and_save(record["id"], record)
    store.update_case(record["id"], {"status": "review"})
    return store.get_case(record["id"])  # type: ignore[return-value]


@app.post("/api/cases")
async def create_uploaded_case(
    consent: bool = Form(...),
    policy_wording: UploadFile | None = File(default=None),
    policy_schedule: UploadFile | None = File(default=None),
    hospital_bill: UploadFile | None = File(default=None),
    simulate_blurry_scan: bool = Form(default=False),
) -> dict[str, Any]:
    if not consent:
        raise HTTPException(
            status_code=400,
            detail="Explicit data-use consent is required before processing documents.",
        )
    if not hospital_bill:
        raise HTTPException(
            status_code=400,
            detail="Please upload an itemised hospital bill PDF or image.",
        )

    bill_bytes = await hospital_bill.read()
    if len(bill_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File size exceeds 15 MB demo limit.")

    pages, quality, engine = extract_text_from_pdf(bill_bytes)
    if simulate_blurry_scan:
        quality = 0.25
    quality_gate = check_scan_quality(quality, pages)
    if not quality_gate["readable"]:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "unreadable_scan",
                "message": quality_gate["message"],
                "quality_score": quality_gate["quality_score"],
            },
        )

    raw_bill_text = "\n".join(pages)
    bill_extract = extract_bill_items_with_gemini(raw_bill_text)

    missing_fields: list[str] = []
    limits_dict: dict[str, Any] = {
        "policy_name": "Uploaded Policy (Please confirm limits in Step 3)",
        "insurer_name": "Insurer / TPA",
        "policy_number": "PENDING-REVIEW",
        "sum_insured": "500000",
        "room_rent_daily_cap": "5000",
        "icu_daily_cap": "10000",
        "proportionate_deduction_applies": True,
        "deductible_amount": "0",
        "copay_pct": "0",
        "excluded_categories": ["consumables"],
        "consumables_rider_active": False,
        "missing_fields": [],
    }
    if not policy_schedule:
        missing_fields.append("policy_schedule_not_uploaded")
    else:
        sched_bytes = await policy_schedule.read()
        sched_pages, _, _ = extract_text_from_pdf(sched_bytes)
        sched_extract = extract_policy_limits_with_gemini("\n".join(sched_pages))
        if sched_extract.get("limits"):
            limits_dict.update(
                {k: v for k, v in sched_extract["limits"].items() if v is not None}
            )
    if not policy_wording:
        missing_fields.append("policy_wording_not_uploaded")
    limits_dict["missing_fields"] = list(
        set(limits_dict.get("missing_fields", []) + missing_fields)
    )

    items = bill_extract.get("items") or [
        {
            "id": "item-1",
            "source_page": 1,
            "description": "Uploaded Room Rent — please verify qty & daily rate",
            "category": "room_rent",
            "quantity": "1",
            "unit_price": "5000",
            "billed_amount": "5000",
            "room_linked": False,
            "days": 1,
            "ocr_confidence": 0.72,
        }
    ]
    # Normalize IDs
    for idx, item in enumerate(items, start=1):
        item.setdefault("id", f"item-{idx}")
        item.setdefault("source_page", 1)
        item.setdefault("ocr_confidence", 0.85)

    redaction = mask_pii(raw_bill_text)
    record = store.create_case(
        {
            "is_sample": False,
            "sample_id": None,
            "title": f"Uploaded Bill ({hospital_bill.filename})",
            "consent_ack": True,
            "hospital_name": "Uploaded Hospital Bill",
            "patient_name": "[Redacted Patient]",
            "uhid": "[Redacted UHID]",
            "daily_room_rate": bill_extract.get("daily_room_rate"),
            "policy_limits": limits_dict,
            "bill_items": items,
            "verified_by_user": False,
            "pii_redactions": redaction.counts_by_type,
            "masked_sample_preview": redaction.masked_text[:600],
            "quality_gate": {**quality_gate, "engine": engine},
            "evaluation": None,
            "letter": None,
        }
    )
    return record


@app.get("/api/cases/{case_id}")
def get_case(case_id: str) -> dict[str, Any]:
    record = store.get_case(case_id)
    if not record:
        raise HTTPException(status_code=404, detail="Case not found or already deleted.")
    return record


@app.put("/api/cases/{case_id}/review")
def submit_review(case_id: str, payload: ReviewSubmitRequest) -> dict[str, Any]:
    record = store.get_case(case_id)
    if not record:
        raise HTTPException(status_code=404, detail="Case not found.")

    limits = payload.policy_limits.model_dump()
    items = [item.model_dump() for item in payload.bill_items]
    store.update_case(
        case_id,
        {
            "policy_limits": limits,
            "bill_items": items,
            "daily_room_rate": payload.daily_room_rate,
            "verified_by_user": payload.verified_by_user,
        },
        event="reviewed_by_user",
    )
    updated = store.get_case(case_id)
    assert updated is not None
    evaluation = _evaluate_and_save(case_id, updated)
    return {
        "case_id": case_id,
        "status": "completed",
        "verified_by_user": payload.verified_by_user,
        "evaluation": evaluation,
    }


@app.get("/api/cases/{case_id}/results")
def get_results(case_id: str) -> dict[str, Any]:
    record = store.get_case(case_id)
    if not record:
        raise HTTPException(status_code=404, detail="Case not found or already deleted.")
    if not record.get("evaluation"):
        _evaluate_and_save(case_id, record)
        record = store.get_case(case_id)
        assert record is not None
    return {
        "case_id": record["id"],
        "title": record.get("title"),
        "hospital_name": record.get("hospital_name"),
        "is_sample": record.get("is_sample", False),
        "verified_by_user": record.get("verified_by_user", False),
        "pii_redactions": record.get("pii_redactions", {}),
        "policy_limits": record.get("policy_limits", {}),
        "evaluation": record["evaluation"],
    }


@app.post("/api/cases/{case_id}/letter")
def build_letter(case_id: str, payload: LetterRequest) -> dict[str, Any]:
    record = store.get_case(case_id)
    if not record:
        raise HTTPException(status_code=404, detail="Case not found.")
    if not record.get("evaluation"):
        _evaluate_and_save(case_id, record)
        record = store.get_case(case_id)
        assert record is not None

    letter = generate_letter(
        case_meta={
            "patient_name": record.get("patient_name", "[Patient Name]"),
            "hospital_name": record.get("hospital_name", "[Hospital Name]"),
            "uhid": record.get("uhid", "[UHID]"),
        },
        policy_limits=record["policy_limits"],
        evaluation=record["evaluation"],
        letter_type=payload.letter_type,
    )
    store.update_case(case_id, {"letter": letter}, event="letter_generated")
    return letter


@app.delete("/api/cases/{case_id}")
def delete_case(case_id: str) -> dict[str, Any]:
    deleted = store.delete_case(case_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Case not found or already deleted.")
    return {
        "deleted": True,
        "case_id": case_id,
        "message": "Your case data, extracted items, verdicts, and drafts were permanently deleted.",
    }


@app.post("/api/pii/preview")
def preview_pii_masking(payload: PiiPreviewRequest) -> dict[str, Any]:
    res = mask_pii(payload.text, extra_names=payload.extra_names)
    return {
        "masked_text": res.masked_text,
        "counts_by_type": res.counts_by_type,
        "total_redactions": res.total_redactions,
    }


@app.post("/api/pilots")
def submit_pilot_inquiry(payload: PilotInquiryRequest) -> dict[str, Any]:
    entry = store.add_pilot_inquiry(payload.model_dump())
    return {
        "received": True,
        "id": entry["id"],
        "persona": entry["persona"],
        "message": "Thanks! Our founder team will reach out for a quick pilot walkthrough.",
    }
