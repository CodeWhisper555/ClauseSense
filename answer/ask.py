"""Follow-up Q&A over contract + retrieved law passages (4-turn memory, voice-ready)."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np

from answer.llm import ProviderCaller
from answer.prompts import build_ask_prompt
from answer.verify import call_llm_strict_json, verify_claim
from config import ASK_MEMORY_TURNS, PACK_THRESHOLDS, UNSET_THRESHOLD
from intake.intake_router import route_voice_input, try_speak
from intake.redact import redact_pii
from knowledge.index import PackIndex
from knowledge.packs import load_pack
from knowledge.retrieve import retrieve
from language.langs import validate_language
from language.translate import translate
from safety.coverage import enforce_non_advisory_phrasing, format_guided_guidance
from safety.urgent import check_urgent_safety
from schemas import AskTurn

def _match_contract_passages(
    question: str,
    contract_chunks: list[dict[str, object]],
    top_n: int = 3,
) -> list[dict[str, object]]:
    tokens = {tok for tok in question.lower().split() if len(tok) > 2}
    if not contract_chunks:
        return []
    scored: list[tuple[int, dict[str, object]]] = []
    for ch in contract_chunks:
        text = str(ch.get("text", "")).lower()
        overlap = sum(1 for t in tokens if t in text)
        scored.append((overlap, ch))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:top_n]]


def ask_followup(
    question: str,
    pack_id: str,
    contract_chunks: list[dict[str, object]] | None = None,
    history: list[AskTurn] | None = None,
    state: str = "Other",
    lang: str = "en",
    threshold: float | None | object = UNSET_THRESHOLD,
    verifier_enabled: bool = True,
    voice_enabled: bool = False,
    audio_bytes: bytes | None = None,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    cache_dir: Path | None = None,
    embedder: Callable[[list[str]], np.ndarray] | None = None,
    index: PackIndex | None = None,
    provider_caller: ProviderCaller | None = None,
    preferred_model: str | None = None,
) -> dict[str, object]:
    """Answer a follow-up question grounded in contract + law passages."""
    code = validate_language(lang)
    prior_turns = list(history or [])[-ASK_MEMORY_TURNS:]

    resolved_q = question
    voice_notice: str | None = None
    if audio_bytes is not None:
        routed = route_voice_input(audio_bytes, lang=code, voice_enabled=voice_enabled)
        if routed.ok and routed.transcript is not None:
            resolved_q = routed.transcript.text
        else:
            voice_notice = routed.notice

    safe_q, _ = redact_pii(resolved_q)
    if not safe_q.strip():
        return {
            "status": "no_evidence",
            "answer": "",
            "citations": [],
            "retrieved_context": [],
            "model_used": "",
            "audio_bytes": None,
            "voice_notice": voice_notice or "Please ask a question.",
            "history": prior_turns,
        }

    urgent = check_urgent_safety(safe_q, lang=code)
    if urgent.triggered:
        return {
            "status": "urgent_stopped",
            "answer": urgent.local_message,
            "citations": [],
            "retrieved_context": [],
            "model_used": "",
            "audio_bytes": None,
            "voice_notice": voice_notice,
            "history": prior_turns,
        }

    pack = load_pack(pack_id, packs_dir=packs_dir, laws_dir=laws_dir)
    if pack.coverage_level == "guided":
        guided_msg = format_guided_guidance(pack)
        audio_out, speak_notice = try_speak(guided_msg, lang=code, voice_enabled=voice_enabled)
        return {
            "status": "guided",
            "answer": guided_msg,
            "citations": [],
            "retrieved_context": [],
            "model_used": "",
            "audio_bytes": audio_out,
            "voice_notice": voice_notice or speak_notice,
            "history": (prior_turns + [AskTurn(role="user", text=safe_q), AskTurn(role="assistant", text=guided_msg)])[-ASK_MEMORY_TURNS:],
        }

    resolved_threshold = PACK_THRESHOLDS.get(pack_id) if threshold is UNSET_THRESHOLD else threshold
    ret = retrieve(
        query=safe_q,
        pack_id=pack_id,
        state=state,
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        threshold=resolved_threshold,
        embedder=embedder,
        index=index,
    )
    if ret.status != "ok" or not ret.hits:
        return {
            "status": "no_evidence",
            "answer": ret.reason or "no_evidence",
            "citations": [],
            "retrieved_context": [],
            "model_used": "",
            "audio_bytes": None,
            "voice_notice": voice_notice,
            "history": prior_turns,
        }

    law_passages = [h.chunk for h in ret.hits]
    matched_contract = _match_contract_passages(safe_q, contract_chunks or [])
    sys_p, usr_p = build_ask_prompt(safe_q, matched_contract, law_passages, prior_turns)
    parsed, model_used, _, err = call_llm_strict_json(
        sys_p,
        usr_p,
        required_keys=("answer", "rule_doc", "rule_section", "rule_excerpt"),
        provider_caller=provider_caller,
        preferred_model=preferred_model,
    )
    if parsed is None or parsed.get("insufficient_evidence") is True:
        return {
            "status": "no_evidence",
            "answer": err or str(parsed.get("reason") if parsed else "no_evidence"),
            "citations": [],
            "retrieved_context": law_passages,
            "model_used": model_used,
            "audio_bytes": None,
            "voice_notice": voice_notice,
            "history": prior_turns,
        }

    citations: list[str] = [str(c) for c in (parsed.get("contract_citations") or []) if str(c).strip()]
    rule_doc = str(parsed.get("rule_doc", "")).strip()
    rule_section = str(parsed.get("rule_section", "")).strip()
    rule_excerpt = str(parsed.get("rule_excerpt", "")).strip()

    if rule_doc or rule_section or rule_excerpt:
        ok, verify_reason, matched_chunk, _ = verify_claim(
            {
                "user_issue": safe_q,
                "answer": str(parsed.get("answer", "")),
                "rule_doc": rule_doc,
                "rule_section": rule_section,
                "rule_excerpt": rule_excerpt,
            },
            passages=law_passages,
            verifier_enabled=verifier_enabled,
            provider_caller=provider_caller,
            preferred_model=preferred_model,
        )
        if not ok or matched_chunk is None:
            return {
                "status": "no_evidence",
                "answer": verify_reason,
                "citations": [],
                "retrieved_context": law_passages,
                "model_used": model_used,
                "audio_bytes": None,
                "voice_notice": voice_notice,
                "history": prior_turns,
            }
        citations.append(f"[{matched_chunk.doc}, {matched_chunk.section}]")

    raw_answer = enforce_non_advisory_phrasing(
        str(parsed.get("answer", "")),
        uses_state_law=pack.uses_state_law,
    )
    translated = translate(raw_answer, "en", code) if code != "en" else None
    final_answer = translated or raw_answer

    audio_out, speak_notice = try_speak(final_answer, lang=code, voice_enabled=voice_enabled)
    new_history = (
        prior_turns
        + [
            AskTurn(role="user", text=safe_q),
            AskTurn(role="assistant", text=final_answer, citations=citations, model_used=model_used),
        ]
    )[-ASK_MEMORY_TURNS:]

    return {
        "status": "ok",
        "answer": final_answer,
        "citations": citations,
        "retrieved_context": law_passages,
        "model_used": model_used,
        "audio_bytes": audio_out,
        "voice_notice": voice_notice or speak_notice,
        "history": new_history,
    }
