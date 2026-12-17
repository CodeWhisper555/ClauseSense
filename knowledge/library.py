"""Rule Library listing and full-text search across loaded pack documents and sections."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np

from config import LAWS_DIR, PACKS_DIR
from knowledge.index import PackIndex, load_or_extract_chunks
from knowledge.packs import load_pack, missing_document_notice
from language.normalize import normalize_text
from schemas import LawChunk


def list_library_documents(
    pack_id: str,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
) -> list[dict[str, object]]:
    """Return metadata and availability status for all documents referenced by a pack."""
    p_dir = packs_dir or PACKS_DIR
    l_dir = laws_dir or LAWS_DIR
    pack = load_pack(pack_id, packs_dir=p_dir, laws_dir=l_dir)

    rows: list[dict[str, object]] = []
    for doc in pack.documents:
        exists = (l_dir / doc.file).is_file()
        rows.append(
            {
                "file": doc.file,
                "doc_name": doc.doc_name,
                "jurisdiction": doc.jurisdiction,
                "source_url": doc.source_url or "Not verified",
                "last_verified": doc.last_verified or "Not verified",
                "applicability_note": doc.applicability_note or "Not specified",
                "exists": exists,
                "missing_message": "" if exists else missing_document_notice(doc.file),
            }
        )
    return rows


def list_pack_sections(
    pack_id: str,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    cache_dir: Path | None = None,
    embedder: Callable[[list[str]], np.ndarray] | None = None,
    index: PackIndex | None = None,
) -> list[dict[str, object]]:
    """Return distinct indexed sections with provenance metadata for the Rule Library."""
    del embedder  # Not required for section listing
    chunks = (
        index.chunks
        if index is not None
        else load_or_extract_chunks(
            pack_id,
            packs_dir=packs_dir,
            laws_dir=laws_dir,
            cache_dir=cache_dir,
        )
    )
    seen: set[tuple[str, str, int]] = set()
    sections: list[dict[str, object]] = []
    for chunk in chunks:
        key = (chunk.doc, chunk.section, chunk.page)
        if key in seen:
            continue
        seen.add(key)
        sections.append(
            {
                "doc": chunk.doc,
                "doc_name": chunk.doc_name,
                "section": chunk.section,
                "page": chunk.page,
                "jurisdiction": chunk.jurisdiction,
                "source_url": chunk.source_url or "Not verified",
                "last_verified": chunk.last_verified or "Not verified",
                "applicability_note": chunk.applicability_note or "Not specified",
                "preview": chunk.text[:260],
            }
        )
    return sections


def search_library(
    pack_id: str,
    query: str,
    jurisdiction_filter: str = "All",
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    cache_dir: Path | None = None,
    embedder: Callable[[list[str]], np.ndarray] | None = None,
    index: PackIndex | None = None,
) -> list[LawChunk]:
    """Full-text keyword search over indexed sections (no upload, no LLM)."""
    del embedder  # Not required for full-text search
    chunks = (
        index.chunks
        if index is not None
        else load_or_extract_chunks(
            pack_id,
            packs_dir=packs_dir,
            laws_dir=laws_dir,
            cache_dir=cache_dir,
        )
    )
    cleaned_q = normalize_text(query).lower()
    tokens = [tok for tok in cleaned_q.split() if tok]

    results: list[LawChunk] = []
    for chunk in chunks:
        if jurisdiction_filter != "All" and chunk.jurisdiction != jurisdiction_filter:
            continue
        if not tokens:
            results.append(chunk)
            continue
        haystack = f"{chunk.doc_name} {chunk.section} {chunk.text}".lower()
        if all(tok in haystack for tok in tokens):
            results.append(chunk)
    return results
