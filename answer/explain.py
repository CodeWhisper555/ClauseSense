"""Retrieval-gated plain-language explanation with speakable English & translation."""

from __future__ import annotations

from answer.llm import ProviderCaller
from answer.prompts import build_explain_prompt
from answer.verify import call_llm_strict_json, verify_claim
from intake.redact import redact_pii
from language.langs import validate_language
from language.speakable import to_speakable
from language.translate import translate
from safety.coverage import (
    citation_from_chunk,
    enforce_non_advisory_phrasing,
    format_guided_guidance,
)
from schemas import AnswerResult, PackConfig, RetrievalResult, WizardAnswers


def build_guided_answer(pack: PackConfig | None, lang: str = "en") -> AnswerResult:
    """Return a safe guided-pack response with no legal sections, deadlines, fees, or forums."""
    code = validate_language(lang)
    plain_en = format_guided_guidance(pack)
    chunks = to_speakable(plain_en)
    translated = translate(plain_en, "en", code) if code != "en" else None
    return AnswerResult(
        status="guided",
        coverage="guided",
        summary=translated or plain_en,
        plain_english=plain_en,
        translated_summary=translated,
        speakable_chunks=chunks,
        citations=[],
        model_used="",
        verified=False,
        reason="No verified law loaded",
        llm_calls=0,
    )


def explain_with_passages(
    complaint_text: str,
    answers: WizardAnswers,
    retrieval_result: RetrievalResult,
    lang: str = "en",
    verifier_enabled: bool = True,
    uses_state_law: bool = False,
    provider_caller: ProviderCaller | None = None,
    preferred_model: str | None = None,
) -> AnswerResult:
    """Generate a citation-verified plain-language explanation from retrieved passages only."""
    code = validate_language(lang)

    if retrieval_result.status != "ok" or not retrieval_result.hits:
        return AnswerResult(
            status="no_evidence",
            coverage="law-backed",
            summary="",
            plain_english="",
            citations=[],
            verified=False,
            reason=retrieval_result.reason or "no_evidence",
            llm_calls=0,
        )

    passages = [hit.chunk for hit in retrieval_result.hits]
    safe_complaint, _ = redact_pii(complaint_text)
    sys_p, usr_p = build_explain_prompt(
        safe_complaint,
        answers,
        passages,
        uses_state_law=uses_state_law,
    )

    parsed, model_used, gen_calls, err = call_llm_strict_json(
        sys_p,
        usr_p,
        required_keys=("summary_sentences", "rule_doc", "rule_section", "rule_excerpt"),
        provider_caller=provider_caller,
        preferred_model=preferred_model,
    )
    if parsed is None:
        return AnswerResult(
            status="no_evidence",
            coverage="law-backed",
            model_used=model_used,
            verified=False,
            reason=err or "service unavailable",
            llm_calls=gen_calls,
        )

    if parsed.get("insufficient_evidence") is True:
        return AnswerResult(
            status="no_evidence",
            coverage="law-backed",
            model_used=model_used,
            verified=False,
            reason=str(parsed.get("reason") or "Retrieved passages do not address the issue."),
            llm_calls=gen_calls,
        )

    raw_sentences = parsed.get("summary_sentences")
    if not isinstance(raw_sentences, list) or not raw_sentences:
        return AnswerResult(
            status="no_evidence",
            coverage="law-backed",
            model_used=model_used,
            verified=False,
            reason="Missing summary_sentences in JSON.",
            llm_calls=gen_calls,
        )

    english_raw = " ".join(str(s).strip() for s in raw_sentences if str(s).strip())
    if not english_raw:
        return AnswerResult(
            status="no_evidence",
            coverage="law-backed",
            model_used=model_used,
            verified=False,
            reason="Empty summary sentences.",
            llm_calls=gen_calls,
        )

    claim_payload: dict[str, object] = {
        "user_issue": safe_complaint,
        "summary": english_raw,
        "rule_doc": str(parsed.get("rule_doc", "")),
        "rule_section": str(parsed.get("rule_section", "")),
        "rule_excerpt": str(parsed.get("rule_excerpt", "")),
    }
    verified_ok, verify_reason, matched_chunk, verify_calls = verify_claim(
        claim_payload,
        passages=passages,
        verifier_enabled=verifier_enabled,
        provider_caller=provider_caller,
        preferred_model=preferred_model,
    )
    total_calls = gen_calls + verify_calls

    if not verified_ok or matched_chunk is None:
        return AnswerResult(
            status="no_evidence",
            coverage="law-backed",
            model_used=model_used,
            verified=False,
            reason=verify_reason,
            llm_calls=total_calls,
        )

    state_law_flag = uses_state_law or (matched_chunk.jurisdiction == "AP")
    plain_en = enforce_non_advisory_phrasing(english_raw, uses_state_law=state_law_flag)
    speakable = to_speakable(plain_en)
    translated = translate(plain_en, "en", code) if code != "en" else None
    citation = citation_from_chunk(matched_chunk, str(claim_payload["rule_excerpt"]))

    return AnswerResult(
        status="ok",
        coverage="law-backed",
        summary=translated or plain_en,
        plain_english=plain_en,
        translated_summary=translated,
        speakable_chunks=speakable,
        citations=[citation],
        model_used=model_used,
        verified=True,
        reason="",
        llm_calls=total_calls,
    )
