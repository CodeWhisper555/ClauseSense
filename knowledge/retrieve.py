"""Jurisdiction-first, threshold-gated semantic retrieval (zero LLM calls)."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np

from config import (
    INDEX_CHUNK_OVERLAP,
    INDEX_CHUNK_WORDS,
    PACK_THRESHOLDS,
    RETRIEVE_TOP_K,
    UNSET_THRESHOLD,
)
from knowledge.index import PackIndex, build_or_load_index, embed_texts
from language.normalize import normalize_text
from schemas import RetrievalHit, RetrievalResult


def allowed_jurisdictions(state: str = "Other") -> tuple[str, set[str]]:
    """Return (jurisdiction_mode, allowed_set) — AP gets central + AP; Other gets central."""
    cleaned = (state or "Other").strip().lower()
    if cleaned in ("ap", "andhra pradesh", "andhra_pradesh"):
        return "AP", {"central", "AP"}
    return "central", {"central"}


def _query_pieces(query: str) -> list[str]:
    cleaned = normalize_text(query)
    if not cleaned:
        return []
    words = cleaned.split()
    if len(words) <= INDEX_CHUNK_WORDS:
        return [cleaned]
    step = max(1, INDEX_CHUNK_WORDS - INDEX_CHUNK_OVERLAP)
    pieces: list[str] = []
    pos = 0
    while pos < len(words):
        pieces.append(" ".join(words[pos : pos + INDEX_CHUNK_WORDS]))
        if pos + INDEX_CHUNK_WORDS >= len(words):
            break
        pos += step
    return pieces


def retrieve(
    query: str,
    pack_id: str,
    state: str = "Other",
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    cache_dir: Path | None = None,
    threshold: float | None | object = UNSET_THRESHOLD,
    embedder: Callable[[list[str]], np.ndarray] | None = None,
    index: PackIndex | None = None,
    top_k: int = RETRIEVE_TOP_K,
) -> RetrievalResult:
    """Filter by jurisdiction first, score via dot product, and enforce threshold gate.

    If the pack threshold is unset (None) or top score falls below threshold, returns
    status='no_evidence' (blocked=True when unset) with ZERO LLM calls.
    """
    jurisdiction_mode, allowed = allowed_jurisdictions(state)
    resolved_threshold: float | None = (
        PACK_THRESHOLDS.get(pack_id)
        if threshold is UNSET_THRESHOLD
        else (float(threshold) if isinstance(threshold, (int, float)) else None)
    )

    # Gate 1: unset threshold blocks retrieval immediately without LLM calls
    if resolved_threshold is None:
        return RetrievalResult(
            status="no_evidence",
            blocked=True,
            pack_id=pack_id,
            jurisdiction_mode=jurisdiction_mode,
            hits=[],
            reason="Threshold unset for pack; blocked.",
            llm_calls=0,
        )

    pieces = _query_pieces(query)
    if not pieces:
        return RetrievalResult(
            status="no_evidence",
            blocked=False,
            pack_id=pack_id,
            jurisdiction_mode=jurisdiction_mode,
            hits=[],
            reason="Empty query.",
            llm_calls=0,
        )

    pack_index = index or build_or_load_index(
        pack_id,
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        embedder=embedder,
    )

    if not pack_index.chunks or len(pack_index.embeddings) == 0:
        return RetrievalResult(
            status="no_evidence",
            blocked=False,
            pack_id=pack_id,
            jurisdiction_mode=jurisdiction_mode,
            hits=[],
            reason="No indexed law chunks available for this pack.",
            llm_calls=0,
        )

    # Filter by jurisdiction FIRST
    allowed_indices = [
        idx
        for idx, chunk in enumerate(pack_index.chunks)
        if chunk.jurisdiction in allowed
    ]
    if not allowed_indices:
        return RetrievalResult(
            status="no_evidence",
            blocked=False,
            pack_id=pack_id,
            jurisdiction_mode=jurisdiction_mode,
            hits=[],
            reason=f"No chunks matched jurisdiction mode '{jurisdiction_mode}'.",
            llm_calls=0,
        )

    filtered_vecs = pack_index.embeddings[allowed_indices]
    query_vecs = embed_texts(pieces, embedder=embedder)

    # Dot product: shape (num_query_pieces, num_filtered_chunks); keep best score per chunk
    sim_matrix = query_vecs @ filtered_vecs.T
    best_scores = sim_matrix.max(axis=0)

    ranked_order = np.argsort(-best_scores)
    candidate_hits: list[RetrievalHit] = []
    for pos in ranked_order[: max(1, top_k)]:
        score = float(best_scores[int(pos)])
        if score >= float(resolved_threshold):
            chunk_idx = allowed_indices[int(pos)]
            candidate_hits.append(RetrievalHit(chunk=pack_index.chunks[chunk_idx], score=score))

    if not candidate_hits:
        return RetrievalResult(
            status="no_evidence",
            blocked=True,
            pack_id=pack_id,
            jurisdiction_mode=jurisdiction_mode,
            hits=[],
            reason="All scores fell below pack threshold.",
            llm_calls=0,
        )

    return RetrievalResult(
        status="ok",
        blocked=False,
        pack_id=pack_id,
        jurisdiction_mode=jurisdiction_mode,
        hits=candidate_hits,
        reason="",
        llm_calls=0,
    )
