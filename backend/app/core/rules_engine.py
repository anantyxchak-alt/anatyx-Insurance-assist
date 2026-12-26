"""Deterministic Python Rules Engine for Health Insurance Bill Coverage.

CRITICAL DESIGN RULE:
AI NEVER computes rupees. Every cap, proportionate deduction, exclusion,
deductible, co-pay, and sum-insured limit runs here with exact Decimal math
and returns a full step-by-step calculation_trace for UI transparency.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any


TWO_PLACES = Decimal("0.01")


def _parse_decimal(
    value: Any,
    field_name: str,
    *,
    default: str | None = None,
    allow_none: bool = False,
    min_value: Decimal | None = Decimal("0"),
    strictly_greater_than: Decimal | None = None,
    max_value: Decimal | None = None,
) -> Decimal | None:
    if value is None or value == "":
        if allow_none:
            return None
        if default is not None:
            parsed = Decimal(default)
        else:
            raise ValueError(f"{field_name} is required.")
    else:
        try:
            parsed = Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{field_name} must be a valid number, got {value!r}.") from exc

    if not parsed.is_finite():
        raise ValueError(f"{field_name} must be a finite number.")
    if strictly_greater_than is not None and parsed <= strictly_greater_than:
        raise ValueError(f"{field_name} must be greater than {strictly_greater_than}.")
    if min_value is not None and parsed < min_value:
        raise ValueError(f"{field_name} cannot be negative (got {parsed}).")
    if max_value is not None and parsed > max_value:
        raise ValueError(f"{field_name} cannot exceed {max_value} (got {parsed}).")
    return parsed


def _fmt_inr(amount: Decimal) -> str:
    """Format Decimal as clean INR string without trailing .00."""
    q = amount.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if q == q.to_integral_value():
        return f"₹{int(q):,}"
    return f"₹{q:,.2f}"


def _clean_num_str(amount: Decimal) -> str:
    q = amount.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if q == q.to_integral_value():
        return str(int(q))
    return format(q, "f")


def evaluate_bill(
    policy_limits: dict[str, Any],
    bill_items: list[dict[str, Any]],
    matched_clauses: dict[str, list[dict[str, Any]]],
    daily_room_rate: Any | None = None,
) -> dict[str, Any]:
    """Evaluate every bill line item deterministically against policy limits."""
    sum_insured = _parse_decimal(
        policy_limits.get("sum_insured"),
        "sum_insured",
        allow_none=True,
        min_value=None,
        strictly_greater_than=Decimal("0"),
    )
    room_cap = _parse_decimal(
        policy_limits.get("room_rent_daily_cap"),
        "room_rent_daily_cap",
        allow_none=True,
        min_value=None,
        strictly_greater_than=Decimal("0"),
    )
    icu_cap = _parse_decimal(
        policy_limits.get("icu_daily_cap"),
        "icu_daily_cap",
        allow_none=True,
        min_value=None,
        strictly_greater_than=Decimal("0"),
    )
    proportionate_applies = bool(policy_limits.get("proportionate_deduction_applies", True))
    deductible_amount = _parse_decimal(
        policy_limits.get("deductible_amount"),
        "deductible_amount",
        default="0",
        min_value=Decimal("0"),
    )
    assert deductible_amount is not None
    copay_pct = _parse_decimal(
        policy_limits.get("copay_pct"),
        "copay_pct",
        default="0",
        min_value=Decimal("0"),
        max_value=Decimal("100"),
    )
    assert copay_pct is not None

    excluded_categories = {c.lower() for c in policy_limits.get("excluded_categories", [])}
    consumables_rider_active = bool(policy_limits.get("consumables_rider_active", False))
    missing_fields = list(policy_limits.get("missing_fields") or [])

    if consumables_rider_active:
        excluded_categories.discard("consumables")

    # Infer actual daily room tariff for proportionate deduction ratio
    inferred_room_rate = _parse_decimal(
        daily_room_rate,
        "daily_room_rate",
        allow_none=True,
        min_value=None,
        strictly_greater_than=Decimal("0"),
    )
    if inferred_room_rate is None:
        for item in bill_items:
            if (item.get("category") or "").lower() == "room_rent":
                item_billed = _parse_decimal(
                    item.get("billed_amount"), "billed_amount", min_value=Decimal("0")
                )
                assert item_billed is not None
                item_days = _parse_decimal(
                    item.get("days") if item.get("days") is not None else item.get("quantity"),
                    "days",
                    default="1",
                    min_value=None,
                    strictly_greater_than=Decimal("0"),
                )
                assert item_days is not None
                unit_raw = item.get("unit_price")
                if unit_raw is not None and unit_raw != "" and Decimal(str(unit_raw)) > 0:
                    inferred_room_rate = _parse_decimal(
                        unit_raw, "unit_price", min_value=None, strictly_greater_than=Decimal("0")
                    )
                else:
                    inferred_room_rate = item_billed / item_days
                break

    room_ratio = Decimal("1")
    room_exceeded = False
    if (
        proportionate_applies
        and room_cap is not None
        and inferred_room_rate is not None
        and inferred_room_rate > room_cap
    ):
        room_ratio = room_cap / inferred_room_rate
        room_exceeded = True

    verdicts: list[dict[str, Any]] = []
    total_billed = Decimal("0")
    eligible_subtotal = Decimal("0")
    total_cut_pre_claim = Decimal("0")
    total_needs_checking = Decimal("0")

    for item in bill_items:
        item_id = str(item["id"])
        desc = item.get("description", "Line item")
        category = (item.get("category") or "unknown").lower()
        billed = _parse_decimal(
            item.get("billed_amount"), f"bill_items[{item_id}].billed_amount", min_value=Decimal("0")
        )
        assert billed is not None
        days = _parse_decimal(
            item.get("days") if item.get("days") is not None else item.get("quantity"),
            f"bill_items[{item_id}].days",
            default="1",
            min_value=None,
            strictly_greater_than=Decimal("0"),
        )
        assert days is not None
        unit_price_raw = item.get("unit_price")
        if unit_price_raw is not None and unit_price_raw != "":
            unit_price = _parse_decimal(
                unit_price_raw, f"bill_items[{item_id}].unit_price", min_value=Decimal("0")
            )
            assert unit_price is not None
        else:
            unit_price = billed / days

        total_billed += billed
        room_linked = bool(item.get("room_linked", False))
        clauses = matched_clauses.get(item_id, [])
        top_clause = clauses[0] if clauses else None
        trace: list[str] = [f"Billed amount: {_fmt_inr(billed)}"]

        # ------------------------------------------------------------------
        # Gate 1: Unknown / Missing Clause / Modern Treatment Rider Missing
        # ------------------------------------------------------------------
        if category == "unknown" or top_clause is None:
            total_needs_checking += billed
            verdicts.append({
                "bill_item_id": item_id,
                "description": desc,
                "category": category,
                "billed_amount": _clean_num_str(billed),
                "covered_amount": "0",
                "cut_amount": "0",
                "needs_checking_amount": _clean_num_str(billed),
                "status": "needs_checking",
                "rule_applied": "no_matching_clause",
                "reason_plain": (
                    "No conclusive matching policy clause was found. Rather than guessing, "
                    "please confirm this item with your insurer or TPA."
                ),
                "uncertainty_note": "Ambiguous or missing clause — human verification required.",
                "confidence": "low",
                "calculation_trace": trace + ["Verdict held: Needs checking (no conclusive clause match)."],
                "citations": [],
            })
            continue

        if category == "modern_treatment" or top_clause.get("rule_type") == "needs_checking":
            total_needs_checking += billed
            missing_hint = (
                f" Missing annexure(s): {', '.join(missing_fields)}." if missing_fields else ""
            )
            verdicts.append({
                "bill_item_id": item_id,
                "description": desc,
                "category": category,
                "billed_amount": _clean_num_str(billed),
                "covered_amount": "0",
                "cut_amount": "0",
                "needs_checking_amount": _clean_num_str(billed),
                "status": "needs_checking",
                "rule_applied": "rider_or_sublimit_missing",
                "reason_plain": (
                    f"Depends on an optional rider or sub-limit annexure ({top_clause['clause_code']})."
                    f"{missing_hint} Cannot confirm coverage automatically."
                ),
                "uncertainty_note": "Upload the relevant rider/annexure to calculate this item.",
                "confidence": "low",
                "calculation_trace": trace + [
                    f"Matched clause {top_clause['clause_code']} (p.{top_clause['page_number']}).",
                    "Optional rider/sub-limit schedule not attached -> marked Needs checking.",
                ],
                "citations": [top_clause],
            })
            continue

        # ------------------------------------------------------------------
        # Rule 2a: Consumables Waiver Rider Overrides Base Exclusion
        # ------------------------------------------------------------------
        if category == "consumables" and consumables_rider_active:
            eligible_subtotal += billed
            trace.append(
                f"Base exclusion {top_clause['clause_code']} (p.{top_clause['page_number']}) "
                "waived by active Consumables Waiver Rider."
            )
            trace.append(f"Eligible: {_fmt_inr(billed)} | Likely cut: ₹0")
            verdicts.append({
                "bill_item_id": item_id,
                "description": desc,
                "category": category,
                "billed_amount": _clean_num_str(billed),
                "covered_amount": _clean_num_str(billed),
                "cut_amount": "0",
                "needs_checking_amount": "0",
                "status": "likely_covered",
                "rule_applied": "consumables_rider_waiver",
                "reason_plain": (
                    f"Covered because your Consumables Waiver Rider overrides the base "
                    f"non-payable consumables exclusion ({top_clause['clause_code']})."
                ),
                "uncertainty_note": None,
                "confidence": "high",
                "calculation_trace": trace,
                "citations": [top_clause],
            })
            continue

        # ------------------------------------------------------------------
        # Rule 2b: Exclusions (e.g. non-payable consumables without rider)
        # ------------------------------------------------------------------
        if category in excluded_categories or top_clause.get("rule_type") == "exclusion":
            covered = Decimal("0")
            cut = billed
            eligible_subtotal += covered
            total_cut_pre_claim += cut
            trace.append(f"Excluded under {top_clause['clause_code']} (p.{top_clause['page_number']}).")
            trace.append(f"Covered: ₹0 | Likely cut: {_fmt_inr(cut)}")
            verdicts.append({
                "bill_item_id": item_id,
                "description": desc,
                "category": category,
                "billed_amount": _clean_num_str(billed),
                "covered_amount": "0",
                "cut_amount": _clean_num_str(cut),
                "needs_checking_amount": "0",
                "status": "likely_not_covered",
                "rule_applied": "exclusion",
                "reason_plain": (
                    f"Excluded under Clause {top_clause['clause_code']} (non-payable consumables "
                    "unless a Consumables Waiver Rider is active)."
                ),
                "uncertainty_note": None,
                "confidence": "high",
                "calculation_trace": trace,
                "citations": [top_clause],
            })
            continue

        # ------------------------------------------------------------------
        # Rule 3: Room Rent Daily Cap
        # ------------------------------------------------------------------
        if category == "room_rent":
            if room_cap is None:
                total_needs_checking += billed
                verdicts.append({
                    "bill_item_id": item_id,
                    "description": desc,
                    "category": category,
                    "billed_amount": _clean_num_str(billed),
                    "covered_amount": "0",
                    "cut_amount": "0",
                    "needs_checking_amount": _clean_num_str(billed),
                    "status": "needs_checking",
                    "rule_applied": "missing_room_cap",
                    "reason_plain": "Policy Schedule room rent cap was not provided.",
                    "uncertainty_note": "Add room rent daily cap in Step 2 Review.",
                    "confidence": "low",
                    "calculation_trace": trace + ["Missing room_rent_daily_cap -> Needs checking."],
                    "citations": [top_clause],
                })
                continue

            max_room = (room_cap * days).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            if billed > max_room:
                covered = max_room
                cut = billed - covered
                status = "likely_not_covered"
                reason = (
                    f"Room rent capped at {_fmt_inr(room_cap)}/day under {top_clause['clause_code']}. "
                    f"For {int(days)} day(s), eligible max is {_fmt_inr(covered)}."
                )
                trace.append(f"Daily cap: {_fmt_inr(room_cap)} × {int(days)} day(s) = {_fmt_inr(max_room)}")
                trace.append(f"Cut above cap: {_fmt_inr(billed)} − {_fmt_inr(covered)} = {_fmt_inr(cut)}")
            else:
                covered = billed
                cut = Decimal("0")
                status = "likely_covered"
                reason = f"Room tariff ({_fmt_inr(unit_price)}/day) is within the {_fmt_inr(room_cap)}/day limit."
                trace.append(f"Within daily cap ({_fmt_inr(unit_price)} ≤ {_fmt_inr(room_cap)}/day).")
            eligible_subtotal += covered
            total_cut_pre_claim += cut
            verdicts.append({
                "bill_item_id": item_id,
                "description": desc,
                "category": category,
                "billed_amount": _clean_num_str(billed),
                "covered_amount": _clean_num_str(covered),
                "cut_amount": _clean_num_str(cut),
                "needs_checking_amount": "0",
                "status": status,
                "rule_applied": "daily_room_cap",
                "reason_plain": reason,
                "uncertainty_note": None,
                "confidence": "high",
                "calculation_trace": trace,
                "citations": [top_clause],
            })
            continue

        # ------------------------------------------------------------------
        # Rule 4: ICU Daily Cap
        # ------------------------------------------------------------------
        if category == "icu":
            if icu_cap is None:
                total_needs_checking += billed
                verdicts.append({
                    "bill_item_id": item_id,
                    "description": desc,
                    "category": category,
                    "billed_amount": _clean_num_str(billed),
                    "covered_amount": "0",
                    "cut_amount": "0",
                    "needs_checking_amount": _clean_num_str(billed),
                    "status": "needs_checking",
                    "rule_applied": "missing_icu_cap",
                    "reason_plain": "Policy Schedule ICU daily cap was not provided.",
                    "uncertainty_note": "Add ICU daily cap in Step 2 Review.",
                    "confidence": "low",
                    "calculation_trace": trace + ["Missing icu_daily_cap -> Needs checking."],
                    "citations": [top_clause],
                })
                continue

            max_icu = (icu_cap * days).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            if billed > max_icu:
                covered = max_icu
                cut = billed - covered
                status = "likely_not_covered"
                reason = (
                    f"ICU bed charge capped at {_fmt_inr(icu_cap)}/day under {top_clause['clause_code']}. "
                    f"Excess of {_fmt_inr(cut)} is likely cut."
                )
                trace.append(f"ICU cap: {_fmt_inr(icu_cap)} × {int(days)} day(s) = {_fmt_inr(max_icu)}")
                trace.append(f"Cut above cap: {_fmt_inr(billed)} − {_fmt_inr(covered)} = {_fmt_inr(cut)}")
            else:
                covered = billed
                cut = Decimal("0")
                status = "likely_covered"
                reason = f"ICU charge ({_fmt_inr(unit_price)}/day) is within the {_fmt_inr(icu_cap)}/day limit."
                trace.append(f"Within ICU daily cap ({_fmt_inr(unit_price)} ≤ {_fmt_inr(icu_cap)}/day).")
            eligible_subtotal += covered
            total_cut_pre_claim += cut
            verdicts.append({
                "bill_item_id": item_id,
                "description": desc,
                "category": category,
                "billed_amount": _clean_num_str(billed),
                "covered_amount": _clean_num_str(covered),
                "cut_amount": _clean_num_str(cut),
                "needs_checking_amount": "0",
                "status": status,
                "rule_applied": "daily_icu_cap",
                "reason_plain": reason,
                "uncertainty_note": None,
                "confidence": "high",
                "calculation_trace": trace,
                "citations": [top_clause],
            })
            continue

        # ------------------------------------------------------------------
        # Rule 5: Fixed-Cost Exempt Implants (Never Proportionately Deducted)
        # ------------------------------------------------------------------
        if category == "implant" or top_clause.get("rule_type") == "fixed_exempt":
            covered = billed
            cut = Decimal("0")
            eligible_subtotal += covered
            trace.append(
                f"Exempt from proportionate deduction under {top_clause['clause_code']} "
                f"(fixed-MRP medical implant)."
            )
            trace.append(f"Covered: {_fmt_inr(covered)} | Cut: ₹0")
            verdicts.append({
                "bill_item_id": item_id,
                "description": desc,
                "category": category,
                "billed_amount": _clean_num_str(billed),
                "covered_amount": _clean_num_str(covered),
                "cut_amount": "0",
                "needs_checking_amount": "0",
                "status": "likely_covered",
                "rule_applied": "fixed_cost_exempt",
                "reason_plain": (
                    f"Fixed-MRP medical implant is exempt from proportionate deduction under "
                    f"Clause {top_clause['clause_code']}."
                ),
                "uncertainty_note": None,
                "confidence": "high",
                "calculation_trace": trace,
                "citations": [top_clause],
            })
            continue

        # ------------------------------------------------------------------
        # Rule 6: Proportionate Deduction on Room-Linked Charges
        # ------------------------------------------------------------------
        if room_exceeded and room_linked and category == "professional_fee":
            prop_clause = next(
                (c for c in clauses if c.get("rule_type") == "proportionate"),
                top_clause,
            )
            covered = (billed * room_ratio).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            cut = (billed - covered).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            eligible_subtotal += covered
            total_cut_pre_claim += cut
            cap_str = _clean_num_str(room_cap or Decimal("0"))
            rate_str = _clean_num_str(inferred_room_rate or Decimal("0"))
            num_i = int((room_cap or Decimal("0")) / 1000) if (room_cap or Decimal("0")) % 1000 == 0 else cap_str
            den_i = int((inferred_room_rate or Decimal("0")) / 1000) if (inferred_room_rate or Decimal("0")) % 1000 == 0 else rate_str
            trace.append(
                f"Room cap {_fmt_inr(room_cap or Decimal('0'))} ÷ actual {_fmt_inr(inferred_room_rate or Decimal('0'))} "
                f"= {num_i}/{den_i} paid"
            )
            trace.append(f"{_fmt_inr(billed)} × ({num_i}/{den_i}) = {_fmt_inr(covered)} covered")
            trace.append(f"Proportionate cut: {_fmt_inr(billed)} − {_fmt_inr(covered)} = {_fmt_inr(cut)}")
            verdicts.append({
                "bill_item_id": item_id,
                "description": desc,
                "category": category,
                "billed_amount": _clean_num_str(billed),
                "covered_amount": _clean_num_str(covered),
                "cut_amount": _clean_num_str(cut),
                "needs_checking_amount": "0",
                "status": "likely_not_covered",
                "rule_applied": "proportionate_deduction",
                "reason_plain": (
                    f"Proportionate deduction ({num_i}/{den_i} paid) triggered because room rent "
                    f"exceeded the {_fmt_inr(room_cap or Decimal('0'))}/day cap ({prop_clause['clause_code']})."
                ),
                "uncertainty_note": None,
                "confidence": "high",
                "calculation_trace": trace,
                "citations": [prop_clause],
            })
            continue

        # ------------------------------------------------------------------
        # Rule 7: Standard Admissible Covered Expense
        # ------------------------------------------------------------------
        eligible_subtotal += billed
        trace.append(f"Admissible under {top_clause['clause_code']} (p.{top_clause['page_number']}).")
        trace.append(f"Eligible: {_fmt_inr(billed)}")
        verdicts.append({
            "bill_item_id": item_id,
            "description": desc,
            "category": category,
            "billed_amount": _clean_num_str(billed),
            "covered_amount": _clean_num_str(billed),
            "cut_amount": "0",
            "needs_checking_amount": "0",
            "status": "likely_covered",
            "rule_applied": "standard_covered",
            "reason_plain": (
                f"Appears covered under Clause {top_clause['clause_code']}, subject to any "
                "claim-level deductible, co-pay, and remaining sum insured."
            ),
            "uncertainty_note": None,
            "confidence": "high",
            "calculation_trace": trace,
            "citations": [top_clause],
        })

    # ----------------------------------------------------------------------
    # Claim-Level Adjustments: Deductible -> Co-Pay -> Sum Insured Cap
    # ----------------------------------------------------------------------
    running = eligible_subtotal
    deductible_applied = Decimal("0")
    if deductible_amount > 0 and running > 0:
        deductible_applied = min(deductible_amount, running).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        running -= deductible_applied

    copay_applied = Decimal("0")
    if copay_pct > 0 and running > 0:
        copay_applied = (running * (copay_pct / Decimal("100"))).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        running -= copay_applied

    sum_insured_cut = Decimal("0")
    if sum_insured is not None and running > sum_insured:
        sum_insured_cut = (running - sum_insured).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        running = sum_insured
    elif sum_insured is None and "sum_insured" not in missing_fields:
        missing_fields.append("sum_insured")

    total_likely_covered = running.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    total_likely_cut = (
        total_cut_pre_claim + deductible_applied + copay_applied + sum_insured_cut
    ).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    claim_adjustments: list[dict[str, str]] = []
    if deductible_applied > 0:
        claim_adjustments.append({
            "label": "Annual Aggregate Deductible",
            "clause_code": "CL-4.1",
            "amount": _clean_num_str(deductible_applied),
            "note": f"Subtracted from eligible subtotal {_fmt_inr(eligible_subtotal)}.",
        })
    if copay_applied > 0:
        claim_adjustments.append({
            "label": f"Co-Payment ({_clean_num_str(copay_pct)}%)",
            "clause_code": "CL-4.2",
            "amount": _clean_num_str(copay_applied),
            "note": f"{_clean_num_str(copay_pct)}% applied after deductible.",
        })
    if sum_insured_cut > 0 and sum_insured is not None:
        claim_adjustments.append({
            "label": "Sum Insured Cap",
            "clause_code": "CL-1.1",
            "amount": _clean_num_str(sum_insured_cut),
            "note": f"Net payout capped at remaining Sum Insured ({_fmt_inr(sum_insured)}).",
        })

    return {
        "verdicts": verdicts,
        "claim_adjustments": claim_adjustments,
        "summary": {
            "total_billed": _clean_num_str(total_billed),
            "eligible_subtotal": _clean_num_str(eligible_subtotal),
            "deductible_applied": _clean_num_str(deductible_applied),
            "copay_applied": _clean_num_str(copay_applied),
            "sum_insured_cut": _clean_num_str(sum_insured_cut),
            "total_likely_covered": _clean_num_str(total_likely_covered),
            "total_likely_cut": _clean_num_str(total_likely_cut),
            "total_needs_checking": _clean_num_str(total_needs_checking),
            "room_proportion_applied": room_exceeded,
            "room_daily_cap": _clean_num_str(room_cap) if room_cap is not None else None,
            "actual_daily_room_rate": _clean_num_str(inferred_room_rate) if inferred_room_rate is not None else None,
            "missing_fields": missing_fields,
        },
        "disclaimer": (
            "Estimated analysis for informational purposes only. This is NOT an insurer claim "
            "decision, legal advice, or medical advice. Always verify final coverage with your "
            "insurer or TPA."
        ),
    }
