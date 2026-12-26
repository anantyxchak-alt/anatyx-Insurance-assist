"""OCR & Document Quality Gate Pipeline.

Supports:
1. Digital PDF text extraction via PyMuPDF (`fitz`).
2. Scanned PDFs & photos (`.png`, `.jpg`, `.jpeg`, `.webp`) via:
   - Gemini Vision OCR (when `GEMINI_API_KEY` is configured)
   - Local `pytesseract` OCR fallback (if installed)
3. Pure-Python PDF text stream fallback (for uncompressed demo PDFs).
4. Scan quality gate: detects unreadable / low-text / blurred scans and returns
   a clear prompt asking for a sharper copy instead of guessing.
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
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=api_key)
        model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        resp = client.models.generate_content(
            model=model,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                (
                    "Transcribe ALL visible printed and handwritten text verbatim from this "
                    "medical document or bill image. Preserve numbers, line items, and totals. "
                    "Do NOT summarize or invent missing text. Mark illegible words as [ILLEGIBLE]."
                ),
            ],
            config={"temperature": 0},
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
    except Exception:
        return None


def extract_text_from_document(
    file_bytes: bytes,
    *,
    filename: str = "document.pdf",
    content_type: str = "application/pdf",
) -> tuple[list[str], float, str]:
    """Extract per-page text from a digital PDF, scanned PDF, or photo."""
    lower_name = filename.lower()
    is_image = content_type.startswith("image/") or lower_name.endswith(
        (".png", ".jpg", ".jpeg", ".webp")
    )

    if is_image:
        mime = content_type if content_type.startswith("image/") else (
            "image/png" if lower_name.endswith(".png") else "image/jpeg"
        )
        gem = _ocr_image_bytes_with_gemini(file_bytes, mime)
        if gem is not None:
            return [gem[0]], gem[1], "gemini_vision_ocr"
        tess = _ocr_image_bytes_with_tesseract(file_bytes)
        if tess is not None:
            return [tess[0]], tess[1], "tesseract_ocr"
        return [""], 0.0, "ocr_unavailable"

    # Digital PDF path first, then render scanned pages for OCR if text is sparse
    try:
        import fitz  # type: ignore

        doc = fitz.open(stream=file_bytes, filetype="pdf")
        pages: list[str] = []
        scores: list[float] = []
        used_ocr = False
        engine = "pymupdf"

        for page in doc:
            txt = page.get_text("text").strip()
            if len(txt) >= MIN_CHARS_PER_PAGE:
                pages.append(txt)
                scores.append(min(0.99, round(len(txt) / 350.0, 2)))
            else:
                # Scanned page -> render PNG and run OCR if available
                pix = page.get_pixmap(dpi=200)
                png_bytes = pix.tobytes("png")
                ocr_res = _ocr_image_bytes_with_gemini(png_bytes, "image/png")
                if ocr_res is not None:
                    pages.append(ocr_res[0])
                    scores.append(ocr_res[1])
                    used_ocr = True
                    engine = "pymupdf+gemini_vision_ocr"
                else:
                    tess_res = _ocr_image_bytes_with_tesseract(png_bytes)
                    if tess_res is not None:
                        pages.append(tess_res[0])
                        scores.append(tess_res[1])
                        used_ocr = True
                        engine = "pymupdf+tesseract_ocr"
                    else:
                        pages.append(txt)
                        scores.append(0.20)
        doc.close()
        avg_score = round(sum(scores) / max(len(scores), 1), 2) if scores else 0.20
        return pages, avg_score, engine if used_ocr or pages else "pymupdf"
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


def check_scan_quality(quality_score: float, pages_text: list[str]) -> dict[str, Any]:
    """Return whether a document is readable enough to extract safely."""
    total_chars = sum(len(p.strip()) for p in pages_text)
    readable = quality_score >= MIN_QUALITY_SCORE and total_chars >= MIN_CHARS_PER_PAGE
    return {
        "readable": readable,
        "quality_score": round(quality_score, 2),
        "total_chars": total_chars,
        "low_confidence_threshold": LOW_OCR_CONFIDENCE_THRESHOLD,
        "message": (
            "Document text is clear and ready for extraction."
            if readable
            else (
                "This scan looks blurry or unreadable (or OCR is unavailable without "
                "GEMINI_API_KEY / Tesseract). Please upload a clearer PDF or well-lit photo."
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
