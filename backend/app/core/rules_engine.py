"""Deterministic Python Rules Engine for Health Insurance Bill Coverage.

CRITICAL DESIGN RULE:
AI NEVER computes rupees. Every cap, proportionate deduction, exclusion,
disease-wise sub-limit, waiting period, pre-existing condition (PED) period,
package rate, deductible, co-pay, and remaining sum insured runs here with exact
Decimal math and returns a full step-by-step calculation_trace.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from app.core.item_classifier import (
    apply_deterministic_rules,
    is_admin_exclusion_term,
    is_exclusion_term,
    is_explicit_modern_trigger,
)


TWO_PLACES = Decimal("0.01")
TOTAL_TOLERANCE = Decimal("0.01")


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
    q = amount.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if q == q.to_integral_value():
        return f"₹{int(q):,}"
    return f"₹{q:,.2f}"


def _clean_num_str(amount: Decimal) -> str:
    q = amount.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if q == q.to_integral_value():
        return str(int(q))
    return format(q, "f")


def check_printed_total(
    bill_items: list[dict[str, Any]],
    printed_total: Any | None,
) -> dict[str, Any]:
    """Compare sum of extracted line items against the bill's printed total."""
    items_sum = sum(
        (
            _parse_decimal(i.get("billed_amount"), "billed_amount", min_value=Decimal("0")) or Decimal("0")
            for i in bill_items
        ),
        Decimal("0"),
    ).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    parsed_printed = _parse_decimal(
        printed_total, "printed_total", allow_none=True, min_value=Decimal("0")
    )
    if parsed_printed is None:
        return {
            "checked": False,
            "matched": True,
            "items_sum": _clean_num_str(items_sum),
            "printed_total": None,
            "difference": "0",
            "message": "No printed total provided; add one in Review to cross-check extraction.",
        }

    printed_q = parsed_printed.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    diff = (items_sum - printed_q).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    matched = abs(diff) <= TOTAL_TOLERANCE
    return {
        "checked": True,
        "matched": matched,
        "items_sum": _clean_num_str(items_sum),
        "printed_total": _clean_num_str(printed_q),
        "difference": _clean_num_str(diff),
        "message": (
            f"Bill total verified: line items sum to {_fmt_inr(items_sum)} matching printed total {_fmt_inr(printed_q)}."
            if matched
            else (
                f"Total mismatch: extracted items sum to {_fmt_inr(items_sum)}, "
                f"but the bill's printed total is {_fmt_inr(printed_q)} "
                f"(difference: {_fmt_inr(abs(diff))}). Correct the items or printed total before calculating."
            )
        ),
    }


def evaluate_bill(
    policy_limits: dict[str, Any],
    bill_items: list[dict[str, Any]],
    matched_clauses: dict[str, list[dict[str, Any]]],
    daily_room_rate: Any | None = None,
    *,
    diagnosis: str | None = None,
    printed_total: Any | None = None,
) -> dict[str, Any]:
    """Evaluate every bill line item deterministically against policy limits."""
    total_check = check_printed_total(bill_items, printed_total)
    if total_check["checked"] and not total_check["matched"]:
        raise ValueError(total_check["message"])

    sum_insured = _parse_decimal(
        policy_limits.get("sum_insured"),
        "sum_insured",
        allow_none=True,
        min_value=None,
        strictly_greater_than=Decimal("0"),
    )
    remaining_si_raw = policy_limits.get("remaining_sum_insured")
    if remaining_si_raw is not None and remaining_si_raw != "":
        effective_si = _parse_decimal(
            remaining_si_raw, "remaining_sum_insured", min_value=Decimal("0")
        )
    else:
        effective_si = sum_insured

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

    # Extended policy rules
    policy_tenure_months = _parse_decimal(
        policy_limits.get("policy_tenure_months"),
        "policy_tenure_months",
        allow_none=True,
        min_value=Decimal("0"),
    )
    ped_waiting_months = _parse_decimal(
        policy_limits.get("ped_waiting_months"),
        "ped_waiting_months",
        allow_none=True,
        min_value=Decimal("0"),
    )
    pre_existing_conditions = [
        str(c).strip().lower()
        for c in (policy_limits.get("pre_existing_conditions") or [])
        if str(c).strip()
    ]
    waiting_periods = list(policy_limits.get("waiting_periods") or [])
    disease_sublimits = list(policy_limits.get("disease_sublimits") or [])
    package_rates = list(policy_limits.get("package_rates") or [])

    if consumables_rider_active:
        excluded_categories.discard("consumables")

    # Apply deterministic ordered rules FIRST before any LLM/RAG category hints
    normalized_items = [apply_deterministic_rules(it) for it in bill_items]

    # Infer actual daily room tariff (ignore GST lines)
    inferred_room_rate = _parse_decimal(
        daily_room_rate,
        "daily_room_rate",
        allow_none=True,
        min_value=None,
        strictly_greater_than=Decimal("0"),
    )
    if inferred_room_rate is None:
        for item in normalized_items:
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

    room_exceeded = bool(
        proportionate_applies
        and room_cap is not None
        and inferred_room_rate is not None
        and inferred_room_rate > room_cap
    )

    diag_hay = (diagnosis or "").strip().lower()

    # Check claim-wide PED / waiting period triggers once from diagnosis
    active_ped_hit: str | None = None
    if (
        pre_existing_conditions
        and ped_waiting_months is not None
        and policy_tenure_months is not None
        and policy_tenure_months < ped_waiting_months
        and diag_hay
    ):
        for cond in pre_existing_conditions:
            if cond in diag_hay:
                active_ped_hit = cond
                break

    active_waiting_hit: dict[str, Any] | None = None
    for wp in waiting_periods:
        cond = str(wp.get("condition", "")).strip().lower()
        req = _parse_decimal(wp.get("months_required"), "waiting_periods.months_required", default="0", min_value=Decimal("0"))
        elapsed_raw = wp.get("months_elapsed")
        elapsed = (
            _parse_decimal(elapsed_raw, "waiting_periods.months_elapsed", default="0", min_value=Decimal("0"))
            if elapsed_raw is not None
            else policy_tenure_months
        )
        if cond and req is not None and elapsed is not None and elapsed < req and cond in diag_hay:
            active_waiting_hit = {"condition": cond, "months_required": int(req), "months_elapsed": int(elapsed)}
            break

    verdicts: list[dict[str, Any]] = []
    gst_items: list[dict[str, Any]] = []
    non_gst_lookup: list[tuple[str, dict[str, Any]]] = []
    total_billed = Decimal("0")
    eligible_subtotal = Decimal("0")
    total_cut_pre_claim = Decimal("0")
    total_needs_checking = Decimal("0")

    for item in normalized_items:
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

        # Defer GST lines to Pass 2 so they inherit their parent item's payable ratio
        if category == "gst":
            gst_items.append({
                "id": item_id,
                "description": desc,
                "billed": billed,
                "clauses": matched_clauses.get(item_id, []),
            })
            continue

        room_linked = bool(item.get("room_linked", False))
        clauses = matched_clauses.get(item_id, [])
        top_clause = clauses[0] if clauses else None
        trace: list[str] = [f"Billed amount: {_fmt_inr(billed)}"]
        item_hay = f"{desc} {diag_hay}".lower()

        # ------------------------------------------------------------------
        # Gate 0: Pre-Existing Condition (PED) Waiting Period
        # ------------------------------------------------------------------
        item_ped = active_ped_hit
        if (
            item_ped is None
            and pre_existing_conditions
            and ped_waiting_months is not None
            and policy_tenure_months is not None
            and policy_tenure_months < ped_waiting_months
        ):
            item_ped = next((c for c in pre_existing_conditions if c in desc.lower()), None)

        if item_ped and ped_waiting_months is not None and policy_tenure_months is not None:
            total_cut_pre_claim += billed
            cite = top_clause or {
                "clause_code": "PED-WAIT",
                "title": "Pre-Existing Condition Waiting Period",
                "category": "pre_existing",
                "rule_type": "pre_existing",
                "page_number": 1,
                "text": f"Pre-existing condition ({item_ped}) requires {int(ped_waiting_months)} months waiting period.",
            }
            trace.append(
                f"Declared PED '{item_ped}': {int(policy_tenure_months)} of {int(ped_waiting_months)} month(s) completed."
            )
            verdicts.append({
                "bill_item_id": item_id,
                "description": desc,
                "category": category,
                "billed_amount": _clean_num_str(billed),
                "covered_amount": "0",
                "cut_amount": _clean_num_str(billed),
                "needs_checking_amount": "0",
                "status": "likely_not_covered",
                "rule_applied": "ped_waiting_period",
                "reason_plain": (
                    f"Pre-existing condition '{item_ped}' is still inside its "
                    f"{int(ped_waiting_months)}-month waiting period "
                    f"({int(policy_tenure_months)} month(s) elapsed)."
                ),
                "uncertainty_note": None,
                "confidence": "high",
                "calculation_trace": trace,
                "citations": [cite],
            })
            continue

        # ------------------------------------------------------------------
        # Gate 0b: Specific Disease Waiting Period
        # ------------------------------------------------------------------
        item_wait = active_waiting_hit
        if item_wait is None:
            for wp in waiting_periods:
                cond = str(wp.get("condition", "")).strip().lower()
                req = _parse_decimal(wp.get("months_required"), "waiting_periods.months_required", default="0", min_value=Decimal("0"))
                elapsed_raw = wp.get("months_elapsed")
                elapsed = (
                    _parse_decimal(elapsed_raw, "waiting_periods.months_elapsed", default="0", min_value=Decimal("0"))
                    if elapsed_raw is not None
                    else policy_tenure_months
                )
                if cond and req is not None and elapsed is not None and elapsed < req and cond in desc.lower():
                    item_wait = {"condition": cond, "months_required": int(req), "months_elapsed": int(elapsed)}
                    break

        if item_wait:
            total_cut_pre_claim += billed
            cite = top_clause or {
                "clause_code": "WAIT-SPEC",
                "title": "Specified Disease Waiting Period",
                "category": "waiting_period",
                "rule_type": "waiting_period",
                "page_number": 1,
                "text": f"Condition '{item_wait['condition']}' requires {item_wait['months_required']} months waiting period.",
            }
            trace.append(
                f"Waiting period for '{item_wait['condition']}': {item_wait['months_elapsed']}/{item_wait['months_required']} month(s) completed."
            )
            verdicts.append({
                "bill_item_id": item_id,
                "description": desc,
                "category": category,
                "billed_amount": _clean_num_str(billed),
                "covered_amount": "0",
                "cut_amount": _clean_num_str(billed),
                "needs_checking_amount": "0",
                "status": "likely_not_covered",
                "rule_applied": "waiting_period_active",
                "reason_plain": (
                    f"Specified waiting period for '{item_wait['condition']}' is not yet complete "
                    f"({item_wait['months_elapsed']} of {item_wait['months_required']} months elapsed)."
                ),
                "uncertainty_note": None,
                "confidence": "high",
                "calculation_trace": trace,
                "citations": [cite],
            })
            continue

        # ------------------------------------------------------------------
        # Gate 0c: Explicit Exclusion List Checked BEFORE Retrieval
        # (ensures registration/documentation/admin fees never go unresolved)
        # ------------------------------------------------------------------
        if is_exclusion_term(desc):
            excl_clause = next(
                (c for c in clauses if c.get("rule_type") == "exclusion"),
                top_clause
                or {
                    "clause_code": "CL-5.1",
                    "title": "Exclusion: Non-Payable Consumables & Administrative Items",
                    "category": "consumables",
                    "rule_type": "exclusion",
                    "page_number": 5,
                    "text": "Listed non-payable consumables and administrative fees are excluded under CL-5.1.",
                },
            )
            is_admin = is_admin_exclusion_term(desc)
            if consumables_rider_active and not is_admin:
                eligible_subtotal += billed
                trace.append(
                    f"Base exclusion {excl_clause['clause_code']} (p.{excl_clause['page_number']}) "
                    "waived by active Consumables Waiver Rider."
                )
                v_obj = {
                    "bill_item_id": item_id,
                    "description": desc,
                    "category": "consumables",
                    "billed_amount": _clean_num_str(billed),
                    "covered_amount": _clean_num_str(billed),
                    "cut_amount": "0",
                    "needs_checking_amount": "0",
                    "status": "likely_covered",
                    "rule_applied": "consumables_rider_waiver",
                    "reason_plain": (
                        f"Covered because your Consumables Waiver Rider overrides the base "
                        f"exclusion ({excl_clause['clause_code']})."
                    ),
                    "uncertainty_note": None,
                    "confidence": "high",
                    "calculation_trace": trace,
                    "citations": [excl_clause],
                }
            else:
                total_cut_pre_claim += billed
                trace.append(f"Excluded under {excl_clause['clause_code']} (p.{excl_clause['page_number']}).")
                trace.append(f"Covered: ₹0 | Likely cut: {_fmt_inr(billed)}")
                v_obj = {
                    "bill_item_id": item_id,
                    "description": desc,
                    "category": "consumables",
                    "billed_amount": _clean_num_str(billed),
                    "covered_amount": "0",
                    "cut_amount": _clean_num_str(billed),
                    "needs_checking_amount": "0",
                    "status": "likely_not_covered",
                    "rule_applied": "exclusion",
                    "reason_plain": (
                        f"Excluded under Clause {excl_clause['clause_code']} "
                        f"({'non-payable administrative item' if is_admin else 'non-payable consumables unless a Consumables Waiver Rider is active'})."
                    ),
                    "uncertainty_note": None,
                    "confidence": "high",
                    "calculation_trace": trace,
                    "citations": [excl_clause],
                }
            verdicts.append(v_obj)
            non_gst_lookup.append((desc, v_obj))
            continue

        # ------------------------------------------------------------------
        # Gate 1: Unknown / Missing Clause / Modern Treatment (explicit trigger ONLY)
        # ------------------------------------------------------------------
        if category == "unknown" or top_clause is None:
            total_needs_checking += billed
            v_obj = {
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
                "uncertainty_note": "Weak or missing clause match — human verification required.",
                "confidence": "low",
                "calculation_trace": trace + ["Verdict held: Needs checking (no conclusive clause match)."],
                "citations": [],
            }
            verdicts.append(v_obj)
            non_gst_lookup.append((desc, v_obj))
            continue

        if category == "modern_treatment" or (
            top_clause.get("rule_type") == "needs_checking" and is_explicit_modern_trigger(desc)
        ):
            total_needs_checking += billed
            missing_hint = (
                f" Missing annexure(s): {', '.join(missing_fields)}." if missing_fields else ""
            )
            v_obj = {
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
            }
            verdicts.append(v_obj)
            non_gst_lookup.append((desc, v_obj))
            continue

        # Safety guard: if retrieval matched CL-7.1 without an explicit modern trigger, skip it
        if top_clause.get("rule_type") == "needs_checking" and not is_explicit_modern_trigger(desc):
            fallback_clauses = [c for c in clauses if c.get("rule_type") != "needs_checking"]
            if fallback_clauses:
                top_clause = fallback_clauses[0]
            else:
                total_needs_checking += billed
                v_obj = {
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
                    "uncertainty_note": "No explicit modern-treatment trigger found; human verification required.",
                    "confidence": "low",
                    "calculation_trace": trace + ["Skipped CL-7.1 (no explicit robotic/modern trigger)."],
                    "citations": [],
                }
                verdicts.append(v_obj)
                non_gst_lookup.append((desc, v_obj))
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
        # Rule 2b: Exclusions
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
        # Rule 5: Fixed-Cost Exempt Implants & Medical Devices (catheter/guidewire/balloon)
        # ------------------------------------------------------------------
        if category in ("implant", "device") or top_clause.get("rule_type") == "fixed_exempt":
            covered = billed
            eligible_subtotal += covered
            kind_label = "Medical device (covered under CL-2.2)" if category == "device" else "Fixed-MRP medical implant"
            trace.append(
                f"{kind_label}: exempt from proportionate deduction under {top_clause['clause_code']}."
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
                    f"{kind_label} is exempt from proportionate deduction under "
                    f"Clause {top_clause['clause_code']}."
                ),
                "uncertainty_note": None,
                "confidence": "high",
                "calculation_trace": trace,
                "citations": [top_clause],
            })
            continue

        # ------------------------------------------------------------------
        # Rule 6: Proportionate Deduction on Room-Linked Charges (exact Decimal ratio)
        # ------------------------------------------------------------------
        if room_exceeded and room_linked and category == "professional_fee" and room_cap is not None and inferred_room_rate is not None:
            prop_clause = next(
                (c for c in clauses if c.get("rule_type") == "proportionate"),
                top_clause,
            )
            covered = ((billed * room_cap) / inferred_room_rate).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            cut = (billed - covered).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            eligible_subtotal += covered
            total_cut_pre_claim += cut
            cap_str = _clean_num_str(room_cap)
            rate_str = _clean_num_str(inferred_room_rate)
            num_i = int(room_cap / 1000) if room_cap % 1000 == 0 else cap_str
            den_i = int(inferred_room_rate / 1000) if inferred_room_rate % 1000 == 0 else rate_str
            trace.append(
                f"Room cap {_fmt_inr(room_cap)} ÷ actual {_fmt_inr(inferred_room_rate)} "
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
                    f"exceeded the {_fmt_inr(room_cap)}/day cap ({prop_clause['clause_code']})."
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
                "claim-level sub-limit, deductible, co-pay, and remaining sum insured."
            ),
            "uncertainty_note": None,
            "confidence": "high",
            "calculation_trace": trace,
            "citations": [top_clause],
        })

    # ----------------------------------------------------------------------
    # Pass 2: GST Lines Inherit Their Parent Line Item's Payable Ratio
    # ----------------------------------------------------------------------
    all_non_gst_verdicts = list(verdicts)
    for g in gst_items:
        g_id = g["id"]
        g_desc = g["description"]
        g_billed: Decimal = g["billed"]
        parent_hint = g_desc.lower().split(" on ")[-1].strip() if " on " in g_desc.lower() else ""
        parent_verdict = None
        if parent_hint:
            parent_verdict = next(
                (v for v in all_non_gst_verdicts if parent_hint in v["description"].lower()),
                None,
            )
            if parent_verdict is None:
                p_tokens = {t for t in parent_hint.split() if len(t) > 2}
                if p_tokens:
                    best = max(
                        all_non_gst_verdicts,
                        key=lambda v: len(p_tokens & set(v["description"].lower().split())),
                        default=None,
                    )
                    if best and len(p_tokens & set(best["description"].lower().split())) > 0:
                        parent_verdict = best

        if parent_verdict is None or parent_verdict.get("status") == "needs_checking":
            total_needs_checking += g_billed
            verdicts.append({
                "bill_item_id": g_id,
                "description": g_desc,
                "category": "gst",
                "billed_amount": _clean_num_str(g_billed),
                "covered_amount": "0",
                "cut_amount": "0",
                "needs_checking_amount": _clean_num_str(g_billed),
                "status": "needs_checking",
                "rule_applied": "gst_parent_unresolved",
                "reason_plain": (
                    "Could not match this GST line to a verified parent bill item. "
                    "Please confirm its taxable parent item."
                ),
                "uncertainty_note": "GST inherits parent item's payable ratio.",
                "confidence": "low",
                "calculation_trace": [f"Billed amount: {_fmt_inr(g_billed)}", "Parent item unresolved -> Needs checking."],
                "citations": [],
            })
            continue

        p_billed = Decimal(str(parent_verdict["billed_amount"]))
        p_covered = Decimal(str(parent_verdict["covered_amount"]))
        if p_billed <= 0:
            g_covered = Decimal("0")
        else:
            g_covered = ((g_billed * p_covered) / p_billed).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        g_cut = (g_billed - g_covered).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        eligible_subtotal += g_covered
        total_cut_pre_claim += g_cut
        status = "likely_covered" if g_cut == 0 else "likely_not_covered"
        verdicts.append({
            "bill_item_id": g_id,
            "description": g_desc,
            "category": "gst",
            "billed_amount": _clean_num_str(g_billed),
            "covered_amount": _clean_num_str(g_covered),
            "cut_amount": _clean_num_str(g_cut),
            "needs_checking_amount": "0",
            "status": status,
            "rule_applied": "gst_parent_ratio",
            "reason_plain": (
                f"GST follows parent item '{parent_verdict['description']}' payable ratio "
                f"({_fmt_inr(p_covered)} / {_fmt_inr(p_billed)})."
            ),
            "uncertainty_note": None,
            "confidence": "high",
            "calculation_trace": [
                f"Billed amount: {_fmt_inr(g_billed)}",
                f"Parent '{parent_verdict['description']}': {_fmt_inr(p_covered)} ÷ {_fmt_inr(p_billed)} paid",
                f"GST covered: {_fmt_inr(g_covered)} | Cut: {_fmt_inr(g_cut)}",
            ],
            "citations": parent_verdict.get("citations", []),
        })

    # ----------------------------------------------------------------------
    # Claim-Level Adjustments:
    #   Package Rate -> Disease Sub-Limit -> Deductible -> Co-Pay -> Remaining SI
    # ----------------------------------------------------------------------
    running = eligible_subtotal
    claim_adjustments: list[dict[str, str]] = []
    combined_hay = " ".join([diag_hay] + [str(i.get("description", "")).lower() for i in bill_items])

    package_rate_cut = Decimal("0")
    for pkg in package_rates:
        proc = str(pkg.get("procedure", "")).strip().lower()
        max_amt = _parse_decimal(pkg.get("max_amount"), "package_rates.max_amount", min_value=Decimal("0"))
        if proc and max_amt is not None and proc in combined_hay and running > max_amt:
            package_rate_cut = (running - max_amt).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            running = max_amt
            claim_adjustments.append({
                "label": f"Package Rate Cap ({proc.title()})",
                "clause_code": str(pkg.get("clause_code") or "PKG-1"),
                "amount": _clean_num_str(package_rate_cut),
                "note": f"Claim capped at agreed hospital package rate ({_fmt_inr(max_amt)}).",
            })
            break

    disease_sublimit_cut = Decimal("0")
    for sub in disease_sublimits:
        cond = str(sub.get("condition", "")).strip().lower()
        limit_amt = _parse_decimal(sub.get("limit"), "disease_sublimits.limit", min_value=Decimal("0"))
        if cond and limit_amt is not None and cond in combined_hay and running > limit_amt:
            disease_sublimit_cut = (running - limit_amt).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            running = limit_amt
            claim_adjustments.append({
                "label": f"Disease Sub-Limit ({cond.title()})",
                "clause_code": str(sub.get("clause_code") or "SUB-1"),
                "amount": _clean_num_str(disease_sublimit_cut),
                "note": f"Disease-wise cap of {_fmt_inr(limit_amt)} applied.",
            })
            break

    deductible_applied = Decimal("0")
    if deductible_amount > 0 and running > 0:
        deductible_applied = min(deductible_amount, running).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        running -= deductible_applied
        claim_adjustments.append({
            "label": "Annual Aggregate Deductible",
            "clause_code": "CL-4.1",
            "amount": _clean_num_str(deductible_applied),
            "note": f"Subtracted from eligible subtotal {_fmt_inr(eligible_subtotal)}.",
        })

    copay_applied = Decimal("0")
    if copay_pct > 0 and running > 0:
        copay_applied = (running * (copay_pct / Decimal("100"))).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        running -= copay_applied
        claim_adjustments.append({
            "label": f"Co-Payment ({_clean_num_str(copay_pct)}%)",
            "clause_code": "CL-4.2",
            "amount": _clean_num_str(copay_applied),
            "note": f"{_clean_num_str(copay_pct)}% applied after deductible.",
        })

    sum_insured_cut = Decimal("0")
    if effective_si is not None and running > effective_si:
        sum_insured_cut = (running - effective_si).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        running = effective_si
        label = (
            "Remaining Sum Insured Cap"
            if remaining_si_raw is not None and remaining_si_raw != ""
            else "Sum Insured Cap"
        )
        claim_adjustments.append({
            "label": label,
            "clause_code": "CL-1.1",
            "amount": _clean_num_str(sum_insured_cut),
            "note": f"Net payout capped at remaining Sum Insured ({_fmt_inr(effective_si)}).",
        })
    elif effective_si is None and "sum_insured" not in missing_fields:
        missing_fields.append("sum_insured")

    total_likely_covered = running.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    total_likely_cut = (
        total_cut_pre_claim
        + package_rate_cut
        + disease_sublimit_cut
        + deductible_applied
        + copay_applied
        + sum_insured_cut
    ).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    return {
        "verdicts": verdicts,
        "claim_adjustments": claim_adjustments,
        "total_check": total_check,
        "summary": {
            "total_billed": _clean_num_str(total_billed),
            "eligible_subtotal": _clean_num_str(eligible_subtotal),
            "package_rate_cut": _clean_num_str(package_rate_cut),
            "disease_sublimit_cut": _clean_num_str(disease_sublimit_cut),
            "deductible_applied": _clean_num_str(deductible_applied),
            "copay_applied": _clean_num_str(copay_applied),
            "sum_insured_cut": _clean_num_str(sum_insured_cut),
            "total_likely_covered": _clean_num_str(total_likely_covered),
            "total_likely_cut": _clean_num_str(total_likely_cut),
            "total_needs_checking": _clean_num_str(total_needs_checking),
            "room_proportion_applied": room_exceeded,
            "room_daily_cap": _clean_num_str(room_cap) if room_cap is not None else None,
            "actual_daily_room_rate": _clean_num_str(inferred_room_rate) if inferred_room_rate is not None else None,
            "remaining_sum_insured": _clean_num_str(effective_si) if effective_si is not None else None,
            "missing_fields": missing_fields,
        },
        "disclaimer": (
            "Estimated analysis for informational purposes only. This is NOT an insurer claim "
            "decision, legal advice, or medical advice. Always verify final coverage with your "
            "insurer or TPA."
        ),
    }
