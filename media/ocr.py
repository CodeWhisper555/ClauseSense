"""In-memory OCR extraction for uploaded images via Pillow + pytesseract."""

from __future__ import annotations

import io

from PIL import Image

from language.normalize import normalize_text
from media.doc_parse import ParsedDocument
from media.validate import validate_upload


def ocr_image(filename: str, data: bytes, lang_hint: str = "eng") -> ParsedDocument:
    """Extract page-numbered text from image bytes using pytesseract."""
    validation = validate_upload(filename, data)
    if not validation.ok:
        return ParsedDocument(
            filename=filename,
            readable=False,
            error=validation.message,
        )

    try:
        import pytesseract  # type: ignore[import-not-found]
    except ImportError:
        return ParsedDocument(
            filename=filename,
            readable=False,
            error="OCR unavailable: pytesseract is not installed.",
        )

    try:
        with Image.open(io.BytesIO(data)) as img:
            rgb = img.convert("RGB")
            extracted = pytesseract.image_to_string(rgb, lang=lang_hint)
    except Exception as exc:  # noqa: BLE001
        return ParsedDocument(
            filename=filename,
            readable=False,
            error=f"OCR engine unavailable or image unreadable ({exc})",
        )

    cleaned = normalize_text(extracted)
    if not cleaned:
        return ParsedDocument(
            filename=filename,
            readable=False,
            error="No readable text found",
        )

    pages = [(1, cleaned)]
    return ParsedDocument(
        filename=filename,
        pages=pages,
        formatted_text=f"[Page 1]\n{cleaned}",
        readable=True,
        error=None,
    )
