from __future__ import annotations

import os
from typing import Optional

import TxtBot.config as txtbot_config

ENABLE_OCR_FALLBACK = txtbot_config.ENABLE_OCR_FALLBACK
OCR_LANG = txtbot_config.OCR_LANG
MIN_EXTRACTED_CHARS = txtbot_config.MIN_EXTRACTED_CHARS



def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract text from a PDF.

    Backends are tried in order:
    1. PyMuPDF (fitz)
    2. pdfplumber
    3. OCR fallback via pytesseract/pdf2image, if enabled
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    text = ""
    last_err = None

    try:
        text = _extract_text_pymupdf(pdf_path)
    except Exception as e:
        last_err = e

    if not text.strip():
        try:
            text = _extract_text_pdfplumber(pdf_path)
        except Exception as e:
            last_err = e

    if not text.strip() and ENABLE_OCR_FALLBACK:
        try:
            text = _extract_text_ocr(pdf_path, lang=OCR_LANG)
        except Exception as e:
            last_err = e

    if not text.strip():
        message = "No text extracted from the PDF using any available backend."
        if last_err is not None:
            message += f" Last backend error: {last_err}"
        raise RuntimeError(message)

    return text


def _extract_text_pymupdf(pdf_path: str) -> str:
    try:
        import fitz  # PyMuPDF
    except Exception as e:
        raise RuntimeError(
            "PyMuPDF is required for PDF text extraction. Install: pip install pymupdf"
        ) from e

    doc = fitz.open(pdf_path)
    parts = []
    for page in doc:
        parts.append(page.get_text("text") or "")
    doc.close()
    return "\n".join(p.strip() for p in parts if p and p.strip()).strip()


def _extract_text_ocr(pdf_path: str, lang: str = "eng") -> str:
    # OCR fallback is optional and requires extra dependencies.
    try:
        from pdf2image import convert_from_path
    except Exception as e:
        raise RuntimeError(
            "OCR fallback requires pdf2image. Install: pip install pdf2image"
        ) from e

    # We rely on the existing repository's OCR helper.
    # `ocr.py` expects PIL images internally, so we can feed it page images directly
    # by temporarily writing each page to a temp file.
    import tempfile
    from ocr import ocr_image_to_text

    images = convert_from_path(pdf_path, dpi=300)
    out_parts = []

    with tempfile.TemporaryDirectory() as tmp:
        for idx, img in enumerate(images):
            img_path = os.path.join(tmp, f"page_{idx}.png")
            img.save(img_path, "PNG")
            out_parts.append(ocr_image_to_text(img_path, lang=lang))

    return "\n".join(p.strip() for p in out_parts if p and p.strip()).strip()

