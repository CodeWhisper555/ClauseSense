"""Speech-to-text (STT) client via Sarvam -> VoiceUnavailable fallback."""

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
from language.langs import get_language
from language.normalize import normalize_text
from schemas import Transcript
from voice.audio_io import VoiceUnavailable, inspect_audio_bytes


def _stt_sarvam(audio_bytes: bytes, lang_code: str, api_key: str) -> str | None:
    locale = get_language(lang_code)["voice_locale"]
    headers = {"api-subscription-key": api_key}
    files = {"file": ("audio.wav", audio_bytes, "audio/wav")}
    data = {"language_code": locale, "model": MODEL_IDS["sarvam_stt"]}
    with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
        resp = client.post(
            PROVIDER_ENDPOINTS["sarvam_stt"],
            headers=headers,
            files=files,
            data=data,
        )
        resp.raise_for_status()
        body = resp.json()
    text = body.get("transcript") or body.get("text")
    return normalize_text(str(text)) if text else None


def transcribe(audio_bytes: bytes, lang: str = "en") -> Transcript:
    """Transcribe in-memory audio bytes via Sarvam -> VoiceUnavailable."""
    if not audio_bytes:
        raise ValueError("Audio bytes cannot be empty")
    spec = get_language(lang)
    lang_code = spec["code"]
    audio_ref = inspect_audio_bytes(audio_bytes, lang=lang_code)

    has_any_key = False
    last_error: str | None = None

    for provider in VOICE_PROVIDER_ORDER:
        keys = get_api_keys(provider)
        if not keys:
            continue
        has_any_key = True
        for api_key in keys:
            try:
                text = _stt_sarvam(audio_bytes, lang_code, api_key)
                if text:
                    return Transcript(
                        text=text,
                        lang=lang_code,
                        provider=provider,
                        redacted=False,
                        audio_ref=audio_ref,
                    )
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                last_error = str(exc)
                continue

    if not has_any_key:
        raise VoiceUnavailable(f"{MISSING_KEY_MESSAGE}. {VOICE_UNAVAILABLE_MESSAGE}")
    detail = f" ({last_error})" if last_error else ""
    raise VoiceUnavailable(f"{VOICE_UNAVAILABLE_MESSAGE}{detail}")
