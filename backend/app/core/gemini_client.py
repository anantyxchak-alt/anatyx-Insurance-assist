"""Gemini API Wrapper (Structured Extraction, Embeddings).

SECURITY GUARANTEE:
Every text prompt passes through `sanitize_for_llm()` BEFORE leaving this backend.
If `GEMINI_API_KEY` is not set, methods explicitly report `mode="unavailable"`
instead of silently fabricating fallback data.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any

from app.core.item_classifier import apply_deterministic_rules
from app.core.pii_masker import sanitize_for_llm

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_FALLBACK_MODELS = ("gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-3.6-flash")
EMBED_MODEL = "gemini-embedding-001"


class GeminiUnavailableError(RuntimeError):
    """Raised when Gemini returns temporary 503/429/504 errors across all fallback models."""


def _get_model_chain() -> list[str]:
    primary = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    extra_raw = os.getenv("GEMINI_FALLBACK_MODELS", "").strip()
    extras = (
        [m.strip() for m in extra_raw.split(",") if m.strip()]
        if extra_raw
        else list(DEFAULT_FALLBACK_MODELS)
    )
    chain: list[str] = []
    for m in [primary, *extras]:
        if m not in chain:
            chain.append(m)
    return chain


def _is_transient_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    if code in (429, 500, 502, 503, 504):
        return True
    msg = str(exc).upper()
    return any(tok in msg for tok in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "HIGH DEMAND", "504", "DEADLINE_EXCEEDED"))


def _generate_with_fallback(client: Any, contents: Any, config: dict[str, Any]) -> Any:
    """Call Gemini with automatic retry and fallback across Flash models on 503/429."""
    last_exc: Exception | None = None
    for model in _get_model_chain():
        for attempt in range(2):
            try:
                return client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=config,
                )
            except Exception as exc:
                last_exc = exc
                if not _is_transient_error(exc):
                    raise
                logger.warning(
                    "Gemini model %s returned transient error (attempt %d): %s",
                    model,
                    attempt + 1,
                    exc,
                )
                if attempt == 0:
                    time.sleep(0.8)
    raise GeminiUnavailableError(
        "Gemini is temporarily experiencing high demand across fallback models. Please retry in a few seconds."
    ) from last_exc


def _normalize_numeric_str(value: Any) -> str | None:
    """Strip currency symbols, commas, %, and trailing '/ day' from LLM numeric fields."""
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    cleaned = str(value).strip()
    cleaned = re.sub(r"(?i)\b(?:rs\.?|inr)\b", "", cleaned)
    cleaned = cleaned.replace("₹", "").replace(",", "")
    cleaned = re.sub(r"(?i)/\s*(?:day|month|year|eye|claim|stay)\b", "", cleaned)
    cleaned = cleaned.replace("%", "").strip()
    if not cleaned:
        return None
    m = re.match(r"^-?\d+(?:\.\d+)?$", cleaned)
    return m.group(0) if m else cleaned


def _get_embed_model() -> str:
    return os.getenv("GEMINI_EMBED_MODEL", EMBED_MODEL).strip() or EMBED_MODEL


def _get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    try:
        from google import genai  # type: ignore

        return genai.Client(api_key=api_key)
    except ImportError:
        return None


def gemini_enabled() -> bool:
    return bool(os.getenv("GEMINI_API_KEY")) and _get_client() is not None


def extract_bill_items_with_gemini(
    raw_bill_text: str, extra_names: list[str] | None = None
) -> dict[str, Any]:
    """Extract structured hospital bill line items via Gemini after masking PII."""
    redaction = sanitize_for_llm(raw_bill_text, extra_names=extra_names)
    client = _get_client()
    if client is None:
        return {
            "mode": "unavailable",
            "pii_redactions": redaction.counts_by_type,
            "masked_preview": redaction.masked_text[:600],
            "items": [],
            "note": "GEMINI_API_KEY is not configured; live bill extraction is unavailable.",
        }

    prompt = f"""
You are a medical billing extraction parser. Extract ONLY facts explicitly present in the masked bill text.
Return strict JSON with keys:
- printed_total (plain numeric string with NO commas or currency symbols, e.g. "110000", or null if absent)
- diagnosis (short diagnosis/procedure string or null)
- daily_room_rate (plain numeric string with NO commas/currency symbols, or null)
- room_days (integer or null)
- items: array of {{description, category, quantity, unit_price, billed_amount, room_linked, source_page, ocr_confidence}}
All numeric fields (quantity, unit_price, billed_amount) MUST be plain numeric strings with NO commas, "Rs.", or "₹" (e.g. "24000").
Allowed categories: room_rent, icu, professional_fee, medicines_diagnostics, implant, device, consumables, gst, modern_treatment, unknown.
NEVER invent prices or guess missing categories — use "unknown" if unclear.
Assign ocr_confidence between 0.0 and 1.0 honestly (below 0.8 if text looks ambiguous or noisy).

Masked hospital bill text:
{redaction.masked_text}
""".strip()

    resp = _generate_with_fallback(
        client,
        prompt,
        {"response_mime_type": "application/json", "temperature": 0},
    )
    parsed = json.loads(resp.text or "{}")
    if "printed_total" in parsed:
        parsed["printed_total"] = _normalize_numeric_str(parsed.get("printed_total"))
    if "daily_room_rate" in parsed:
        parsed["daily_room_rate"] = _normalize_numeric_str(parsed.get("daily_room_rate"))
    normalized_items: list[dict[str, Any]] = []
    for item in parsed.get("items") or []:
        if isinstance(item, dict):
            item["quantity"] = _normalize_numeric_str(item.get("quantity")) or "1"
            item["unit_price"] = _normalize_numeric_str(item.get("unit_price")) or "0"
            item["billed_amount"] = _normalize_numeric_str(item.get("billed_amount")) or "0"
            if isinstance(item.get("category"), str):
                item["category"] = item["category"].strip().lower()
            normalized_items.append(apply_deterministic_rules(item))
    parsed["items"] = normalized_items
    parsed["mode"] = "gemini_live"
    parsed["pii_redactions"] = redaction.counts_by_type
    parsed["masked_preview"] = redaction.masked_text[:600]
    return parsed


def extract_policy_limits_with_gemini(
    raw_schedule_text: str, extra_names: list[str] | None = None
) -> dict[str, Any]:
    """Extract structured policy schedule limits via Gemini after masking PII."""
    redaction = sanitize_for_llm(raw_schedule_text, extra_names=extra_names)
    client = _get_client()
    if client is None:
        return {
            "mode": "unavailable",
            "pii_redactions": redaction.counts_by_type,
            "limits": None,
        }

    prompt = f"""
Extract health insurance policy limits as strict JSON with keys:
sum_insured, remaining_sum_insured, room_rent_daily_cap, icu_daily_cap,
proportionate_deduction_applies (bool), deductible_amount, copay_pct,
excluded_categories (lowercase array), consumables_rider_active (bool),
policy_tenure_months (integer or null), ped_waiting_months (integer or null),
missing_fields (array of unattached riders/annexures explicitly mentioned).
All numeric fields MUST be plain numeric strings with NO commas, "Rs.", "₹", "%", or "/ day" (e.g. "500000", "5000", "10").
Do NOT guess missing limits — return null and add the field name to missing_fields.

Masked schedule text:
{redaction.masked_text}
""".strip()

    resp = _generate_with_fallback(
        client,
        prompt,
        {"response_mime_type": "application/json", "temperature": 0},
    )
    parsed = json.loads(resp.text or "{}")
    if isinstance(parsed, dict):
        for key in (
            "sum_insured",
            "remaining_sum_insured",
            "room_rent_daily_cap",
            "icu_daily_cap",
            "deductible_amount",
            "copay_pct",
        ):
            if key in parsed:
                parsed[key] = _normalize_numeric_str(parsed.get(key))
        if isinstance(parsed.get("excluded_categories"), list):
            parsed["excluded_categories"] = [
                str(c).strip().lower() for c in parsed["excluded_categories"] if str(c).strip()
            ]
    return {
        "mode": "gemini_live",
        "pii_redactions": redaction.counts_by_type,
        "limits": parsed,
    }


def embed_text_with_gemini(text: str) -> list[float] | None:
    """Create a 768-dim embedding vector via Gemini text-embedding-004."""
    client = _get_client()
    if client is None:
        return None
    redaction = sanitize_for_llm(text)
    resp = client.models.embed_content(
        model=_get_embed_model(),
        contents=redaction.masked_text,
    )
    if getattr(resp, "embeddings", None):
        return list(resp.embeddings[0].values)
    return None
