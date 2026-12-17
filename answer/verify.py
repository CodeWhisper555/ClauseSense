"""Code-level citation verification and optional LLM verifier pass."""

from __future__ import annotations

import json
from typing import Any

from answer.llm import BadRequestError, ProviderCaller, ServiceUnavailable, call_llm
from answer.prompts import build_verify_prompt
from schemas import LawChunk


def normalize_for_match(text: str) -> str:
    """Normalize whitespace for exact substring and identifier matching."""
    return " ".join((text or "").split()).strip()


def parse_strict_json(raw_text: str) -> dict[str, Any] | None:
    """Parse strict JSON object without tolerating non-JSON prose."""
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return None
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def call_llm_strict_json(
    system_prompt: str,
    user_prompt: str,
    required_keys: tuple[str, ...],
    provider_caller: ProviderCaller | None = None,
    preferred_model: str | None = None,
) -> tuple[dict[str, Any] | None, str, int, str]:
    """Call LLM expecting strict JSON; retry once on invalid JSON, else fail cleanly.

    Returns (parsed_dict_or_None, model_used, llm_calls, error_reason).
    """
    calls = 0
    model_used = ""
    last_reason = "Invalid JSON response"

    for attempt in range(2):
        prompt_sys = (
            system_prompt
            if attempt == 0
            else f"{system_prompt}\nREMINDER: Your previous output was invalid JSON. Output ONLY a valid JSON object."
        )
        try:
            calls += 1
            resp = call_llm(
                prompt_sys,
                user_prompt,
                provider_caller=provider_caller,
                preferred_model=preferred_model,
            )
            model_used = resp.model
        except BadRequestError:
            raise
        except ServiceUnavailable as exc:
            return None, model_used, calls, f"service unavailable ({exc})"

        parsed = parse_strict_json(resp.text)
        if parsed is not None and all(k in parsed for k in required_keys):
            return parsed, model_used, calls, ""
        last_reason = "Invalid or incomplete JSON from model"

    return None, model_used, calls, last_reason


def check_citation_in_passages(
    rule_doc: str,
    rule_section: str,
    rule_excerpt: str,
    passages: list[LawChunk],
) -> LawChunk | None:
    """Verify rule_doc, rule_section, and whitespace-normalized excerpt match a retrieved chunk."""
    norm_doc = normalize_for_match(rule_doc)
    norm_sec = normalize_for_match(rule_section)
    norm_exc = normalize_for_match(rule_excerpt)
    if not norm_doc or not norm_sec or not norm_exc:
        return None

    for chunk in passages:
        if (
            normalize_for_match(chunk.doc) == norm_doc
            and normalize_for_match(chunk.section) == norm_sec
            and norm_exc in normalize_for_match(chunk.text)
        ):
            return chunk
    return None


def verify_claim(
    claim_payload: dict[str, object],
    passages: list[LawChunk],
    verifier_enabled: bool = True,
    provider_caller: ProviderCaller | None = None,
    preferred_model: str | None = None,
) -> tuple[bool, str, LawChunk | None, int]:
    """Run code-level citation check followed by optional LLM verifier pass.

    Returns (verified_ok, reason, matched_chunk, llm_calls).
    """
    rule_doc = str(claim_payload.get("rule_doc", ""))
    rule_section = str(claim_payload.get("rule_section", ""))
    rule_excerpt = str(claim_payload.get("rule_excerpt", ""))

    matched_chunk = check_citation_in_passages(
        rule_doc=rule_doc,
        rule_section=rule_section,
        rule_excerpt=rule_excerpt,
        passages=passages,
    )
    if matched_chunk is None:
        return False, "Citation mismatch or excerpt not found in retrieved passages.", None, 0

    if not verifier_enabled:
        return True, "Code citation check passed.", matched_chunk, 0

    sys_p, usr_p = build_verify_prompt(claim_payload, [matched_chunk])
    parsed, _, calls, err = call_llm_strict_json(
        sys_p,
        usr_p,
        required_keys=("supported", "reason"),
        provider_caller=provider_caller,
        preferred_model=preferred_model,
    )
    if parsed is None:
        return False, err or "Verifier failed.", None, calls

    if parsed.get("supported") is not True:
        reason = str(parsed.get("reason") or "Verifier rejected claim.")
        return False, reason, None, calls

    return True, str(parsed.get("reason") or "Verified."), matched_chunk, calls
