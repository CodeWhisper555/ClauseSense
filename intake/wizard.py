"""Guided intake wizard state driver (supports both voice and text)."""

from __future__ import annotations

from typing import MutableMapping

from config import CATEGORIES
from intake.extract import extract_wizard_answers
from intake.questions import get_questions_for_category
from intake.redact import redact_pii
from language.langs import validate_language
from schemas import WizardAnswers
from voice.commands import parse_command
from voice.conversation import accept_staged_answer, stage_answer_for_readback
from voice.readback import parse_confirmation
from voice.session import init_voice_session


def init_wizard_state(state_store: MutableMapping[str, object], category: str = "other") -> None:
    """Initialize wizard keys inside session_state."""
    init_voice_session(state_store)
    cat = category if category in CATEGORIES else "other"
    if "wizard_category" not in state_store:
        state_store["wizard_category"] = cat
    if "wizard_step" not in state_store:
        state_store["wizard_step"] = 0
    if "wizard_slot_answers" not in state_store or not isinstance(
        state_store.get("wizard_slot_answers"), dict
    ):
        state_store["wizard_slot_answers"] = {}
    if "wizard_awaiting_submit_confirm" not in state_store:
        state_store["wizard_awaiting_submit_confirm"] = False
    if "wizard_submitted" not in state_store:
        state_store["wizard_submitted"] = False
    if "wizard_answers" not in state_store:
        state_store["wizard_answers"] = WizardAnswers(category=cat)


def reset_wizard(state_store: MutableMapping[str, object], category: str) -> None:
    """Reset wizard progress when switching category or starting fresh."""
    cat = category if category in CATEGORIES else "other"
    state_store["wizard_category"] = cat
    state_store["wizard_step"] = 0
    state_store["wizard_slot_answers"] = {}
    state_store["wizard_awaiting_submit_confirm"] = False
    state_store["wizard_submitted"] = False
    state_store["pending_readback"] = ""
    state_store["wizard_answers"] = WizardAnswers(category=cat)


def get_active_question(state_store: MutableMapping[str, object], lang: str = "en") -> dict[str, str] | None:
    """Return the active wizard question dict or None when all questions are answered."""
    init_wizard_state(state_store)
    code = validate_language(lang)
    cat = str(state_store["wizard_category"])
    step = int(state_store["wizard_step"])  # type: ignore[arg-type]
    questions = get_questions_for_category(cat, code)
    if 0 <= step < len(questions):
        return questions[step]
    return None


def submit_wizard_step(
    state_store: MutableMapping[str, object],
    user_input: str,
    lang: str = "en",
    require_readback: bool = True,
) -> dict[str, object]:
    """Process one user input turn in the guided wizard.

    Returns a dict with keys: status, message, action, question.
    """
    init_wizard_state(state_store)
    code = validate_language(lang)
    cat = str(state_store["wizard_category"])
    questions = get_questions_for_category(cat, code)
    step = int(state_store["wizard_step"])  # type: ignore[arg-type]

    redacted_input, _ = redact_pii(user_input.strip())
    cmd = parse_command(redacted_input, code)

    if cmd == "back":
        state_store["wizard_step"] = max(0, step - 1)
        state_store["pending_readback"] = ""
        return {
            "status": "navigated",
            "action": "back",
            "message": "Moved to the previous question.",
            "question": get_active_question(state_store, code),
        }
    if cmd == "repeat":
        return {
            "status": "repeat",
            "action": "repeat",
            "message": "Repeating the current question.",
            "question": get_active_question(state_store, code),
        }
    if cmd == "next":
        next_step = min(len(questions), step + 1)
        state_store["wizard_step"] = next_step
        state_store["pending_readback"] = ""
        if next_step >= len(questions):
            state_store["wizard_awaiting_submit_confirm"] = True
        return {
            "status": "navigated",
            "action": "next",
            "message": "Moved to the next step.",
            "question": get_active_question(state_store, code),
        }
    if cmd == "submit":
        state_store["wizard_awaiting_submit_confirm"] = True
        return {
            "status": "confirm_submit",
            "action": "submit",
            "message": "Please confirm submission before saving your intake.",
            "question": None,
        }

    # If awaiting confirmation of a readback answer
    if state_store.get("pending_readback"):
        decision = parse_confirmation(redacted_input, code)
        if decision == "confirm":
            confirmed_text = accept_staged_answer(state_store)
            return _store_confirmed_answer(state_store, cat, questions, step, confirmed_text, code)
        if decision == "retry":
            state_store["pending_readback"] = ""
            state_store["voice_state"] = "waiting"
            return {
                "status": "retry",
                "action": "retry",
                "message": "Okay, please provide your answer again.",
                "question": get_active_question(state_store, code),
            }
        # User typed a replacement answer directly
        if require_readback:
            prompt = stage_answer_for_readback(state_store, redacted_input, code)
            return {
                "status": "readback",
                "action": "readback",
                "message": prompt,
                "question": get_active_question(state_store, code),
            }

    if not redacted_input:
        return {
            "status": "empty",
            "action": "none",
            "message": "Please enter or speak an answer.",
            "question": get_active_question(state_store, code),
        }

    if require_readback:
        prompt = stage_answer_for_readback(state_store, redacted_input, code)
        return {
            "status": "readback",
            "action": "readback",
            "message": prompt,
            "question": get_active_question(state_store, code),
        }

    return _store_confirmed_answer(state_store, cat, questions, step, redacted_input, code)


def confirm_current_readback(
    state_store: MutableMapping[str, object],
    lang: str = "en",
) -> dict[str, object]:
    """Tap-confirm the currently staged readback answer."""
    init_wizard_state(state_store)
    code = validate_language(lang)
    cat = str(state_store["wizard_category"])
    questions = get_questions_for_category(cat, code)
    step = int(state_store["wizard_step"])  # type: ignore[arg-type]
    confirmed_text = accept_staged_answer(state_store)
    if not confirmed_text:
        return {
            "status": "empty",
            "action": "none",
            "message": "No answer pending confirmation.",
            "question": get_active_question(state_store, code),
        }
    return _store_confirmed_answer(state_store, cat, questions, step, confirmed_text, code)


def retry_current_readback(
    state_store: MutableMapping[str, object],
    lang: str = "en",
) -> dict[str, object]:
    """Reject staged readback answer so user can re-enter or re-record."""
    init_wizard_state(state_store)
    code = validate_language(lang)
    state_store["pending_readback"] = ""
    state_store["voice_state"] = "waiting"
    return {
        "status": "retry",
        "action": "retry",
        "message": "Cleared. Please speak or type your answer again.",
        "question": get_active_question(state_store, code),
    }


def finalize_wizard_submission(
    state_store: MutableMapping[str, object],
    confirmed: bool,
    free_text: str = "",
) -> WizardAnswers:
    """Finalize wizard submission only when explicitly confirmed."""
    init_wizard_state(state_store)
    if not confirmed:
        raise ValueError("Explicit confirmation is required to submit the intake.")
    cat = str(state_store["wizard_category"])
    answers_dict = dict(state_store.get("wizard_slot_answers", {}))  # type: ignore[arg-type]
    answers = extract_wizard_answers(cat, answers_dict, free_text=free_text)
    answers.completed = True
    answers.confirmed = True
    state_store["wizard_answers"] = answers
    state_store["wizard_awaiting_submit_confirm"] = False
    state_store["wizard_submitted"] = True
    return answers


def _store_confirmed_answer(
    state_store: MutableMapping[str, object],
    cat: str,
    questions: list[dict[str, str]],
    step: int,
    answer_text: str,
    lang_code: str,
) -> dict[str, object]:
    slot_answers = dict(state_store.get("wizard_slot_answers", {}))  # type: ignore[arg-type]
    if 0 <= step < len(questions):
        slot_key = questions[step]["slot"]
        slot_answers[slot_key] = answer_text
        state_store["wizard_slot_answers"] = slot_answers

    next_step = step + 1
    state_store["wizard_step"] = next_step
    answers = extract_wizard_answers(cat, slot_answers)
    state_store["wizard_answers"] = answers

    if next_step >= len(questions):
        state_store["wizard_awaiting_submit_confirm"] = True
        return {
            "status": "ready_to_submit",
            "action": "confirm_submit",
            "message": "All questions answered. Please confirm to submit your intake.",
            "question": None,
        }

    return {
        "status": "saved",
        "action": "next",
        "message": "Answer saved.",
        "question": get_active_question(state_store, lang_code),
    }
