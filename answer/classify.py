"""LLM category suggestion and explicit voice/tap user confirmation."""

from __future__ import annotations

from answer.llm import ProviderCaller
from answer.prompts import build_classify_prompt
from answer.verify import call_llm_strict_json
from config import CATEGORIES
from intake.redact import redact_pii
from schemas import ClassificationResult
from voice.readback import parse_confirmation


def suggest_category(
    complaint_text: str,
    provider_caller: ProviderCaller | None = None,
    preferred_model: str | None = None,
) -> ClassificationResult:
    """Suggest one category from CATEGORIES (or unsupported) via LLM strict JSON."""
    safe_text, _ = redact_pii(complaint_text)
    if not safe_text.strip():
        return ClassificationResult(
            suggested_category="unsupported",
            supported=False,
            confirmed=False,
            reason="Empty complaint text.",
        )

    sys_p, usr_p = build_classify_prompt(safe_text, CATEGORIES)
    parsed, model_used, _, err = call_llm_strict_json(
        sys_p,
        usr_p,
        required_keys=("category", "reason"),
        provider_caller=provider_caller,
        preferred_model=preferred_model,
    )
    if parsed is None:
        return ClassificationResult(
            suggested_category="unsupported",
            supported=False,
            confirmed=False,
            model_used=model_used,
            reason=err or "service unavailable",
        )

    cat = str(parsed.get("category", "")).strip()
    reason = str(parsed.get("reason", "")).strip()
    if cat == "unsupported" or cat not in CATEGORIES:
        return ClassificationResult(
            suggested_category="unsupported",
            supported=False,
            confirmed=False,
            model_used=model_used,
            reason=reason or "Outside supported categories; refer to legal aid.",
        )

    return ClassificationResult(
        suggested_category=cat,
        supported=True,
        confirmed=False,
        model_used=model_used,
        reason=reason,
    )


def confirm_classification(
    result: ClassificationResult,
    confirmed: bool = False,
    spoken_response: str = "",
    lang: str = "en",
    override_category: str | None = None,
) -> ClassificationResult:
    """Confirm (or override) category by tap or voice; no answer runs before confirmation."""
    is_confirmed = bool(confirmed)
    if not is_confirmed and spoken_response.strip():
        is_confirmed = parse_confirmation(spoken_response, lang=lang) == "confirm"

    if not result.supported and override_category is None:
        return result.model_copy(update={"confirmed": False})

    chosen = result.suggested_category
    supported = result.supported
    if override_category is not None:
        if override_category in CATEGORIES:
            chosen = override_category
            supported = True
        else:
            chosen = "unsupported"
            supported = False
            is_confirmed = False

    return result.model_copy(
        update={
            "suggested_category": chosen,
            "supported": supported,
            "confirmed": is_confirmed if supported else False,
        }
    )
