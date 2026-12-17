"""Routes voice and text intake inputs; text path is never blocked."""

from __future__ import annotations

from dataclasses import dataclass

from config import VOICE_UNAVAILABLE_MESSAGE
from intake.redact import redact_pii
from language.detect import detect_lang
from language.langs import validate_language
from language.normalize import normalize_text
from schemas import Transcript
from voice.audio_io import VoiceUnavailable
from voice.stt import transcribe
from voice.tts import synthesize


@dataclass(frozen=True)
class IntakeRouteResult:
    ok: bool
    transcript: Transcript | None
    mode: str  # "voice" | "text"
    notice: str | None = None


def route_text_input(text: str, lang: str | None = None) -> IntakeRouteResult:
    """Process typed user text with normalization and PII redaction."""
    cleaned = normalize_text(text)
    if not cleaned:
        return IntakeRouteResult(
            ok=False,
            transcript=None,
            mode="text",
            notice="Please enter some text.",
        )
    resolved_lang = validate_language(lang) if lang else detect_lang(cleaned)
    redacted_text, _ = redact_pii(cleaned)
    return IntakeRouteResult(
        ok=True,
        transcript=Transcript(
            text=redacted_text,
            lang=resolved_lang,
            provider="text",
            redacted=True,
        ),
        mode="text",
    )


def route_voice_input(
    audio_bytes: bytes,
    lang: str = "en",
    voice_enabled: bool = True,
) -> IntakeRouteResult:
    """Transcribe in-memory audio, redact PII, or fall back cleanly to text-only."""
    code = validate_language(lang)
    if not voice_enabled:
        return IntakeRouteResult(
            ok=False,
            transcript=None,
            mode="text",
            notice=VOICE_UNAVAILABLE_MESSAGE,
        )
    try:
        raw_transcript = transcribe(audio_bytes, lang=code)
    except VoiceUnavailable as exc:
        return IntakeRouteResult(
            ok=False,
            transcript=None,
            mode="text",
            notice=str(exc),
        )
    redacted_text, _ = redact_pii(raw_transcript.text)
    safe_transcript = raw_transcript.model_copy(
        update={"text": redacted_text, "redacted": True}
    )
    return IntakeRouteResult(
        ok=True,
        transcript=safe_transcript,
        mode="voice",
    )


def try_speak(text: str, lang: str = "en", voice_enabled: bool = True) -> tuple[bytes | None, str | None]:
    """Attempt TTS playback in memory; return (audio_bytes, fallback_notice)."""
    code = validate_language(lang)
    if not voice_enabled:
        return None, VOICE_UNAVAILABLE_MESSAGE
    try:
        audio = synthesize(text, lang=code)
        return audio, None
    except VoiceUnavailable as exc:
        return None, str(exc)
