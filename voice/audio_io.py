"""In-memory audio handling and shared voice exception.

Raw audio bytes are strictly kept in memory (BytesIO) and never written to disk.
"""

from __future__ import annotations

import io
from typing import Any

import numpy as np
import soundfile as sf

from schemas import AudioRef


class VoiceUnavailable(RuntimeError):
    """Raised when STT/TTS providers are unconfigured or unavailable."""


def read_audio_bytes(audio_bytes: bytes) -> tuple[np.ndarray, int]:
    """Decode in-memory audio bytes into (samples, sample_rate) via soundfile."""
    if not audio_bytes:
        raise ValueError("Empty audio buffer")
    with io.BytesIO(audio_bytes) as buf:
        data, samplerate = sf.read(buf, dtype="float32")
    return np.asarray(data, dtype=np.float32), int(samplerate)


def write_wav_bytes(samples: np.ndarray, sample_rate: int = 16000) -> bytes:
    """Encode a numpy waveform into in-memory WAV bytes without touching disk."""
    buf = io.BytesIO()
    sf.write(buf, samples, sample_rate, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def inspect_audio_bytes(
    audio_bytes: bytes,
    lang: str = "en",
    mime_type: str = "audio/wav",
) -> AudioRef:
    """Build an AudioRef metadata object purely from an in-memory buffer."""
    duration: float | None = None
    try:
        samples, sr = read_audio_bytes(audio_bytes)
        if sr > 0:
            duration = round(float(len(samples)) / float(sr), 3)
    except (ValueError, RuntimeError, sf.LibsndfileError):
        duration = None
    return AudioRef(
        mime_type=mime_type,
        duration_seconds=duration,
        lang=lang,
        in_memory_only=True,
    )


def decode_base64_audio(b64_payload: str) -> bytes:
    """Decode base64-encoded audio returned by voice APIs into raw bytes."""
    import base64

    return base64.b64decode(b64_payload.encode("ascii"))
