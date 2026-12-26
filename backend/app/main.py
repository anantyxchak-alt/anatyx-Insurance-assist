"""Anatyx FastAPI Application.

Routes:
- GET    /api/health
- POST   /api/auth/register
- POST   /api/auth/login
- POST   /api/auth/logout
- GET    /api/auth/me
- GET    /api/samples
- POST   /api/samples/{sample_id}/load   (auth required)
- GET    /api/cases                      (auth required; lists own cases)
- POST   /api/cases                      (auth required; upload docs + consent + scan gate + PII mask + policy clause parse)
- GET    /api/cases/{case_id}            (auth + ownership required)
- PUT    /api/cases/{case_id}/review     (auth + ownership required; human confirm -> rules engine)
- GET    /api/cases/{case_id}/results    (auth + ownership required)
- POST   /api/cases/{case_id}/letter     (auth + ownership required)
- DELETE /api/cases/{case_id}            (auth + ownership required; cascading Delete Data)
- POST   /api/pii/preview                (live PII redaction tester)
- POST   /api/pilots                     (Hospital, Agent, Employer pilot inquiries)
"""

from __future__ import annotations

import os
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware

from app.core.auth import (
    SESSION_COOKIE_NAME,
    TOKEN_TTL_SECONDS,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.core.clause_search import match_clauses_for_bill
from app.core.gemini_client import (
    extract_bill_items_with_gemini,
    extract_policy_limits_with_gemini,
    gemini_enabled,
)
from app.core.letter_generator import generate_letter
from app.core.ocr_pipeline import check_scan_quality, extract_text_from_pdf
from app.core.pii_masker import mask_pii
from app.core.policy_parser import parse_policy_wording_into_clauses
from app.core.rules_engine import evaluate_bill
from app.db.store import store
from app.models.schemas import (
    AuthResponse,
    LetterRequest,
    LoginRequest,
    PiiPreviewRequest,
    PilotInquiryRequest,
    RegisterRequest,
    ReviewSubmitRequest,
    UserOut,
)


app = FastAPI(
    title="Anatyx Insurance Bill Coverage Assistant API",
    version="0.2.0",
    description=(
        "API for checking hospital bills against health insurance policies "
        "with deterministic Python math, policy clause parsing, mandatory PII masking, "
        "authentication, and relational SQL persistence."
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


def _set_session_cookie(response: Response, token: str) -> None:
    is_prod = os.getenv("ENV", "development").lower() == "production"
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        max_age=TOKEN_TTL_SECONDS,
        path="/",
    )


def _get_owned_case_or_404(case_id: str, user: dict[str, Any]) -> dict[str, Any]:
    record = store.get_case(case_id)
    if not record:
        raise HTTPException(status_code=404, detail="Case not found or already deleted.")
    if record.get("user_id") and record["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="You do not have access to this case.")
    return record


def _evaluate_and_save(case_id: str, case_record: dict[str, Any]) -> dict[str, Any]:
    limits = case_record["policy_limits"]
    items = case_record["bill_items"]
    daily_rate = case_record.get("daily_room_rate")
    clauses = store.get_case_clauses(case_id)

    matched = match_clauses_for_bill(
        bill_items=items,
        clauses=clauses,
        policy_limits=limits,
        daily_room_rate=float(daily_rate) if daily_rate else None,
    )
    try:
        evaluation = evaluate_bill(
            policy_limits=limits,
            bill_items=items,
            matched_clauses=matched,
            daily_room_rate=daily_rate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    store.update_case(
        case_id,
        {"evaluation": evaluation, "status": "completed"},
        event="evaluated",
    )
    return evaluation


# ----------------------------------------------------------------------
# Health & Auth
# ----------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "anatyx-backend",
        "db_backend": store.backend,
        "gemini_live": gemini_enabled(),
        "clause_count": len(store.list_clauses()),
        "sample_count": len(store.list_scenarios()),
    }


@app.post("/api/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, response: Response) -> AuthResponse:
    existing = store.get_user_by_email(payload.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    user = store.create_user(
        email=payload.email,
        password_hash=hash_password(payload.password),
        name=payload.name,
        role=payload.role,
    )
    token = create_access_token(user)
    _set_session_cookie(response, token)
    return AuthResponse(access_token=token, user=UserOut(**{k: user[k] for k in ("id", "email", "name", "role")}))


@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, response: Response) -> AuthResponse:
    user = store.get_user_by_email(payload.email)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(user)
    _set_session_cookie(response, token)
    return AuthResponse(access_token=token, user=UserOut(**{k: user[k] for k in ("id", "email", "name", "role")}))


@app.post("/api/auth/logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"logged_out": True}


@app.get("/api/auth/me", response_model=UserOut)
def me(user: dict[str, Any] = Depends(get_current_user)) -> UserOut:
    return UserOut(**user)


# ----------------------------------------------------------------------
# Samples (read-only metadata public; loading into a case requires auth)
# ----------------------------------------------------------------------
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
def load_sample_case(
    sample_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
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
            "user_id": user["id"],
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
            "clause_source": "demo_policy_only",
            "clause_source_message": (
                "Synthetic demo bill evaluated against the Arogya Shield demo policy."
            ),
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
    _evaluate_and_save(record["id"], record)
    updated = store.update_case(record["id"], {"status": "review"})
    assert updated is not None
    return updated


# ----------------------------------------------------------------------
# Cases (auth + ownership enforced)
# ----------------------------------------------------------------------
@app.get("/api/cases")
def list_my_cases(user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    return store.list_cases_for_user(user["id"])


@app.post("/api/cases")
async def create_uploaded_case(
    consent: bool = Form(...),
    policy_wording: UploadFile | None = File(default=None),
    policy_schedule: UploadFile | None = File(default=None),
    hospital_bill: UploadFile | None = File(default=None),
    simulate_blurry_scan: bool = Form(default=False),
    user: dict[str, Any] = Depends(get_current_user),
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
        raise HTTPException(status_code=413, detail="File size exceeds 15 MB limit.")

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
    if bill_extract.get("mode") != "gemini_live":
        raise HTTPException(
            status_code=503,
            detail=(
                "Live bill extraction requires GEMINI_API_KEY on the backend. "
                "Fake fallback items have been removed. Configure GEMINI_API_KEY "
                "or load one of the 5 synthetic sample bills instead."
            ),
        )

    items = bill_extract.get("items") or []
    if not items:
        raise HTTPException(
            status_code=422,
            detail=(
                "No bill line items could be extracted from the uploaded document. "
                "Please upload a clearer itemised bill PDF."
            ),
        )
    for idx, item in enumerate(items, start=1):
        item.setdefault("id", f"item-{idx}")
        item.setdefault("source_page", 1)
        item.setdefault("ocr_confidence", 0.85)

    documents: list[dict[str, Any]] = [
        {
            "doc_type": "bill",
            "filename": hospital_bill.filename or "hospital_bill.pdf",
            "mime_type": hospital_bill.content_type or "application/pdf",
            "page_count": max(len(pages), 1),
            "ocr_quality_score": quality_gate["quality_score"],
        }
    ]

    # Parse uploaded policy wording into structured clauses if provided
    custom_clauses: list[dict[str, Any]] = []
    missing_fields: list[str] = []
    if policy_wording:
        wording_bytes = await policy_wording.read()
        if len(wording_bytes) > 15 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Policy wording exceeds 15 MB limit.")
        wording_pages, wording_quality, _ = extract_text_from_pdf(wording_bytes)
        custom_clauses = parse_policy_wording_into_clauses(wording_pages)
        documents.append(
            {
                "doc_type": "policy_wording",
                "filename": policy_wording.filename or "policy_wording.pdf",
                "mime_type": policy_wording.content_type or "application/pdf",
                "page_count": max(len(wording_pages), 1),
                "ocr_quality_score": wording_quality,
            }
        )
        if custom_clauses:
            clause_source = "uploaded_policy"
            clause_source_message = (
                f"Parsed {len(custom_clauses)} clause(s) from your uploaded policy wording PDF."
            )
        else:
            clause_source = "demo_policy_only"
            clause_source_message = (
                "No structured clause headers were detected in the uploaded policy wording PDF. "
                "Only the Arogya Shield demo policy clauses are supported as fallback — review verdicts carefully."
            )
            missing_fields.append("policy_wording_unparsed")
    else:
        missing_fields.append("policy_wording_not_uploaded")
        clause_source = "demo_policy_only"
        clause_source_message = (
            "No policy wording PDF was uploaded. Only the Arogya Shield demo policy "
            "clauses are supported until you upload a policy wording PDF."
        )

    # Extract policy schedule limits without inventing default rupee caps
    limits_dict: dict[str, Any] = {
        "policy_name": "Uploaded Policy (Confirm limits in Step 2)",
        "insurer_name": "Insurer / TPA",
        "policy_number": "PENDING-REVIEW",
        "sum_insured": None,
        "room_rent_daily_cap": None,
        "icu_daily_cap": None,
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
        if len(sched_bytes) > 15 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Policy schedule exceeds 15 MB limit.")
        sched_pages, sched_quality, _ = extract_text_from_pdf(sched_bytes)
        documents.append(
            {
                "doc_type": "policy_schedule",
                "filename": policy_schedule.filename or "policy_schedule.pdf",
                "mime_type": policy_schedule.content_type or "application/pdf",
                "page_count": max(len(sched_pages), 1),
                "ocr_quality_score": sched_quality,
            }
        )
        sched_extract = extract_policy_limits_with_gemini("\n".join(sched_pages))
        if sched_extract.get("limits"):
            limits_dict.update(
                {k: v for k, v in sched_extract["limits"].items() if v is not None}
            )
    limits_dict["missing_fields"] = sorted(
        set(limits_dict.get("missing_fields", []) + missing_fields)
    )

    redaction = mask_pii(raw_bill_text)
    record = store.create_case(
        {
            "user_id": user["id"],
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
            "clause_source": clause_source,
            "clause_source_message": clause_source_message,
            "pii_redactions": redaction.counts_by_type,
            "masked_sample_preview": redaction.masked_text[:600],
            "quality_gate": {**quality_gate, "engine": engine},
            "evaluation": None,
            "letter": None,
        },
        custom_clauses=custom_clauses,
        documents=documents,
    )
    return record


@app.get("/api/cases/{case_id}")
def get_case(
    case_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    return _get_owned_case_or_404(case_id, user)


@app.put("/api/cases/{case_id}/review")
def submit_review(
    case_id: str,
    payload: ReviewSubmitRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    _get_owned_case_or_404(case_id, user)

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
        "clause_source": updated.get("clause_source"),
        "clause_source_message": updated.get("clause_source_message"),
        "evaluation": evaluation,
    }


@app.get("/api/cases/{case_id}/results")
def get_results(
    case_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    record = _get_owned_case_or_404(case_id, user)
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
        "clause_source": record.get("clause_source"),
        "clause_source_message": record.get("clause_source_message"),
        "pii_redactions": record.get("pii_redactions", {}),
        "policy_limits": record.get("policy_limits", {}),
        "evaluation": record["evaluation"],
    }


@app.post("/api/cases/{case_id}/letter")
def build_letter(
    case_id: str,
    payload: LetterRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    record = _get_owned_case_or_404(case_id, user)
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
def delete_case(
    case_id: str,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    _get_owned_case_or_404(case_id, user)
    deleted = store.delete_case(case_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Case not found or already deleted.")
    return {
        "deleted": True,
        "case_id": case_id,
        "message": "Your case data, extracted items, verdicts, and drafts were permanently deleted.",
    }


# ----------------------------------------------------------------------
# Public utility endpoints
# ----------------------------------------------------------------------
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
