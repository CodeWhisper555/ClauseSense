"""Export filled drafts to Markdown, DOCX (python-docx), and plaintext with bilingual DRAFT marks."""

from __future__ import annotations

import io

from docx import Document as DocxDocument

from documents.fill import DRAFT_MARK_EN, format_bilingual_draft_mark, get_draft_mark
from language.langs import validate_language
from schemas import Draft


def _ensure_bilingual_mark_present(text: str, lang: str) -> str:
    local_mark, en_mark = get_draft_mark(lang)
    bilingual = format_bilingual_draft_mark(lang)
    lines: list[str] = []
    if local_mark not in text or en_mark not in text:
        lines.append(bilingual)
        lines.append("")
    lines.append(text.strip())
    lines.extend(["", "---", bilingual])
    return "\n".join(lines).strip() + "\n"


def export_markdown(draft: Draft, lang: str | None = None) -> str:
    """Export Draft as Markdown containing the DRAFT mark in user language and English."""
    code = validate_language(lang or draft.lang)
    return _ensure_bilingual_mark_present(draft.body, code)


def export_plaintext(draft: Draft, lang: str | None = None) -> str:
    """Export Draft as plaintext containing the DRAFT mark in user language and English."""
    code = validate_language(lang or draft.lang)
    plain_body = draft.body.replace("# ", "").replace("## ", "").replace("**", "")
    return _ensure_bilingual_mark_present(plain_body, code)


def export_docx(draft: Draft, lang: str | None = None) -> bytes:
    """Export Draft as DOCX in memory with bilingual DRAFT mark in every page header and footer."""
    code = validate_language(lang or draft.lang)
    local_mark, en_mark = get_draft_mark(code)
    bilingual = format_bilingual_draft_mark(code)

    doc = DocxDocument()

    # Stamp every page header and footer via section.header / section.footer
    for section in doc.sections:
        header = section.header
        hp = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
        hp.text = f"{local_mark} | {en_mark}" if local_mark != en_mark else en_mark

        footer = section.footer
        fp = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        fp.text = f"{local_mark} | {en_mark} — Not legal advice. Consult a lawyer."

    doc.add_heading(draft.title, level=1)
    p_mark = doc.add_paragraph(bilingual)
    p_mark.runs[0].bold = True

    for para_block in draft.body.split("\n\n"):
        cleaned = para_block.strip()
        if not cleaned:
            continue
        if cleaned.startswith("# "):
            doc.add_heading(cleaned[2:].strip(), level=2)
        else:
            doc.add_paragraph(cleaned.replace("**", ""))

    if draft.citations:
        doc.add_heading("Verified Statutory Citations (English)", level=2)
        for cit in draft.citations:
            doc.add_paragraph(
                f"{cit.source_id}, {cit.section or 'Section'} (p.{cit.page or '?'}): {cit.quote}"
            )

    # Ensure final page block also carries explicit bilingual mark
    doc.add_paragraph(f"{DRAFT_MARK_EN}\n{local_mark}" if local_mark != en_mark else en_mark)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
