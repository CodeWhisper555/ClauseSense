"""Central configuration for ClauseSense India.

All API key lookups, model identifiers, timeouts, category definitions,
language defaults, provider fallback orders, and thresholds live here.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Final

try:
    from dotenv import load_dotenv

    _ENV_PATH = Path(__file__).resolve().parent / ".env"
    if _ENV_PATH.exists():
        load_dotenv(dotenv_path=_ENV_PATH, override=False)
except ImportError:
    pass


APP_NAME: Final[str] = "ClauseSense India"
APP_TAGLINE: Final[str] = "Voice-first multilingual legal problem guide"
DISCLAIMER_TEXT: Final[str] = "Not legal advice. Consult a lawyer."
STATUS_PILL_TEXT: Final[str] = "RAG Enabled — Powered by verified legal sources"
MISSING_KEY_MESSAGE: Final[str] = "API key not configured"
VOICE_UNAVAILABLE_MESSAGE: Final[str] = "Voice unavailable, please type."

# Timeouts & generation defaults
TIMEOUT_SECONDS: Final[int] = 20
MAX_OUTPUT_TOKENS: Final[int] = 2048
TEMPERATURE: Final[float] = 0.1
LLM_RATE_LIMIT_COOLDOWN_SECONDS: Final[int] = 60
MAX_CLAUSE_ANALYSIS_COUNT: Final[int] = 30
ASK_MEMORY_TURNS: Final[int] = 4

# Exact LLM fallback order for call_llm()
LLM_FALLBACK_CHAIN: Final[tuple[tuple[str, str], ...]] = (
    ("gemini", "gemini-3.5-flash-lite"),
    ("gemini", "gemini-3.8-flash"),
    ("gemini", "gemma-4-26b-a4b-it"),
    ("groq", "openai/gpt-oss-120b"),
)

# Model identifiers & endpoints
MODEL_IDS: Final[dict[str, str]] = {
    "gemini": "gemini-3.5-flash-lite",
    "gemini_secondary": "gemini-3.8-flash",
    "gemma": "gemma-4-26b-a4b-it",
    "groq": "openai/gpt-oss-120b",
    "sarvam_stt": "saaras:v3",
    "sarvam_tts": "bulbul:v3",
    "sarvam_translate": "mayura:v1",
}

PROVIDER_ENDPOINTS: Final[dict[str, str]] = {
    "gemini_generate": "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
    "sarvam_stt": "https://api.sarvam.ai/speech-to-text",
    "sarvam_tts": "https://api.sarvam.ai/text-to-speech",
    "sarvam_translate": "https://api.sarvam.ai/translate",
}

# Provider fallback orders
VOICE_PROVIDER_ORDER: Final[tuple[str, ...]] = ("sarvam",)
TRANSLATE_PROVIDER_ORDER: Final[tuple[str, ...]] = ("sarvam",)
LLM_PROVIDER_ORDER: Final[tuple[str, ...]] = ("gemini", "groq")

# Directories for packs, verified statutory PDFs, and disk index cache
BASE_DIR: Final[Path] = Path(__file__).resolve().parent
PACKS_DIR: Final[Path] = BASE_DIR / "packs"
LAWS_DIR: Final[Path] = BASE_DIR / "laws"
INDEX_CACHE_DIR: Final[Path] = BASE_DIR / ".streamlit" / "cache" / "indexes"

# Embedding & retrieval index constants
EMBEDDING_MODEL_ID: Final[str] = "all-MiniLM-L6-v2"
INDEX_CHUNK_WORDS: Final[int] = 170
INDEX_CHUNK_OVERLAP: Final[int] = 30
RETRIEVE_TOP_K: Final[int] = 3

# 11 intake categories matching packs/<id>/pack.json
CATEGORIES: Final[dict[str, dict[str, object]]] = {
    "tenancy": {"label": "Tenancy & Rental Housing", "guided": False},
    "contracts": {"label": "Contracts & Agreements", "guided": False},
    "consumer": {"label": "Consumer & E-Commerce", "guided": False},
    "banking": {"label": "Banking, Loans & NBFCs", "guided": False},
    "employment": {"label": "Employment & Unpaid Wages", "guided": True},
    "family": {"label": "Family & Maintenance", "guided": True},
    "criminal": {"label": "Criminal Law & Complaints", "guided": False},
    "cyber": {"label": "Cyber Fraud & UPI Scams", "guided": True},
    "motor": {"label": "Traffic & Motor Accidents", "guided": True},
    "rti": {"label": "RTI & Government Services", "guided": True},
    "other": {"label": "Other / General Legal Issue", "guided": True},
}

DEFAULT_CATEGORY: Final[str] = "tenancy"

# Language defaults
LANGUAGE_DEFAULTS: Final[dict[str, object]] = {
    "default_code": "en",
    "fallback_code": "en",
    "supported_codes": (
        "en",
        "hi",
        "te",
        "ta",
        "kn",
        "ml",
        "mr",
        "gu",
        "bn",
        "pa",
        "or",
        "as",
        "ur",
    ),
    "speakable_max_sentences": 2,
    "speakable_max_chars": 240,
}

# Thresholds dict — intentionally unset (None) until calibration
THRESHOLDS: Final[dict[str, float | None]] = {
    "retrieval_min_score": None,
    "citation_overlap_min": None,
    "verifier_min_score": None,
    "confidence_high": None,
    "confidence_medium": None,
}

# Per-pack retrieval similarity threshold gate (unset = block with no_evidence)
UNSET_THRESHOLD: Final[object] = object()

PACK_THRESHOLDS: Final[dict[str, float | None]] = {
    "tenancy": 0.37,
    "contracts": 0.45,
    "consumer": 0.38,
    "banking": 0.37,
    "criminal": 0.33,
    "employment": None,
    "family": None,
    "cyber": None,
    "motor": None,
    "rti": None,
    "other": None,
}

# Media validation & clause segmentation rules
MEDIA_CONFIG: Final[dict[str, object]] = {
    "max_file_bytes": 15 * 1024 * 1024,
    "allowed_extensions": (".pdf", ".docx", ".txt", ".jpg", ".jpeg", ".png", ".webp"),
    "min_image_width": 120,
    "min_image_height": 120,
}

SEGMENT_CONFIG: Final[dict[str, int | float]] = {
    "max_clause_words": 300,
    "min_clause_words": 8,
    "min_clauses_before_chunk": 3,
    "fallback_chunk_words": 100,
    "max_bad_char_ratio": 0.20,
    "min_avg_chars_per_page": 30,
}

API_KEY_ENV_MAP: Final[dict[str, str]] = {
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "sarvam": "SARVAM_API_KEY",
}


def get_api_keys(provider: str) -> list[str]:
    """Return ordered, deduplicated list of configured API keys for a provider."""
    base_var = API_KEY_ENV_MAP.get(provider.lower(), provider.upper())
    plural_var = f"{base_var}S"
    raw_values: list[str] = []

    single = os.environ.get(base_var, "").strip()
    if single:
        raw_values.append(single)

    plural = os.environ.get(plural_var, "").strip()
    if plural:
        raw_values.extend(part.strip() for part in plural.split(",") if part.strip())

    for idx in range(1, 10):
        numbered = os.environ.get(f"{base_var}_{idx}", "").strip()
        if numbered:
            raw_values.append(numbered)

    seen: set[str] = set()
    ordered: list[str] = []
    for k in raw_values:
        if k not in seen:
            seen.add(k)
            ordered.append(k)
    return ordered


def get_api_key(provider: str) -> str | None:
    """Return primary configured API key for a provider or None when absent/empty."""
    keys = get_api_keys(provider)
    return keys[0] if keys else None


def has_api_key(provider: str) -> bool:
    """Return True if at least one non-empty API key is configured for the provider."""
    return len(get_api_keys(provider)) > 0


def get_configured_voice_provider() -> str | None:
    """Return the first voice provider with a configured key, else None."""
    for provider in VOICE_PROVIDER_ORDER:
        if has_api_key(provider):
            return provider
    return None
