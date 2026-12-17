"""Unicode script-based language detection for the 13 supported Indian languages."""

from __future__ import annotations

from collections import Counter

from config import LANGUAGE_DEFAULTS

_MARATHI_HINTS = ("ळ", "आहे", "माझे", "तुम्ही", "करा", "नाही", "काय", "कृपया")
_ASSAMESE_HINTS = ("ৰ", "ৱ", "আছে", "মই", "আপুনি", "কৰক", "নহয়")


def _char_script(ch: str) -> str | None:
    cp = ord(ch)
    if 0x0900 <= cp <= 0x097F:
        return "devanagari"
    if 0x0980 <= cp <= 0x09FF:
        return "bengali_assamese"
    if 0x0A00 <= cp <= 0x0A7F:
        return "pa"
    if 0x0A80 <= cp <= 0x0AFF:
        return "gu"
    if 0x0B00 <= cp <= 0x0B7F:
        return "or"
    if 0x0B80 <= cp <= 0x0BFF:
        return "ta"
    if 0x0C00 <= cp <= 0x0C7F:
        return "te"
    if 0x0C80 <= cp <= 0x0CFF:
        return "kn"
    if 0x0D00 <= cp <= 0x0D7F:
        return "ml"
    if 0x0600 <= cp <= 0x06FF or 0x0750 <= cp <= 0x077F:
        return "ur"
    if ("A" <= ch <= "Z") or ("a" <= ch <= "z"):
        return "en"
    return None


def detect_lang(text: str) -> str:
    """Detect one of the 13 supported language codes using Unicode script heuristics."""
    default_code = str(LANGUAGE_DEFAULTS["default_code"])
    if not text or not text.strip():
        return default_code

    counts: Counter[str] = Counter()
    for ch in text:
        bucket = _char_script(ch)
        if bucket:
            counts[bucket] += 1

    if not counts:
        return default_code

    top_bucket, _ = counts.most_common(1)[0]
    if top_bucket == "devanagari":
        for hint in _MARATHI_HINTS:
            if hint in text:
                return "mr"
        return "hi"
    if top_bucket == "bengali_assamese":
        for hint in _ASSAMESE_HINTS:
            if hint in text:
                return "as"
        return "bn"
    return top_bucket
