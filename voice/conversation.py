"""Guided one-question-at-a-time conversation driver for voice & text intake."""

from __future__ import annotations

from typing import MutableMapping

from intake.questions import get_questions_for_category
from language.langs import get_language
from schemas import VoiceTurn
from voice.readback import format_readback
from voice.session import (
    begin_speaking,
    confirm_readback,
    enter_readback,
    finish_speaking,
    init_voice_session,
)


def current_question(category: str, step_index: int, lang: str = "en") -> dict[str, str] | None:
    """Return the active question dict for the step index, or None if finished."""
    validate = get_language(lang)
    questions = get_questions_for_category(category, validate["code"])
    if 0 <= step_index < len(questions):
        return questions[step_index]
    return None


def build_prompt_turn(
    state_store: MutableMapping[str, object],
    category: str,
    step_index: int,
    lang: str = "en",
    turn_index: int = 0,
) -> VoiceTurn | None:
    """Create the assistant VoiceTurn for the current guided question."""
    init_voice_session(state_store)
    spec = get_language(lang)
    q = current_question(category, step_index, spec["code"])
    if q is None:
        return None
    begin_speaking(state_store)
    turn = VoiceTurn(
        turn_index=turn_index,
        role="assistant",
        text=q["spoken_prompt"],
        lang=spec["code"],
        state="bot_speaking",
    )
    finish_speaking(state_store)
    return turn


def stage_answer_for_readback(
    state_store: MutableMapping[str, object],
    answer_text: str,
    lang: str = "en",
) -> str:
    """Enter readback state and return the localized 'I heard: ... Is that right?' prompt."""
    enter_readback(state_store, answer_text)
    return format_readback(answer_text, lang)


def accept_staged_answer(state_store: MutableMapping[str, object]) -> str:
    """Confirm the staged readback answer and return it."""
    init_voice_session(state_store)
    staged = str(state_store.get("pending_readback", ""))
    confirm_readback(state_store)
    return staged
