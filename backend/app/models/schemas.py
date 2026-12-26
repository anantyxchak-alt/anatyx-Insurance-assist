"""Pydantic v2 API Schemas with strict numeric & auth validation."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


def _validate_decimal_str(
    value: Any,
    *,
    field_name: str,
    allow_none: bool = False,
    min_value: Decimal | None = Decimal("0"),
    strictly_greater_than: Decimal | None = None,
    max_value: Decimal | None = None,
) -> str | None:
    if value is None or value == "":
        if allow_none:
            return None
        raise ValueError(f"{field_name} is required.")
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid decimal number.") from exc
    if not dec.is_finite():
        raise ValueError(f"{field_name} must be a finite number.")
    if strictly_greater_than is not None and dec <= strictly_greater_than:
        raise ValueError(f"{field_name} must be greater than {strictly_greater_than}.")
    if min_value is not None and dec < min_value:
        raise ValueError(f"{field_name} cannot be negative.")
    if max_value is not None and dec > max_value:
        raise ValueError(f"{field_name} cannot exceed {max_value}.")
    return format(dec.normalize(), "f") if dec != 0 else "0"


class PolicyLimitsIn(BaseModel):
    policy_name: str = "Arogya Shield Retail Health Plan (Synthetic)"
    insurer_name: str = "SampleCare General Insurance Co. Ltd."
    policy_number: str = "DEMO-POL-2026-004192"
    sum_insured: str | None = "500000"
    room_rent_daily_cap: str | None = "5000"
    icu_daily_cap: str | None = "10000"
    proportionate_deduction_applies: bool = True
    deductible_amount: str = "0"
    copay_pct: str = "0"
    excluded_categories: list[str] = Field(default_factory=lambda: ["consumables"])
    consumables_rider_active: bool = False
    missing_fields: list[str] = Field(default_factory=list)

    @field_validator("sum_insured", "room_rent_daily_cap", "icu_daily_cap", mode="before")
    @classmethod
    def _validate_positive_optional(cls, v: Any, info) -> str | None:
        return _validate_decimal_str(
            v,
            field_name=info.field_name,
            allow_none=True,
            min_value=None,
            strictly_greater_than=Decimal("0"),
        )

    @field_validator("deductible_amount", mode="before")
    @classmethod
    def _validate_deductible(cls, v: Any) -> str:
        res = _validate_decimal_str(v, field_name="deductible_amount", min_value=Decimal("0"))
        assert res is not None
        return res

    @field_validator("copay_pct", mode="before")
    @classmethod
    def _validate_copay(cls, v: Any) -> str:
        res = _validate_decimal_str(
            v, field_name="copay_pct", min_value=Decimal("0"), max_value=Decimal("100")
        )
        assert res is not None
        return res


class BillItemIn(BaseModel):
    id: str = Field(..., min_length=1, max_length=120)
    source_page: int = Field(default=1, ge=1)
    description: str = Field(..., min_length=1, max_length=500)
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
    days: int | None = Field(default=None, ge=1)
    ocr_confidence: float = Field(default=0.95, ge=0.0, le=1.0)

    @field_validator("quantity", mode="before")
    @classmethod
    def _validate_qty(cls, v: Any) -> str:
        res = _validate_decimal_str(
            v, field_name="quantity", min_value=None, strictly_greater_than=Decimal("0")
        )
        assert res is not None
        return res

    @field_validator("unit_price", mode="before")
    @classmethod
    def _validate_unit_price(cls, v: Any) -> str:
        res = _validate_decimal_str(v, field_name="unit_price", min_value=Decimal("0"))
        assert res is not None
        return res

    @field_validator("billed_amount", mode="before")
    @classmethod
    def _validate_billed(cls, v: Any) -> str:
        res = _validate_decimal_str(v, field_name="billed_amount", min_value=Decimal("0"))
        assert res is not None
        return res


class ReviewSubmitRequest(BaseModel):
    policy_limits: PolicyLimitsIn
    bill_items: list[BillItemIn] = Field(..., min_length=1)
    daily_room_rate: str | None = None
    verified_by_user: bool = True

    @field_validator("daily_room_rate", mode="before")
    @classmethod
    def _validate_daily_rate(cls, v: Any) -> str | None:
        return _validate_decimal_str(
            v,
            field_name="daily_room_rate",
            allow_none=True,
            min_value=None,
            strictly_greater_than=Decimal("0"),
        )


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


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    name: str = Field(..., min_length=2, max_length=120)
    role: Literal["patient", "hospital", "agent", "employer"] = "patient"

    @field_validator("email")
    @classmethod
    def _validate_email(cls, v: str) -> str:
        clean = v.strip().lower()
        if "@" not in clean or "." not in clean.split("@")[-1]:
            raise ValueError("Please enter a valid email address.")
        return clean


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CreateCaseResponse(BaseModel):
    id: str
    status: str
    message: str
    pii_redactions: dict[str, int] = Field(default_factory=dict)
    quality_gate: dict[str, Any] = Field(default_factory=dict)
