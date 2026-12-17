"""Clause segmentation for uploaded contracts and legal documents."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from config import SEGMENT_CONFIG
from language.normalize import normalize_text

_HEADING_LINE_RE = re.compile(
    r"^(?:"
    r"(?:clause|section|article)\s+\d+(?:\.\d+)*[:.\s\-]*"
    r"|\d+(?:\.\d+)*[.)]\s+"
    r"|\(\d+\)\s+"
    r"|[A-Z][A-Z0-9\s,&/\-]{4,60}$"
    r")",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ClauseSegment:
    index: int
    page: int
    heading: str
    text: str
    word_count: int


@dataclass
class SegmentationResult:
    ok: bool
    clauses: list[ClauseSegment] = field(default_factory=list)
    notice: str | None = None
    error: str | None = None


def _bad_char_ratio(text: str) -> float:
    if not text:
        return 1.0
    bad = 0
    for ch in text:
        if ch == "\ufffd":
            bad += 1
        elif ord(ch) < 32 and ch not in ("\n", "\t", "\r"):
            bad += 1
    return bad / max(len(text), 1)


def _is_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if re.match(r"^(?:clause|section|article)\s+\d+", stripped, re.IGNORECASE):
        return True
    if re.match(r"^(?:\d+(?:\.\d+)*[.)]|\(\d+\))\s+\S+", stripped):
        return True
    if stripped.isupper() and 2 <= len(stripped.split()) <= 10 and any(c.isalpha() for c in stripped):
        return True
    return False


def _split_oversized(text: str, page: int, heading: str, max_words: int) -> list[tuple[int, str, str]]:
    words = text.split()
    if len(words) <= max_words:
        return [(page, heading, text)]
    chunks: list[tuple[int, str, str]] = []
    for start in range(0, len(words), max_words):
        part = " ".join(words[start : start + max_words])
        sub_heading = heading if start == 0 else f"{heading} (cont.)"
        chunks.append((page, sub_heading, part))
    return chunks


def segment_pages(pages: list[tuple[int, str]]) -> SegmentationResult:
    """Segment page-numbered document text into structured clauses.

    Enforces readability gates (bad chars <= 20%, avg chars/page >= 30), splits on
    numbered headings / 'Clause N' / ALL CAPS, splits >300 words, drops <8-word
    clauses, and chunks into 100-word blocks if fewer than 3 clauses remain.
    """
    cleaned_pages = [(p, normalize_text(txt)) for p, txt in pages if normalize_text(txt)]
    if not cleaned_pages:
        return SegmentationResult(ok=False, error="No readable text found")

    full_text = "\n".join(txt for _, txt in cleaned_pages)
    avg_chars = sum(len(txt) for _, txt in cleaned_pages) / len(cleaned_pages)
    if (
        _bad_char_ratio(full_text) > float(SEGMENT_CONFIG["max_bad_char_ratio"])
        or avg_chars < float(SEGMENT_CONFIG["min_avg_chars_per_page"])
    ):
        return SegmentationResult(ok=False, error="No readable text found")

    max_words = int(SEGMENT_CONFIG["max_clause_words"])
    min_words = int(SEGMENT_CONFIG["min_clause_words"])
    min_clauses = int(SEGMENT_CONFIG["min_clauses_before_chunk"])
    fallback_words = int(SEGMENT_CONFIG["fallback_chunk_words"])

    raw_blocks: list[tuple[int, str, str]] = []
    current_heading = "Introduction"
    current_page = cleaned_pages[0][0]
    current_lines: list[str] = []

    for page_num, page_text in cleaned_pages:
        for line in page_text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            if _is_heading(stripped):
                if current_lines:
                    raw_blocks.append((current_page, current_heading, " ".join(current_lines)))
                    current_lines = []
                current_heading = stripped[:80]
                current_page = page_num
                current_lines.append(stripped)
            else:
                if not current_lines:
                    current_page = page_num
                current_lines.append(stripped)

    if current_lines:
        raw_blocks.append((current_page, current_heading, " ".join(current_lines)))

    expanded: list[tuple[int, str, str]] = []
    for page_num, heading, body in raw_blocks:
        expanded.extend(_split_oversized(body, page_num, heading, max_words))

    filtered = [
        (page_num, heading, body)
        for page_num, heading, body in expanded
        if len(body.split()) >= min_words
    ]

    notice: str | None = None
    if len(filtered) < min_clauses:
        notice = (
            f"Fewer than {min_clauses} structured clauses detected; "
            f"split into {fallback_words}-word chunks."
        )
        filtered = []
        for page_num, page_text in cleaned_pages:
            words = page_text.split()
            for start in range(0, len(words), fallback_words):
                chunk_text = " ".join(words[start : start + fallback_words])
                if chunk_text.strip():
                    filtered.append((page_num, f"Chunk {len(filtered) + 1}", chunk_text))

    clauses = [
        ClauseSegment(
            index=idx,
            page=page_num,
            heading=heading,
            text=body,
            word_count=len(body.split()),
        )
        for idx, (page_num, heading, body) in enumerate(filtered, start=1)
    ]
    return SegmentationResult(ok=True, clauses=clauses, notice=notice)
