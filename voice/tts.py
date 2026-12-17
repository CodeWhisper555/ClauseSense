"""Text-to-speech (TTS) client via Sarvam -> VoiceUnavailable fallback."""

from __future__ import annotations

import httpx

from config import (
    MISSING_KEY_MESSAGE,
    MODEL_IDS,
    PROVIDER_ENDPOINTS,
    TIMEOUT_SECONDS,
    VOICE_PROVIDER_ORDER,
    VOICE_UNAVAILABLE_MESSAGE,
    get_api_keys,
)
from intake.redact import redact_pii
from language.langs import get_language
from language.speakable import to_speakable
from voice.audio_io import VoiceUnavailable, decode_base64_audio


def _tts_sarvam(text: str, lang_code: str, api_key: str) -> bytes | None:
    locale = get_language(lang_code)["voice_locale"]
    payload = {
        "inputs": [text],
        "target_language_code": locale,
        "model": MODEL_IDS["sarvam_tts"],
        "enable_preprocessing": True,
    }
    headers = {"api-subscription-key": api_key, "Content-Type": "application/json"}
    with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
        resp = client.post(PROVIDER_ENDPOINTS["sarvam_tts"], json=payload, headers=headers)
        resp.raise_for_status()
        body = resp.json()
    audios = body.get("audios") or []
    if audios and isinstance(audios[0], str):
        return decode_base64_audio(audios[0])
    return None


def synthesize(text: str, lang: str = "en") -> bytes:
    """Synthesize speech in memory via Sarvam -> VoiceUnavailable.

    Redacts PII before sending text to any external provider.
    """
    spec = get_language(lang)
    lang_code = spec["code"]
    safe_text, _ = redact_pii(text)
    chunks = to_speakable(safe_text)
    spoken_text = " ".join(chunks) if chunks else safe_text.strip()
    if not spoken_text:
        raise ValueError("Text for TTS cannot be empty")

    has_any_key = False
    last_error: str | None = None

    for provider in VOICE_PROVIDER_ORDER:
        keys = get_api_keys(provider)
        if not keys:
            continue
        has_any_key = True
        for api_key in keys:
            try:
                audio = _tts_sarvam(spoken_text, lang_code, api_key)
                if audio:
                    return audio
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                last_error = str(exc)
                continue

    if not has_any_key:
        raise VoiceUnavailable(f"{MISSING_KEY_MESSAGE}. {VOICE_UNAVAILABLE_MESSAGE}")
    detail = f" ({last_error})" if last_error else ""
    raise VoiceUnavailable(f"{VOICE_UNAVAILABLE_MESSAGE}{detail}")
