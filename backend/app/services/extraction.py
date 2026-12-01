"""Stage 1–2: PDF text extraction with OCR fallback for scanned pages.

Order of attempts per page:
  1. PyMuPDF native text layer (fast)
  2. pdfplumber (sometimes better on tables / odd encodings)
  3. Tesseract OCR on a rendered page image (scanned PDFs)
"""
from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from pathlib import Path

from ..config import settings

log = logging.getLogger(__name__)

MIN_CHARS_PER_PAGE = 40  # below this a page is treated as scanned


@dataclass
class ExtractionResult:
    text: str
    page_count: int
    ocr_used: bool
    ocr_pages: int = 0
    warnings: list[str] | None = None


def _ocr_available() -> bool:
    try:
        import pytesseract

        if settings.TESSERACT_CMD and Path(settings.TESSERACT_CMD).exists():
            pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def _ocr_page(page) -> str:
    import pytesseract
    from PIL import Image

    pix = page.get_pixmap(dpi=300)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    return pytesseract.image_to_string(img, config="--psm 6")


def extract_pdf(path: str | Path) -> ExtractionResult:
    import fitz  # PyMuPDF

    path = Path(path)
    warnings: list[str] = []
    pages_text: list[str] = []
    ocr_pages = 0
    ocr_ok: bool | None = None

    with fitz.open(path) as doc:
        page_count = doc.page_count
        plumber = None
        for i, page in enumerate(doc):
            text = page.get_text("text") or ""
            if len(text.strip()) < MIN_CHARS_PER_PAGE:
                # try pdfplumber
                try:
                    import pdfplumber

                    if plumber is None:
                        plumber = pdfplumber.open(str(path))
                    alt = plumber.pages[i].extract_text() or ""
                    if len(alt.strip()) > len(text.strip()):
                        text = alt
                except Exception as e:  # pragma: no cover
                    log.debug("pdfplumber failed on page %s: %s", i, e)
            if len(text.strip()) < MIN_CHARS_PER_PAGE:
                if ocr_ok is None:
                    ocr_ok = _ocr_available()
                    if not ocr_ok:
                        warnings.append(
                            "Some pages look scanned but Tesseract OCR is not installed/configured; "
                            "those pages were skipped. Install Tesseract and set TESSERACT_CMD."
                        )
                if ocr_ok:
                    try:
                        text = _ocr_page(page)
                        ocr_pages += 1
                    except Exception as e:
                        warnings.append(f"OCR failed on page {i + 1}: {e}")
            pages_text.append(text)
        if plumber is not None:
            plumber.close()

    full = "\n\n".join(f"[[PAGE {i + 1}]]\n{t.strip()}" for i, t in enumerate(pages_text))
    return ExtractionResult(text=full, page_count=page_count, ocr_used=ocr_pages > 0, ocr_pages=ocr_pages, warnings=warnings)


def extract_any(path: str | Path) -> ExtractionResult:
    """Supports PDF, images (OCR) and plain text files."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(path)
    if suffix in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}:
        if not _ocr_available():
            return ExtractionResult("", 1, False, warnings=["Tesseract OCR is not installed; cannot read images."])
        import pytesseract
        from PIL import Image

        return ExtractionResult(pytesseract.image_to_string(Image.open(path)), 1, True, 1)
    if suffix in {".txt", ".md"}:
        return ExtractionResult(path.read_text(encoding="utf-8", errors="ignore"), 1, False)
    raise ValueError(f"Unsupported file type: {suffix}")


def strip_page_markers(text: str) -> str:
    import re

    return re.sub(r"\[\[PAGE \d+\]\]\n?", "", text)
