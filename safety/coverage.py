"""Finalised coverage enforcement for law-backed vs guided packs."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from config import LAWS_DIR, PACKS_DIR
from knowledge.packs import load_pack, missing_document_notice
from schemas import CitationMetadata, LawChunk, PackConfig

_ILLEGAL_WORD_RE = re.compile(r"\billegal\b", re.IGNORECASE)

GUIDED_NO_LAW_HEADER = "No verified law loaded"
GUIDED_FALLBACK_BODY = (
    "No verified law loaded for this category. "
    "Automated guidance cannot state statutory sections, deadlines, fees, or forums. "
    "Please share your facts carefully and consult a qualified lawyer or free legal-aid clinic (NALSA 15100)."
)


def get_category_coverage(
    category: str,
    laws_dir: Path | None = None,
    packs_dir: Path | None = None,
) -> Literal["law-backed", "guided"]:
    """Determine whether a category is law-backed or guided from pack.json + laws/."""
    try:
        pack = load_pack(
            category,
            packs_dir=packs_dir or PACKS_DIR,
            laws_dir=laws_dir or LAWS_DIR,
        )
        return pack.coverage_level
    except (FileNotFoundError, ValueError):
        return "guided"


def format_guided_guidance(pack: PackConfig | None = None) -> str:
    """Return safe guided-pack message containing zero sections, deadlines, fees, or forums."""
    note = f" ({pack.coverage_note})" if pack and pack.coverage_note else ""
    return f"{GUIDED_NO_LAW_HEADER}{note}. {GUIDED_FALLBACK_BODY}"


def enforce_non_advisory_phrasing(text: str, uses_state_law: bool = False) -> str:
    """Enforce Rule 9 phrasing: never say 'illegal'; caveat state-law applicability."""
    cleaned = _ILLEGAL_WORD_RE.sub("worth reviewing / potentially unfair", text or "").strip()
    if uses_state_law and "applicability depends on" not in cleaned.lower():
        if cleaned:
            cleaned = (
                f"{cleaned} Applicability depends on the property location "
                "and commencement notifications."
            )
    return cleaned


def citation_from_chunk(chunk: LawChunk, excerpt: str) -> CitationMetadata:
    """Construct verified CitationMetadata taking source_url and jurisdiction from chunk metadata only."""
    return CitationMetadata(
        doc=chunk.doc,
        doc_name=chunk.doc_name,
        section=chunk.section,
        page=chunk.page,
        excerpt=excerpt,
        jurisdiction=chunk.jurisdiction,
        source_url=chunk.source_url,
        last_verified=chunk.last_verified,
        applicability_note=chunk.applicability_note,
    )


__all__ = [
    "GUIDED_FALLBACK_BODY",
    "GUIDED_NO_LAW_HEADER",
    "citation_from_chunk",
    "enforce_non_advisory_phrasing",
    "format_guided_guidance",
    "get_category_coverage",
    "missing_document_notice",
]
