"""Gemini API Wrapper (Structured Extraction, Embeddings).

SECURITY GUARANTEE:
Every text prompt passes through `sanitize_for_llm()` BEFORE leaving this backend.
If `GEMINI_API_KEY` is not set, methods explicitly report `mode="unavailable"`
instead of silently fabricating fallback data.
"""

from __future__ import annotations

import json
import os
from typing import Any

from app.core.pii_masker import sanitize_for_llm


DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "text-embedding-004")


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
- printed_total (string number printed as Grand Total / Net Bill Total, or null if absent)
- diagnosis (short diagnosis/procedure string or null)
- daily_room_rate (string number or null)
- room_days (integer or null)
- items: array of {{description, category, quantity, unit_price, billed_amount, room_linked, source_page, ocr_confidence}}
Allowed categories: room_rent, icu, professional_fee, medicines_diagnostics, implant, consumables, modern_treatment, unknown.
NEVER invent prices or guess missing categories — use "unknown" if unclear.
Assign ocr_confidence between 0.0 and 1.0 honestly (below 0.8 if text looks ambiguous or noisy).

Masked hospital bill text:
{redaction.masked_text}
""".strip()

    resp = client.models.generate_content(
        model=DEFAULT_MODEL,
        contents=prompt,
        config={"response_mime_type": "application/json", "temperature": 0},
    )
    parsed = json.loads(resp.text or "{}")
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
sum_insured, room_rent_daily_cap, icu_daily_cap, proportionate_deduction_applies (bool),
deductible_amount, copay_pct, excluded_categories (array), consumables_rider_active (bool),
missing_fields (array of unattached riders/annexures explicitly mentioned).
Do NOT guess missing limits — return null and add the field name to missing_fields.

Masked schedule text:
{redaction.masked_text}
""".strip()

    resp = client.models.generate_content(
        model=DEFAULT_MODEL,
        contents=prompt,
        config={"response_mime_type": "application/json", "temperature": 0},
    )
    parsed = json.loads(resp.text or "{}")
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
        model=EMBED_MODEL,
        contents=redaction.masked_text,
    )
    if getattr(resp, "embeddings", None):
        return list(resp.embeddings[0].values)
    return None
