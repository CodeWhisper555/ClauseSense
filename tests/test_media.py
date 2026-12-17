"""Tests for media validation, document parsing, and OCR error handling."""

from __future__ import annotations

import io

from docx import Document as DocxDocument
from PIL import Image
from pypdf import PdfWriter

from media.doc_parse import parse_document
from media.ocr import ocr_image
from media.validate import validate_upload


def _blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _valid_docx_bytes(text: str) -> bytes:
    doc = DocxDocument()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _png_bytes(width: int, height: int) -> bytes:
    img = Image.new("RGB", (width, height), color=(240, 240, 240))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_validate_rejects_bad_extensions_and_tiny_images() -> None:
    res_ext = validate_upload("malware.exe", b"abc")
    assert res_ext.ok is False

    res_empty = validate_upload("empty.txt", b"")
    assert res_empty.ok is False
    assert "unreadable" in res_empty.message.lower()

    res_small_img = validate_upload("tiny.png", _png_bytes(32, 32))
    assert res_small_img.ok is False
    assert "unreadable" in res_small_img.message.lower()

    res_ok_img = validate_upload("good.png", _png_bytes(300, 300))
    assert res_ok_img.ok is True


def test_parse_txt_and_docx_page_numbered() -> None:
    txt_doc = parse_document("notes.txt", b"Clause 1: Security deposit is refundable.")
    assert txt_doc.readable is True
    assert "[Page 1]" in txt_doc.formatted_text

    docx_doc = parse_document(
        "lease.docx",
        _valid_docx_bytes("Clause 1: Tenant shall vacate with 30 days notice."),
    )
    assert docx_doc.readable is True
    assert "[Page 1]" in docx_doc.formatted_text
    assert "Tenant shall vacate" in docx_doc.formatted_text


def test_blank_pdf_returns_no_readable_text() -> None:
    blank_pdf = _blank_pdf_bytes()
    parsed = parse_document("scan_only.pdf", blank_pdf)
    assert parsed.readable is False
    assert parsed.error == "No readable text found"


def test_ocr_invalid_image_returns_unreadable() -> None:
    res = ocr_image("broken.png", b"not-an-image")
    assert res.readable is False
    assert res.error is not None
