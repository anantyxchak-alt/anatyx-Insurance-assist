"""Anatyx FastAPI Application.

Routes:
- GET    /api/health
- GET    /api/languages
- POST   /api/auth/register
- POST   /api/auth/login
- POST   /api/auth/logout
- GET    /api/auth/me
- GET    /api/samples
- POST   /api/samples/{sample_id}/load         (auth required)
- POST   /api/estimate/pre-admission           (pre-admission room comparison)
- GET    /api/cases                            (auth required; lists own cases)
- POST   /api/cases                            (auth required; upload bill photo/PDF + policy wording/schedule)
- GET    /api/cases/{case_id}                  (auth + ownership required)
- PUT    /api/cases/{case_id}/clauses          (auth + ownership required; confirm/re-tag parsed clauses)
- PUT    /api/cases/{case_id}/review           (auth + ownership required; total check + clause gate + rules engine)
- GET    /api/cases/{case_id}/results?lang=    (auth + ownership required; regional languages)
- POST   /api/cases/{case_id}/settlement       (auth + ownership required; JSON deduction comparison)
- POST   /api/cases/{case_id}/settlement/upload (auth + ownership required; CSV deduction sheet upload)
- POST   /api/cases/{case_id}/letter           (auth + ownership required)
- DELETE /api/cases/{case_id}                  (auth + ownership required; cascading Delete Data)
- POST   /api/admin/purge-expired              (auth required; triggers retention purge)
- POST   /api/pii/preview                      (live PII redaction tester)
- POST   /api/pilots                           (Hospital, Agent, Employer pilot inquiries)
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Any

from dotenv import load_dotenv

from app.core.paths import get_backend_dir

# Load backend/.env automatically for local development (env vars already set take precedence)
load_dotenv(get_backend_dir() / ".env")

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.auth import (
    SESSION_COOKIE_NAME,
    TOKEN_TTL_SECONDS,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.core.clause_search import match_clauses_for_bill
from app.core.crypto import encryption_enabled
from app.core.gemini_client import (
    GeminiUnavailableError,
    extract_bill_items_with_gemini,
    extract_policy_limits_with_gemini,
    gemini_enabled,
)
from app.core.i18n import SUPPORTED_LANGUAGES, localize_evaluation, normalize_lang
from app.core.letter_generator import generate_letter
from app.core.ocr_pipeline import (
    LOW_OCR_CONFIDENCE_THRESHOLD,
    check_scan_quality,
    extract_text_from_document,
)
from app.core.pii_masker import mask_pii
from app.core.policy_parser import parse_policy_wording_into_clauses
from app.core.rate_limit import RateLimitMiddleware
from app.core.rules_engine import check_printed_total, evaluate_bill
from app.core.settlement_comparator import compare_settlement, parse_deduction_csv
from app.db.store import store
from app.models.schemas import (
    AuthResponse,
    LetterRequest,
    LoginRequest,
    ParsedClauseIn,
    PiiPreviewRequest,
    PilotInquiryRequest,
    PreAdmissionRequest,
    RegisterRequest,
    ReviewSubmitRequest,
    SettlementCompareRequest,
    UserOut,
)

logger = logging.getLogger(__name__)

# Optional Sentry error monitoring
_SENTRY_DSN = os.getenv("SENTRY_DSN", "").strip()
if _SENTRY_DSN:
    try:
        import sentry_sdk  # type: ignore

        sentry_sdk.init(
            dsn=_SENTRY_DSN,
            environment=os.getenv("ENV", "development"),
            traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.1")),
            send_default_pii=False,
        )
    except ImportError:
        logger.warning("SENTRY_DSN set, but sentry-sdk is not installed.")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    purged = store.purge_expired_cases()
    if purged:
        logger.info("Retention purge removed %d expired case(s) on startup.", purged)
    yield


app = FastAPI(
    title="Anatyx Insurance Bill Coverage Assistant API",
    version="0.3.0",
    description=(
        "API for checking hospital bills against health insurance policies with "
        "deterministic Python math, OCR, policy clause confirmation, printed-total "
        "verification, pre-admission room comparison, regional languages, settlement "
        "comparison, PII masking, encryption at rest, auth, rate limits, and SQL persistence."
    ),
    lifespan=lifespan,
)

allowed_origins = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if o.strip()
]

app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def _validation_error_handler(request: Request, exc: RequestValidationError):
    logger.warning(
        "422 validation error on %s %s: %s",
        request.method,
        request.url.path,
        exc.errors(),
    )
    return JSONResponse(status_code=422, content={"detail": exc.errors()})


@app.exception_handler(Exception)
async def _unhandled_error_handler(_request, exc: Exception):
    logger.exception("Unhandled server error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal error occurred. Please try again."},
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


def _evaluate_and_save(
    case_id: str,
    case_record: dict[str, Any],
    *,
    strict_printed_total: bool = True,
) -> dict[str, Any]:
    limits = case_record["policy_limits"]
    items = case_record["bill_items"]
    daily_rate = case_record.get("daily_room_rate")
    diagnosis = case_record.get("diagnosis")
    printed_total = case_record.get("printed_total") if strict_printed_total else None
    clauses = store.get_case_clauses(case_id)

    total_check = check_printed_total(items, printed_total)
    if strict_printed_total and total_check["checked"] and not total_check["matched"]:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "total_mismatch",
                "message": total_check["message"],
                "total_check": total_check,
            },
        )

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
            diagnosis=diagnosis,
            printed_total=printed_total,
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
# Health, Languages & Auth
# ----------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "anatyx-backend",
        "db_backend": store.backend,
        "encryption_at_rest": encryption_enabled(),
        "sentry_enabled": bool(_SENTRY_DSN),
        "gemini_live": gemini_enabled(),
        "clause_count": len(store.list_clauses()),
        "sample_count": len(store.list_scenarios()),
    }


@app.get("/api/languages")
def list_languages() -> list[dict[str, str]]:
    return SUPPORTED_LANGUAGES


@app.post("/api/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, response: Response) -> AuthResponse:
    if store.get_user_by_email(payload.email):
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
# Pre-Admission Estimate & Room Category Comparison (runs exact backend rules)
# ----------------------------------------------------------------------
@app.post("/api/estimate/pre-admission")
def pre_admission_estimate(payload: PreAdmissionRequest) -> dict[str, Any]:
    """Compare expected out-of-pocket cost across room categories before admission."""
    limits = payload.policy_limits.model_dump()
    clauses = store.list_clauses()
    lang = normalize_lang(payload.language)

    surgeon = Decimal(payload.surgeon_fee)
    anaesthetist = Decimal(payload.anaesthetist_fee)
    ot = Decimal(payload.ot_charges)
    meds = Decimal(payload.medicines_diagnostics)
    implant = Decimal(payload.implant_cost)
    consumables = Decimal(payload.consumables_cost)

    comparisons: list[dict[str, Any]] = []
    for opt in payload.room_options:
        rate = Decimal(opt.daily_rate)
        room_total = rate * payload.stay_days
        items: list[dict[str, Any]] = [
            {
                "id": "room-1",
                "description": f"{opt.label} ({payload.stay_days} day(s) x ₹{opt.daily_rate})",
                "category": "room_rent",
                "quantity": str(payload.stay_days),
                "unit_price": opt.daily_rate,
                "billed_amount": str(room_total),
                "room_linked": False,
                "days": payload.stay_days,
            }
        ]
        if surgeon > 0:
            items.append({"id": "surg-1", "description": "Surgeon Fee", "category": "professional_fee", "quantity": "1", "unit_price": payload.surgeon_fee, "billed_amount": payload.surgeon_fee, "room_linked": True})
        if anaesthetist > 0:
            items.append({"id": "anes-1", "description": "Anaesthetist Fee", "category": "professional_fee", "quantity": "1", "unit_price": payload.anaesthetist_fee, "billed_amount": payload.anaesthetist_fee, "room_linked": True})
        if ot > 0:
            items.append({"id": "ot-1", "description": "Operation Theatre Charges", "category": "professional_fee", "quantity": "1", "unit_price": payload.ot_charges, "billed_amount": payload.ot_charges, "room_linked": True})
        if meds > 0:
            items.append({"id": "med-1", "description": "Medicines & Diagnostics", "category": "medicines_diagnostics", "quantity": "1", "unit_price": payload.medicines_diagnostics, "billed_amount": payload.medicines_diagnostics, "room_linked": False})
        if implant > 0:
            items.append({"id": "imp-1", "description": "Fixed-MRP Medical Implant", "category": "implant", "quantity": "1", "unit_price": payload.implant_cost, "billed_amount": payload.implant_cost, "room_linked": False})
        if consumables > 0:
            items.append({"id": "con-1", "description": "Hospital Consumables & Disposables", "category": "consumables", "quantity": "1", "unit_price": payload.consumables_cost, "billed_amount": payload.consumables_cost, "room_linked": False})

        matched = match_clauses_for_bill(items, clauses, limits, float(rate))
        ev = evaluate_bill(
            limits,
            items,
            matched,
            opt.daily_rate,
            diagnosis=payload.diagnosis,
        )
        localized = localize_evaluation(ev, lang)
        s = localized["summary"]
        comparisons.append({
            "room_label": opt.label,
            "daily_rate": opt.daily_rate,
            "stay_days": payload.stay_days,
            "total_billed": s["total_billed"],
            "likely_covered": s["total_likely_covered"],
            "out_of_pocket": s["total_likely_cut"],
            "needs_checking": s["total_needs_checking"],
            "proportionate_cut_triggered": s["room_proportion_applied"],
            "room_daily_cap": s["room_daily_cap"],
            "claim_adjustments": localized["claim_adjustments"],
            "verdicts": localized["verdicts"],
            "disclaimer": localized["disclaimer"],
        })

    # Lowest out-of-pocket option
    best = min(comparisons, key=lambda c: Decimal(c["out_of_pocket"])) if comparisons else None
    return {
        "language": lang,
        "recommended_room": best["room_label"] if best else None,
        "lowest_out_of_pocket": best["out_of_pocket"] if best else "0",
        "comparisons": comparisons,
    }


# ----------------------------------------------------------------------
# Samples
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
            "printed_total": scenario["expected"]["total_billed"],
            "diagnosis": scenario.get("diagnosis"),
            "policy_limits": dict(scenario["policy_limits"]),
            "bill_items": [dict(i) for i in scenario["items"]],
            "verified_by_user": False,
            "clauses_confirmed": True,
            "clause_source": "demo_policy_only",
            "clause_source_message": (
                "Synthetic demo bill evaluated against the Arogya Shield demo policy."
            ),
            "pii_redactions": redaction.counts_by_type,
            "masked_sample_preview": redaction.masked_text,
            "quality_gate": {
                "readable": True,
                "quality_score": scenario["scan_quality_score"],
                "low_confidence_threshold": LOW_OCR_CONFIDENCE_THRESHOLD,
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
# Cases (auth + ownership + clause confirm + total check + OCR)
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
    allow_unmasked_image_ocr: bool = Form(default=False),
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
            detail="Please upload an itemised hospital bill PDF or photo.",
        )

    bill_bytes = await hospital_bill.read()
    if len(bill_bytes) > 15 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File size exceeds 15 MB limit.")

    pages, quality, engine = extract_text_from_document(
        bill_bytes,
        filename=hospital_bill.filename or "hospital_bill.pdf",
        content_type=hospital_bill.content_type or "application/pdf",
        allow_unmasked_image_ocr=allow_unmasked_image_ocr,
    )
    if simulate_blurry_scan:
        quality = 0.25
    quality_gate = check_scan_quality(quality, pages, engine=engine)
    if not quality_gate["readable"]:
        err_code = quality_gate.get("code") or "unreadable_scan"
        logger.warning(
            "422 %s on POST /api/cases: filename=%r mime=%r engine=%s simulate_blur=%s allow_vision=%s quality=%s chars=%s",
            err_code,
            hospital_bill.filename,
            hospital_bill.content_type,
            engine,
            simulate_blurry_scan,
            allow_unmasked_image_ocr,
            quality_gate["quality_score"],
            quality_gate["total_chars"],
        )
        raise HTTPException(
            status_code=422,
            detail={
                "code": err_code,
                "message": quality_gate["message"],
                "quality_score": quality_gate["quality_score"],
            },
        )

    raw_bill_text = "\n".join(pages)
    try:
        bill_extract = extract_bill_items_with_gemini(raw_bill_text)
    except GeminiUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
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
        logger.warning(
            "422 empty_items on POST /api/cases: filename=%r engine=%s",
            hospital_bill.filename,
            engine,
        )
        raise HTTPException(
            status_code=422,
            detail="No bill line items could be extracted. Please upload a clearer itemised bill.",
        )
    for idx, item in enumerate(items, start=1):
        item.setdefault("id", f"item-{idx}")
        item.setdefault("source_page", 1)
        item.setdefault("ocr_confidence", 0.75 if "ocr" in engine else 0.90)

    printed_total = bill_extract.get("printed_total")
    total_check = check_printed_total(items, printed_total)

    documents: list[dict[str, Any]] = [
        {
            "doc_type": "bill",
            "filename": hospital_bill.filename or "hospital_bill.pdf",
            "mime_type": hospital_bill.content_type or "application/pdf",
            "page_count": max(len(pages), 1),
            "ocr_quality_score": quality_gate["quality_score"],
        }
    ]

    custom_clauses: list[dict[str, Any]] = []
    missing_fields: list[str] = []
    if policy_wording:
        wording_bytes = await policy_wording.read()
        if len(wording_bytes) > 15 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Policy wording exceeds 15 MB limit.")
        wording_pages, wording_quality, _ = extract_text_from_document(
            wording_bytes,
            filename=policy_wording.filename or "policy_wording.pdf",
            content_type=policy_wording.content_type or "application/pdf",
            allow_unmasked_image_ocr=allow_unmasked_image_ocr,
        )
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
                f"Parsed {len(custom_clauses)} clause(s) from your policy wording. "
                "Please review and confirm their tags before calculating."
            )
        else:
            clause_source = "demo_policy_only"
            clause_source_message = (
                "No structured clause headers were detected in the uploaded policy wording PDF. "
                "Only the Arogya Shield demo policy clauses are supported as fallback."
            )
            missing_fields.append("policy_wording_unparsed")
    else:
        missing_fields.append("policy_wording_not_uploaded")
        clause_source = "demo_policy_only"
        clause_source_message = (
            "No policy wording PDF was uploaded. Only the Arogya Shield demo policy "
            "clauses are supported until you upload a policy wording PDF."
        )

    limits_dict: dict[str, Any] = {
        "policy_name": "Uploaded Policy (Confirm limits in Step 2)",
        "insurer_name": "Insurer / TPA",
        "policy_number": "PENDING-REVIEW",
        "sum_insured": None,
        "remaining_sum_insured": None,
        "room_rent_daily_cap": None,
        "icu_daily_cap": None,
        "proportionate_deduction_applies": True,
        "deductible_amount": "0",
        "copay_pct": "0",
        "excluded_categories": ["consumables"],
        "consumables_rider_active": False,
        "policy_tenure_months": None,
        "ped_waiting_months": None,
        "pre_existing_conditions": [],
        "waiting_periods": [],
        "disease_sublimits": [],
        "package_rates": [],
        "missing_fields": [],
    }
    if not policy_schedule:
        missing_fields.append("policy_schedule_not_uploaded")
    else:
        sched_bytes = await policy_schedule.read()
        if len(sched_bytes) > 15 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Policy schedule exceeds 15 MB limit.")
        sched_pages, sched_quality, _ = extract_text_from_document(
            sched_bytes,
            filename=policy_schedule.filename or "policy_schedule.pdf",
            content_type=policy_schedule.content_type or "application/pdf",
            allow_unmasked_image_ocr=allow_unmasked_image_ocr,
        )
        documents.append(
            {
                "doc_type": "policy_schedule",
                "filename": policy_schedule.filename or "policy_schedule.pdf",
                "mime_type": policy_schedule.content_type or "application/pdf",
                "page_count": max(len(sched_pages), 1),
                "ocr_quality_score": sched_quality,
            }
        )
        try:
            sched_extract = extract_policy_limits_with_gemini("\n".join(sched_pages))
        except GeminiUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        if sched_extract.get("limits"):
            limits_dict.update(
                {k: v for k, v in sched_extract["limits"].items() if v is not None}
            )
    limits_dict["missing_fields"] = sorted(
        set(limits_dict.get("missing_fields", []) + missing_fields)
    )

    low_conf_items = [
        i["id"] for i in items if float(i.get("ocr_confidence", 1.0)) < LOW_OCR_CONFIDENCE_THRESHOLD
    ]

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
            "printed_total": str(printed_total) if printed_total is not None else None,
            "diagnosis": bill_extract.get("diagnosis"),
            "policy_limits": limits_dict,
            "bill_items": items,
            "verified_by_user": False,
            "clauses_confirmed": not bool(custom_clauses),
            "clause_source": clause_source,
            "clause_source_message": clause_source_message,
            "pii_redactions": redaction.counts_by_type,
            "masked_sample_preview": redaction.masked_text[:600],
            "quality_gate": {
                **quality_gate,
                "engine": engine,
                "low_confidence_item_ids": low_conf_items,
                "total_check": total_check,
            },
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


@app.put("/api/cases/{case_id}/clauses")
def confirm_case_clauses(
    case_id: str,
    clauses: list[ParsedClauseIn],
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    _get_owned_case_or_404(case_id, user)
    clause_dicts = [{**c.model_dump(), "confirmed_by_user": True} for c in clauses]
    store.replace_case_clauses(case_id, clause_dicts, confirmed=True)
    updated = store.get_case(case_id)
    assert updated is not None
    return {
        "case_id": case_id,
        "clauses_confirmed": True,
        "parsed_clause_count": updated["parsed_clause_count"],
        "parsed_clauses": updated["parsed_clauses"],
    }


@app.put("/api/cases/{case_id}/review")
def submit_review(
    case_id: str,
    payload: ReviewSubmitRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    existing = _get_owned_case_or_404(case_id, user)

    if payload.clauses is not None:
        clause_dicts = [
            {**c.model_dump(), "confirmed_by_user": payload.clauses_confirmed}
            for c in payload.clauses
        ]
        store.replace_case_clauses(case_id, clause_dicts, confirmed=payload.clauses_confirmed)
        existing = store.get_case(case_id)
        assert existing is not None

    # Require explicit confirmation when custom parsed clauses exist
    if existing.get("parsed_clause_count", 0) > 0 and not (
        payload.clauses_confirmed or existing.get("clauses_confirmed")
    ):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "clauses_unconfirmed",
                "message": "Please review and confirm the parsed policy clauses before calculating results.",
            },
        )

    limits = payload.policy_limits.model_dump()
    items = [item.model_dump() for item in payload.bill_items]
    effective_printed_total = (
        payload.printed_total if payload.printed_total is not None else existing.get("printed_total")
    )

    total_check = check_printed_total(items, effective_printed_total)
    if total_check["checked"] and not total_check["matched"]:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "total_mismatch",
                "message": total_check["message"],
                "total_check": total_check,
            },
        )

    store.update_case(
        case_id,
        {
            "policy_limits": limits,
            "bill_items": items,
            "daily_room_rate": payload.daily_room_rate,
            "printed_total": effective_printed_total,
            "diagnosis": payload.diagnosis if payload.diagnosis is not None else existing.get("diagnosis"),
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
        "clauses_confirmed": updated.get("clauses_confirmed", True),
        "clause_source": updated.get("clause_source"),
        "clause_source_message": updated.get("clause_source_message"),
        "evaluation": evaluation,
    }


@app.get("/api/cases/{case_id}/results")
def get_results(
    case_id: str,
    lang: str = Query(default="en"),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    record = _get_owned_case_or_404(case_id, user)
    if not record.get("evaluation"):
        _evaluate_and_save(case_id, record)
        record = store.get_case(case_id)
        assert record is not None
    localized_eval = localize_evaluation(record["evaluation"], lang)
    return {
        "case_id": record["id"],
        "title": record.get("title"),
        "hospital_name": record.get("hospital_name"),
        "is_sample": record.get("is_sample", False),
        "verified_by_user": record.get("verified_by_user", False),
        "clause_source": record.get("clause_source"),
        "clause_source_message": record.get("clause_source_message"),
        "language": localized_eval["language"],
        "pii_redactions": record.get("pii_redactions", {}),
        "policy_limits": record.get("policy_limits", {}),
        "evaluation": localized_eval,
    }


@app.post("/api/cases/{case_id}/settlement")
def compare_case_settlement(
    case_id: str,
    payload: SettlementCompareRequest,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    record = _get_owned_case_or_404(case_id, user)
    if not record.get("evaluation"):
        _evaluate_and_save(case_id, record)
        record = store.get_case(case_id)
        assert record is not None
    try:
        return compare_settlement(record["evaluation"], [r.model_dump() for r in payload.rows])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/cases/{case_id}/settlement/upload")
async def compare_case_settlement_csv(
    case_id: str,
    deduction_sheet: UploadFile = File(...),
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    record = _get_owned_case_or_404(case_id, user)
    if not record.get("evaluation"):
        _evaluate_and_save(case_id, record)
        record = store.get_case(case_id)
        assert record is not None
    raw = await deduction_sheet.read()
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Deduction sheet exceeds 5 MB limit.")
    try:
        rows = parse_deduction_csv(raw.decode("utf-8", errors="replace"))
        return compare_settlement(record["evaluation"], rows)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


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


@app.post("/api/admin/purge-expired")
def purge_expired(_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, int]:
    return {"purged": store.purge_expired_cases()}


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
