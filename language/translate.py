"""Translation wrapper via Sarvam -> None non-blocking fallback."""

from __future__ import annotations

import httpx

from config import (
    MODEL_IDS,
    PROVIDER_ENDPOINTS,
    TIMEOUT_SECONDS,
    TRANSLATE_PROVIDER_ORDER,
    get_api_keys,
)
from language.langs import get_language


def _translate_sarvam(text: str, src: str, dst: str, api_key: str) -> str | None:
    src_locale = get_language(src)["voice_locale"]
    dst_locale = get_language(dst)["voice_locale"]
    payload = {
        "input": text,
        "source_language_code": src_locale,
        "target_language_code": dst_locale,
        "mode": "formal",
        "model": MODEL_IDS["sarvam_translate"],
    }
    headers = {"api-subscription-key": api_key, "Content-Type": "application/json"}
    with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
        resp = client.post(PROVIDER_ENDPOINTS["sarvam_translate"], json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
    translated = data.get("translated_text") or data.get("output")
    return str(translated).strip() if translated else None


def translate(text: str, src: str, dst: str) -> str | None:
    """Translate text from src to dst via Sarvam, returning None on failure.

    Never raises on missing keys or network failures so the text path is never blocked.
    """
    if not text or not text.strip():
        return text
    src_code = get_language(src)["code"]
    dst_code = get_language(dst)["code"]
    if src_code == dst_code:
        return text

    for provider in TRANSLATE_PROVIDER_ORDER:
        keys = get_api_keys(provider)
        if not keys:
            continue
        for api_key in keys:
            try:
                result = _translate_sarvam(text, src_code, dst_code, api_key)
                if result:
                    return result
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                continue
    return None
