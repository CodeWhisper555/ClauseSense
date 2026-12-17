"""Session-state turn-taking state machine for voice/text intake.

Ensures bot speaking and user listening never overlap.
"""

from __future__ import annotations

from typing import Literal, MutableMapping

VoiceState = Literal[
    "idle",
    "bot_speaking",
    "waiting",
    "listening",
    "readback",
    "confirmed",
    "urgent_stopped",
]

VALID_STATES: tuple[VoiceState, ...] = (
    "idle",
    "bot_speaking",
    "waiting",
    "listening",
    "readback",
    "confirmed",
    "urgent_stopped",
)


def init_voice_session(state_store: MutableMapping[str, object]) -> None:
    """Initialize voice turn-taking keys inside a Streamlit-like session_state mapping."""
    defaults: dict[str, object] = {
        "voice_state": "idle",
        "voice_enabled": True,
        "voice_consent_granted": False,
        "voice_consent_choice": "unset",  # unset | voice | text_only
        "audio_playing": False,
        "mic_active": False,
        "pending_readback": "",
        "active_audio_bytes": None,
        "last_voice_notice": "",
    }
    for key, val in defaults.items():
        if key not in state_store:
            state_store[key] = val


def get_voice_state(state_store: MutableMapping[str, object]) -> VoiceState:
    """Return the current voice turn-taking state."""
    init_voice_session(state_store)
    val = str(state_store.get("voice_state", "idle"))
    return val if val in VALID_STATES else "idle"  # type: ignore[return-value]


def stop_all_audio(state_store: MutableMapping[str, object]) -> None:
    """Halt any active TTS playback and mic capture so audio never overlaps."""
    init_voice_session(state_store)
    state_store["audio_playing"] = False
    state_store["mic_active"] = False
    state_store["active_audio_bytes"] = None
    if state_store.get("voice_state") in ("bot_speaking", "listening"):
        state_store["voice_state"] = "waiting"


def begin_speaking(
    state_store: MutableMapping[str, object],
    audio_bytes: bytes | None = None,
) -> bool:
    """Transition to bot_speaking, stopping mic capture first to prevent overlap."""
    init_voice_session(state_store)
    state_store["mic_active"] = False
    state_store["audio_playing"] = True
    state_store["active_audio_bytes"] = audio_bytes
    state_store["voice_state"] = "bot_speaking"
    return True


def finish_speaking(state_store: MutableMapping[str, object]) -> VoiceState:
    """Transition from bot_speaking to waiting for user response."""
    init_voice_session(state_store)
    state_store["audio_playing"] = False
    state_store["active_audio_bytes"] = None
    state_store["voice_state"] = "waiting"
    return "waiting"


def begin_listening(state_store: MutableMapping[str, object]) -> bool:
    """Start listening only if bot is not currently speaking (no overlapping audio)."""
    init_voice_session(state_store)
    if bool(state_store.get("audio_playing", False)) or (
        state_store.get("voice_state") == "bot_speaking"
    ):
        # Stop playback cleanly before enabling mic
        state_store["audio_playing"] = False
        state_store["active_audio_bytes"] = None
    state_store["mic_active"] = True
    state_store["voice_state"] = "listening"
    return True


def enter_readback(state_store: MutableMapping[str, object], text: str) -> VoiceState:
    """Move into readback confirmation state after receiving user input."""
    init_voice_session(state_store)
    state_store["mic_active"] = False
    state_store["audio_playing"] = False
    state_store["pending_readback"] = text
    state_store["voice_state"] = "readback"
    return "readback"


def confirm_readback(state_store: MutableMapping[str, object]) -> VoiceState:
    """Mark pending readback as confirmed and clear pending text."""
    init_voice_session(state_store)
    state_store["pending_readback"] = ""
    state_store["voice_state"] = "confirmed"
    return "confirmed"


def trigger_urgent_stop(state_store: MutableMapping[str, object]) -> VoiceState:
    """Stop active mic/listening and put turn-taking state into urgent_stopped."""
    init_voice_session(state_store)
    state_store["mic_active"] = False
    state_store["audio_playing"] = False
    state_store["active_audio_bytes"] = None
    state_store["voice_state"] = "urgent_stopped"
    return "urgent_stopped"
