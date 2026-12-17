"""Tests for voice STT/TTS fallback, in-memory audio, commands, and turn-taking."""

from __future__ import annotations

import numpy as np
import pytest

from voice.audio_io import VoiceUnavailable, inspect_audio_bytes, read_audio_bytes, write_wav_bytes
from voice.commands import parse_command
from voice.readback import format_readback, parse_confirmation
from voice.session import (
    begin_listening,
    begin_speaking,
    confirm_readback,
    enter_readback,
    finish_speaking,
    get_voice_state,
    init_voice_session,
    stop_all_audio,
    trigger_urgent_stop,
)
from voice.stt import transcribe
from voice.tts import synthesize


def test_in_memory_audio_roundtrip() -> None:
    sr = 16000
    tone = np.zeros(1600, dtype=np.float32)
    wav_bytes = write_wav_bytes(tone, sample_rate=sr)
    decoded, decoded_sr = read_audio_bytes(wav_bytes)
    assert decoded_sr == sr
    assert len(decoded) == 1600

    ref = inspect_audio_bytes(wav_bytes, lang="te")
    assert ref.in_memory_only is True
    assert ref.lang == "te"
    assert ref.duration_seconds == pytest.approx(0.1, abs=0.01)


def test_stt_and_tts_missing_keys_raise_voice_unavailable(clear_api_keys: None) -> None:
    wav_bytes = write_wav_bytes(np.zeros(800, dtype=np.float32), 16000)
    with pytest.raises(VoiceUnavailable, match="API key not configured"):
        transcribe(wav_bytes, lang="te")
    with pytest.raises(VoiceUnavailable, match="API key not configured"):
        synthesize("నమస్కారం", lang="te")


def test_voice_commands_multilingual() -> None:
    assert parse_command("next", "en") == "next"
    assert parse_command("తర్వాత", "te") == "next"
    assert parse_command("पीछे", "hi") == "back"
    assert parse_command("repeat", "en") == "repeat"
    assert parse_command("submit", "en") == "submit"
    assert parse_command("change language", "en") == "change_language"
    assert parse_command("stop listening", "en") == "stop_listening"
    assert parse_command("read answer", "en") == "read_answer"
    assert parse_command("My landlord owes me deposit", "en") is None


def test_turn_taking_prevents_overlap_and_readback_flow() -> None:
    state: dict[str, object] = {}
    init_voice_session(state)
    assert get_voice_state(state) == "idle"

    begin_speaking(state, b"RIFF")
    assert state["audio_playing"] is True
    assert state["mic_active"] is False

    # Starting listening stops active speaking playback
    begin_listening(state)
    assert state["audio_playing"] is False
    assert state["mic_active"] is True
    assert get_voice_state(state) == "listening"

    enter_readback(state, "Rs. 45,000")
    assert state["mic_active"] is False
    assert get_voice_state(state) == "readback"
    assert "Rs. 45,000" in format_readback("Rs. 45,000", "en")
    assert parse_confirmation("yes", "en") == "confirm"
    assert parse_confirmation("no", "en") == "retry"

    confirm_readback(state)
    assert get_voice_state(state) == "confirmed"

    begin_speaking(state, b"RIFF")
    finish_speaking(state)
    assert get_voice_state(state) == "waiting"

    trigger_urgent_stop(state)
    assert get_voice_state(state) == "urgent_stopped"
    stop_all_audio(state)
    assert state["audio_playing"] is False
    assert state["mic_active"] is False
