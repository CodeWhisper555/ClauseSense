"""In-memory document parsing for PDF, DOCX, and TXT with page numbers."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader

from language.normalize import normalize_text
from media.validate import validate_upload


@dataclass
class ParsedDocument:
    filename: str
    pages: list[tuple[int, str]] = field(default_factory=list)
    formatted_text: str = ""
    readable: bool = True
    error: str | None = None


def _format_pages(pages: list[tuple[int, str]]) -> str:
    blocks = [f"[Page {num}]\n{text}" for num, text in pages if text.strip()]
    return "\n\n".join(blocks).strip()


def _parse_pdf_bytes(data: bytes) -> list[tuple[int, str]]:
    pages: list[tuple[int, str]] = []
    reader = PdfReader(io.BytesIO(data))
    for idx, page in enumerate(reader.pages, start=1):
        txt = normalize_text(page.extract_text() or "")
        pages.append((idx, txt))

    if any(txt for _, txt in pages):
        return pages

    # Optional pdfplumber fallback if installed
    try:
        import pdfplumber  # type: ignore[import-not-found]

        plumber_pages: list[tuple[int, str]] = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                txt = normalize_text(page.extract_text() or "")
                plumber_pages.append((idx, txt))
        return plumber_pages
    except ImportError:
        return pages


def _parse_docx_bytes(data: bytes) -> list[tuple[int, str]]:
    doc = DocxDocument(io.BytesIO(data))
    lines = [normalize_text(p.text) for p in doc.paragraphs if normalize_text(p.text)]
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(normalize_text(cell.text) for cell in row.cells if cell.text.strip())
            if row_text:
                lines.append(row_text)
    return [(1, "\n".join(lines).strip())]


def _parse_txt_bytes(data: bytes) -> list[tuple[int, str]]:
    try:
        raw = data.decode("utf-8")
    except UnicodeDecodeError:
        raw = data.decode("latin-1", errors="replace")
    return [(1, normalize_text(raw))]


def parse_document(filename: str, data: bytes) -> ParsedDocument:
    """Parse PDF, DOCX, or TXT bytes into page-numbered text."""
    validation = validate_upload(filename, data)
    if not validation.ok:
        return ParsedDocument(
            filename=filename,
            pages=[],
            formatted_text="",
            readable=False,
            error=validation.message,
        )

    ext = Path(filename).suffix.lower()
    try:
        if ext == ".pdf":
            pages = _parse_pdf_bytes(data)
        elif ext == ".docx":
            pages = _parse_docx_bytes(data)
        elif ext == ".txt":
            pages = _parse_txt_bytes(data)
        else:
            return ParsedDocument(
                filename=filename,
                readable=False,
                error=f"Unsupported document format: {ext}",
            )
    except Exception as exc:  # noqa: BLE001 - surface clean unreadable message
        return ParsedDocument(
            filename=filename,
            readable=False,
            error=f"Unreadable document ({exc})",
        )

    non_empty_pages = [(num, text) for num, text in pages if text.strip()]
    if not non_empty_pages:
        return ParsedDocument(
            filename=filename,
            pages=pages,
            formatted_text="",
            readable=False,
            error="No readable text found",
        )

    return ParsedDocument(
        filename=filename,
        pages=non_empty_pages,
        formatted_text=_format_pages(non_empty_pages),
        readable=True,
        error=None,
    )
