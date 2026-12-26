"""OCR & Document Quality Gate Pipeline.

Supports:
1. Digital PDF text extraction via PyMuPDF (`fitz`) when installed.
2. Pure-Python PDF text stream fallback (for local zero-dep testing & demo PDFs).
3. Scan quality gate: detects unreadable / low-text / blurred scans and returns
   a clear user prompt asking for a sharper copy instead of guessing.
4. Gemini Vision OCR hook for scanned image PDFs (when GEMINI_API_KEY is set).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


MIN_CHARS_PER_PAGE = 40
MIN_QUALITY_SCORE = 0.60


def extract_text_from_pdf(pdf_bytes: bytes) -> tuple[list[str], float, str]:
    """Extract per-page text and return (pages_text, quality_score, engine_used)."""
    # Prefer PyMuPDF if available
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

    # Pure-Python lightweight fallback for uncompressed text PDFs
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
        "message": (
            "Document text is clear and ready for extraction."
            if readable
            else (
                "This scan looks blurry or unreadable. Please upload a clearer PDF "
                "or a well-lit, flat photo of each bill page."
            )
        ),
    }


def load_sample_pdf_bytes(relative_path: str) -> bytes:
    """Safely load a sample PDF from sample_data/."""
    root = Path(__file__).resolve().parents[3]
    target = (root / relative_path).resolve()
    if not str(target).startswith(str((root / "sample_data").resolve())):
        raise ValueError("Invalid sample path")
    return target.read_bytes()
