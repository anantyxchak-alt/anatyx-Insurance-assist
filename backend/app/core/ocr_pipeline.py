"""OCR & Document Quality Gate Pipeline (Privacy-First Order).

Extraction order for photos & scanned PDF pages:
1. Digital PDF embedded text via PyMuPDF (`fitz`).
2. Local Tesseract OCR (`pytesseract`) FIRST — zero image bytes leave the server.
   Callers must mask extracted text locally (`sanitize_for_llm`) before sending
   any text to Gemini for structured parsing.
3. Gemini Vision OCR ONLY when `allow_unmasked_image_ocr=True` (explicit user
   consent acknowledging raw image bytes with unmasked IDs leave the server).
4. Pure-Python PDF text stream fallback (for uncompressed demo PDFs).
"""

from __future__ import annotations

import io
import logging
import os
import re
from typing import Any

from app.core.paths import get_sample_data_dir

logger = logging.getLogger(__name__)

MIN_CHARS_PER_PAGE = 40
MIN_QUALITY_SCORE = 0.60
LOW_OCR_CONFIDENCE_THRESHOLD = 0.80


def _ocr_image_bytes_with_gemini(image_bytes: bytes, mime_type: str) -> tuple[str, float] | None:
    """Send raw image bytes to Gemini Vision OCR (only call with explicit user consent)."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=api_key)
        from app.core.gemini_client import _generate_with_fallback

        resp = _generate_with_fallback(
            client,
            [
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                (
                    "Transcribe ALL visible printed and handwritten text verbatim from this "
                    "medical document or bill image. Preserve numbers, line items, and totals. "
                    "Do NOT summarize or invent missing text. Mark illegible words as [ILLEGIBLE]."
                ),
            ],
            {"temperature": 0},
        )
        text = (resp.text or "").strip()
        if not text:
            return "", 0.20
        illegible_hits = text.upper().count("[ILLEGIBLE]")
        penalty = min(0.55, illegible_hits * 0.12)
        score = max(0.30, min(0.95, (len(text) / 350.0) - penalty)) if len(text) >= MIN_CHARS_PER_PAGE else 0.25
        return text, round(score, 2)
    except Exception as exc:
        logger.warning("Gemini Vision OCR failed: %s", exc)
        return None


def _ocr_image_bytes_with_tesseract(image_bytes: bytes) -> tuple[str, float] | None:
    try:
        import pytesseract  # type: ignore
        from PIL import Image  # type: ignore

        img = Image.open(io.BytesIO(image_bytes))
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
        words: list[str] = []
        confs: list[float] = []
        for txt, conf in zip(data.get("text", []), data.get("conf", [])):
            clean = str(txt).strip()
            if clean:
                words.append(clean)
            try:
                c_val = float(conf)
                if c_val >= 0:
                    confs.append(c_val / 100.0)
            except (TypeError, ValueError):
                pass
        text = " ".join(words).strip()
        avg_conf = round(sum(confs) / len(confs), 2) if confs else (0.75 if len(text) >= MIN_CHARS_PER_PAGE else 0.20)
        return text, avg_conf
    except ImportError:
        return None
    except Exception as exc:
        logger.warning("Local Tesseract OCR failed: %s", exc)
        return None


def _ocr_image_privacy_first(
    image_bytes: bytes,
    mime_type: str,
    *,
    allow_unmasked_image_ocr: bool,
) -> tuple[str, float, str]:
    """Try local Tesseract FIRST; only send raw image to Gemini with explicit consent."""
    tess = _ocr_image_bytes_with_tesseract(image_bytes)
    if tess is not None and len(tess[0].strip()) >= MIN_CHARS_PER_PAGE:
        return tess[0], tess[1], "tesseract_ocr"

    if not allow_unmasked_image_ocr:
        return "", 0.0, "ocr_consent_required"

    gem = _ocr_image_bytes_with_gemini(image_bytes, mime_type)
    if gem is not None:
        return gem[0], gem[1], "gemini_vision_ocr"

    if tess is not None:
        return tess[0], tess[1], "tesseract_ocr"
    return "", 0.0, "ocr_unavailable"


def extract_text_from_document(
    file_bytes: bytes,
    *,
    filename: str = "document.pdf",
    content_type: str = "application/pdf",
    allow_unmasked_image_ocr: bool = False,
) -> tuple[list[str], float, str]:
    """Extract per-page text from a digital PDF, scanned PDF, or photo.

    Never sends raw image bytes to Gemini Vision unless `allow_unmasked_image_ocr=True`.
    """
    lower_name = filename.lower()
    is_image = content_type.startswith("image/") or lower_name.endswith(
        (".png", ".jpg", ".jpeg", ".webp")
    )

    if is_image:
        mime = content_type if content_type.startswith("image/") else (
            "image/png" if lower_name.endswith(".png") else "image/jpeg"
        )
        text, score, engine = _ocr_image_privacy_first(
            file_bytes, mime, allow_unmasked_image_ocr=allow_unmasked_image_ocr
        )
        return [text], score, engine

    # Digital PDF path first, then render scanned pages -> Tesseract FIRST -> Gemini only with consent
    try:
        import fitz  # type: ignore

        doc = fitz.open(stream=file_bytes, filetype="pdf")
        pages: list[str] = []
        scores: list[float] = []
        used_ocr_engines: set[str] = set()
        needs_consent = False

        for page in doc:
            txt = page.get_text("text").strip()
            if len(txt) >= MIN_CHARS_PER_PAGE:
                pages.append(txt)
                scores.append(min(0.99, round(len(txt) / 350.0, 2)))
            else:
                pix = page.get_pixmap(dpi=200)
                png_bytes = pix.tobytes("png")
                ocr_txt, ocr_score, ocr_eng = _ocr_image_privacy_first(
                    png_bytes, "image/png", allow_unmasked_image_ocr=allow_unmasked_image_ocr
                )
                if ocr_eng == "ocr_consent_required":
                    needs_consent = True
                    pages.append(txt)
                    scores.append(0.0)
                elif ocr_eng in ("tesseract_ocr", "gemini_vision_ocr"):
                    used_ocr_engines.add(ocr_eng)
                    pages.append(ocr_txt)
                    scores.append(ocr_score)
                else:
                    pages.append(txt)
                    scores.append(0.20)
        doc.close()
        avg_score = round(sum(scores) / max(len(scores), 1), 2) if scores else 0.20
        if needs_consent and not used_ocr_engines:
            return pages, 0.0, "ocr_consent_required"
        if used_ocr_engines:
            engine = "pymupdf+" + "+".join(sorted(used_ocr_engines))
        else:
            engine = "pymupdf"
        return pages, avg_score, engine
    except ImportError:
        pass

    return extract_text_from_pdf(file_bytes)


def extract_text_from_pdf(pdf_bytes: bytes) -> tuple[list[str], float, str]:
    """Extract per-page text and return (pages_text, quality_score, engine_used)."""
    try:
        import fitz  # type: ignore

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        pages = [page.get_text("text") for page in doc]
        doc.close()
        avg_chars = sum(len(p.strip()) for p in pages) / max(len(pages), 1)
        quality = min(0.99, round(avg_chars / 350.0, 2)) if avg_chars >= MIN_CHARS_PER_PAGE else 0.25
        return pages, quality, "pymupdf"
    except ImportError:
        pass

    raw = pdf_bytes.decode("latin-1", errors="ignore")
    chunks = re.findall(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", raw)
    cleaned = [
        c.replace("\\(", "(").replace("\\)", ")").replace("\\\\", "\\")
        for c in chunks
    ]
    text = "\n".join(cleaned)
    quality = min(0.96, round(len(text) / 350.0, 2)) if len(text) >= MIN_CHARS_PER_PAGE else 0.20
    return [text], quality, "python_fallback"


def check_scan_quality(
    quality_score: float,
    pages_text: list[str],
    *,
    engine: str | None = None,
) -> dict[str, Any]:
    """Return whether a document is readable enough to extract safely."""
    total_chars = sum(len(p.strip()) for p in pages_text)
    if engine == "ocr_consent_required":
        return {
            "readable": False,
            "quality_score": 0.0,
            "total_chars": total_chars,
            "low_confidence_threshold": LOW_OCR_CONFIDENCE_THRESHOLD,
            "code": "image_ocr_consent_required",
            "message": (
                "This file is an image or scanned PDF that local OCR (Tesseract) could not read. "
                "To protect your privacy, raw images are NOT sent to Gemini Vision automatically. "
                "Upload a digital text PDF, install Tesseract locally, or explicitly check "
                "'Allow sending raw image to Gemini Vision OCR' (only for non-sensitive/synthetic documents)."
            ),
        }

    readable = quality_score >= MIN_QUALITY_SCORE and total_chars >= MIN_CHARS_PER_PAGE
    return {
        "readable": readable,
        "quality_score": round(quality_score, 2),
        "total_chars": total_chars,
        "low_confidence_threshold": LOW_OCR_CONFIDENCE_THRESHOLD,
        "code": None if readable else "unreadable_scan",
        "message": (
            "Document text is clear and ready for extraction."
            if readable
            else (
                "This scan looks blurry or unreadable. Please upload a clearer PDF "
                "or well-lit photo."
            )
        ),
    }


def load_sample_pdf_bytes(relative_path: str) -> bytes:
    """Safely load a sample PDF from sample_data/ (local or Docker mount)."""
    sample_root = get_sample_data_dir()
    target = (sample_root / relative_path).resolve()
    if not target.is_relative_to(sample_root):
        raise ValueError("Invalid sample path")
    return target.read_bytes()
