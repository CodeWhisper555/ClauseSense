"""Chunk text into short, speakable <=2-sentence segments for TTS playback."""

from __future__ import annotations

import re

from config import LANGUAGE_DEFAULTS
from language.normalize import normalize_text

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।॥؟])\s+")


def to_speakable(text: str, max_sentences: int | None = None) -> list[str]:
    """Split text into chunks of at most max_sentences (default 2) sentences."""
    cleaned = normalize_text(text)
    if not cleaned:
        return []

    limit = max_sentences or int(LANGUAGE_DEFAULTS["speakable_max_sentences"])
    if limit < 1:
        limit = 1

    raw_sentences = [
        s.strip()
        for s in _SENTENCE_SPLIT_RE.split(cleaned.replace("\n", " "))
        if s.strip()
    ]
    if not raw_sentences:
        return [cleaned]

    chunks: list[str] = []
    for idx in range(0, len(raw_sentences), limit):
        chunk = " ".join(raw_sentences[idx : idx + limit]).strip()
        if chunk:
            chunks.append(chunk)
    return chunks
