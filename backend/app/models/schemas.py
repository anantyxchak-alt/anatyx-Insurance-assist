"""Pydantic v2 API Schemas for Anatyx FastAPI backend."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class PolicyLimitsIn(BaseModel):
    policy_name: str = "Arogya Shield Retail Health Plan (Synthetic)"
    insurer_name: str = "SampleCare General Insurance Co. Ltd."
    policy_number: str = "DEMO-POL-2026-004192"
    sum_insured: str = "500000"
    room_rent_daily_cap: str | None = "5000"
    icu_daily_cap: str | None = "10000"
    proportionate_deduction_applies: bool = True
    deductible_amount: str = "0"
    copay_pct: str = "0"
    excluded_categories: list[str] = Field(default_factory=lambda: ["consumables"])
    consumables_rider_active: bool = False
    missing_fields: list[str] = Field(default_factory=list)


class BillItemIn(BaseModel):
    id: str
    source_page: int = 1
    description: str
    category: Literal[
        "room_rent",
        "icu",
        "professional_fee",
        "medicines_diagnostics",
        "implant",
        "consumables",
        "modern_treatment",
        "unknown",
    ] = "unknown"
    quantity: str = "1"
    unit_price: str = "0"
    billed_amount: str
    room_linked: bool = False
    days: int | None = None
    ocr_confidence: float = 0.95


class ReviewSubmitRequest(BaseModel):
    policy_limits: PolicyLimitsIn
    bill_items: list[BillItemIn]
    daily_room_rate: str | None = None
    verified_by_user: bool = True


class LetterRequest(BaseModel):
    letter_type: Literal["query", "appeal"] = "query"


class PiiPreviewRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=10000)
    extra_names: list[str] = Field(default_factory=list)


class PilotInquiryRequest(BaseModel):
    persona: Literal["patient", "hospital", "agent", "employer"]
    name: str = Field(..., min_length=2, max_length=120)
    organization: str | None = None
    email: str = Field(..., min_length=5, max_length=160)
    phone: str | None = None
    monthly_volume: str | None = None
    notes: str | None = None


class CreateCaseResponse(BaseModel):
    id: str
    status: str
    message: str
    pii_redactions: dict[str, int] = Field(default_factory=dict)
    quality_gate: dict[str, Any] = Field(default_factory=dict)
