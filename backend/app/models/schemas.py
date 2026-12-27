"""Pydantic v2 API Schemas with strict numeric, extended rules, and auth validation."""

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


class DiseaseSublimitIn(BaseModel):
    condition: str = Field(..., min_length=2, max_length=120)
    limit: str
    clause_code: str | None = None

    @field_validator("limit", mode="before")
    @classmethod
    def _val_limit(cls, v: Any) -> str:
        res = _validate_decimal_str(v, field_name="limit", min_value=Decimal("0"))
        assert res is not None
        return res


class WaitingPeriodIn(BaseModel):
    condition: str = Field(..., min_length=2, max_length=120)
    months_required: int = Field(..., ge=0, le=120)
    months_elapsed: int | None = Field(default=None, ge=0, le=600)


class PackageRateIn(BaseModel):
    procedure: str = Field(..., min_length=2, max_length=120)
    max_amount: str
    clause_code: str | None = None

    @field_validator("max_amount", mode="before")
    @classmethod
    def _val_max(cls, v: Any) -> str:
        res = _validate_decimal_str(v, field_name="max_amount", min_value=Decimal("0"))
        assert res is not None
        return res


class PolicyLimitsIn(BaseModel):
    policy_name: str = "Arogya Shield Retail Health Plan (Synthetic)"
    insurer_name: str = "SampleCare General Insurance Co. Ltd."
    policy_number: str = "DEMO-POL-2026-004192"
    sum_insured: str | None = "500000"
    remaining_sum_insured: str | None = None
    room_rent_daily_cap: str | None = "5000"
    icu_daily_cap: str | None = "10000"
    proportionate_deduction_applies: bool = True
    deductible_amount: str = "0"
    copay_pct: str = "0"
    excluded_categories: list[str] = Field(default_factory=lambda: ["consumables"])
    consumables_rider_active: bool = False
    policy_tenure_months: int | None = Field(default=None, ge=0, le=600)
    ped_waiting_months: int | None = Field(default=None, ge=0, le=120)
    pre_existing_conditions: list[str] = Field(default_factory=list)
    waiting_periods: list[WaitingPeriodIn] = Field(default_factory=list)
    disease_sublimits: list[DiseaseSublimitIn] = Field(default_factory=list)
    package_rates: list[PackageRateIn] = Field(default_factory=list)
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

    @field_validator("remaining_sum_insured", mode="before")
    @classmethod
    def _validate_remaining_si(cls, v: Any) -> str | None:
        return _validate_decimal_str(
            v, field_name="remaining_sum_insured", allow_none=True, min_value=Decimal("0")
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
        "device",
        "consumables",
        "gst",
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


class ParsedClauseIn(BaseModel):
    clause_code: str = Field(..., min_length=1, max_length=40)
    title: str = Field(..., min_length=1, max_length=200)
    category: str = "general"
    rule_type: Literal[
        "room_cap",
        "icu_cap",
        "exclusion",
        "copay",
        "deductible",
        "sub_limit",
        "waiting_period",
        "pre_existing",
        "package_rate",
        "proportionate",
        "fixed_exempt",
        "needs_checking",
        "sum_insured",
        "covered",
    ] = "covered"
    tag: str | None = None
    page_number: int = Field(default=1, ge=1)
    text: str = Field(..., min_length=1)
    keywords: list[str] = Field(default_factory=list)
    confirmed_by_user: bool = True


class ReviewSubmitRequest(BaseModel):
    policy_limits: PolicyLimitsIn
    bill_items: list[BillItemIn] = Field(..., min_length=1)
    daily_room_rate: str | None = None
    printed_total: str | None = None
    diagnosis: str | None = None
    verified_by_user: bool = True
    clauses: list[ParsedClauseIn] | None = None
    clauses_confirmed: bool = False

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

    @field_validator("printed_total", mode="before")
    @classmethod
    def _validate_printed_total(cls, v: Any) -> str | None:
        return _validate_decimal_str(
            v, field_name="printed_total", allow_none=True, min_value=Decimal("0")
        )


class RoomOptionIn(BaseModel):
    label: str = Field(..., min_length=1, max_length=80)
    daily_rate: str

    @field_validator("daily_rate", mode="before")
    @classmethod
    def _val_rate(cls, v: Any) -> str:
        res = _validate_decimal_str(
            v, field_name="daily_rate", min_value=None, strictly_greater_than=Decimal("0")
        )
        assert res is not None
        return res


class PreAdmissionRequest(BaseModel):
    policy_limits: PolicyLimitsIn
    diagnosis: str | None = None
    stay_days: int = Field(default=3, ge=1, le=90)
    surgeon_fee: str = "40000"
    anaesthetist_fee: str = "0"
    ot_charges: str = "0"
    medicines_diagnostics: str = "0"
    implant_cost: str = "0"
    consumables_cost: str = "6000"
    language: str = "en"
    room_options: list[RoomOptionIn] = Field(
        default_factory=lambda: [
            RoomOptionIn(label="Twin-Sharing Ward", daily_rate="4500"),
            RoomOptionIn(label="Standard Single Room", daily_rate="5000"),
            RoomOptionIn(label="Deluxe Private Room", daily_rate="8000"),
            RoomOptionIn(label="Executive Suite", daily_rate="12000"),
        ]
    )

    @field_validator(
        "surgeon_fee",
        "anaesthetist_fee",
        "ot_charges",
        "medicines_diagnostics",
        "implant_cost",
        "consumables_cost",
        mode="before",
    )
    @classmethod
    def _val_cost(cls, v: Any, info) -> str:
        res = _validate_decimal_str(v, field_name=info.field_name, min_value=Decimal("0"))
        assert res is not None
        return res


class SettlementRowIn(BaseModel):
    description: str = Field(..., min_length=1, max_length=300)
    billed_amount: str = "0"
    insurer_deducted: str = "0"
    insurer_reason: str = ""

    @field_validator("billed_amount", "insurer_deducted", mode="before")
    @classmethod
    def _val_amt(cls, v: Any, info) -> str:
        res = _validate_decimal_str(v, field_name=info.field_name, min_value=Decimal("0"))
        assert res is not None
        return res


class SettlementCompareRequest(BaseModel):
    rows: list[SettlementRowIn] = Field(..., min_length=1)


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
