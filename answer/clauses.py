"""Sequential contract-clause analysis, Dashboard metrics, and Action Plan (no LLM in Dashboard/Plan)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Callable, Sequence

import numpy as np

from answer.llm import ProviderCaller
from answer.prompts import build_clause_prompt
from answer.verify import call_llm_strict_json, verify_claim
from config import MAX_CLAUSE_ANALYSIS_COUNT, PACK_THRESHOLDS, UNSET_THRESHOLD
from intake.redact import redact_pii
from intake.segment import ClauseSegment
from knowledge.index import PackIndex
from knowledge.retrieve import retrieve
from language.langs import validate_language
from language.translate import translate
from safety.coverage import (
    GUIDED_NO_LAW_HEADER,
    enforce_non_advisory_phrasing,
    format_guided_guidance,
)
from schemas import ClauseFinding, PackConfig

NO_EVIDENCE_LABEL = "Not enough evidence, not the same as safe"
GUIDED_LABEL = GUIDED_NO_LAW_HEADER


def _coerce_clause_item(item: str | ClauseSegment | dict[str, object]) -> tuple[str, int | None]:
    if isinstance(item, ClauseSegment):
        return item.text, item.page
    if isinstance(item, dict):
        page_val = item.get("page")
        page_num = int(page_val) if isinstance(page_val, int) and page_val > 0 else None
        return str(item.get("text", "")), page_num
    return str(item), 1


def analyze_single_clause(
    clause_text: str,
    clause_index: int,
    pack_config: PackConfig,
    clause_page: int | None = 1,
    state: str = "Other",
    lang: str = "en",
    threshold: float | None | object = UNSET_THRESHOLD,
    verifier_enabled: bool = True,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    cache_dir: Path | None = None,
    embedder: Callable[[list[str]], np.ndarray] | None = None,
    index: PackIndex | None = None,
    provider_caller: ProviderCaller | None = None,
    preferred_model: str | None = None,
) -> ClauseFinding:
    """Analyze one redacted contract clause with threshold gating and citation checks."""
    code = validate_language(lang)
    safe_clause, _ = redact_pii(clause_text)

    if pack_config.coverage_level == "guided":
        return ClauseFinding(
            clause_index=clause_index,
            clause_page=clause_page,
            clause_text=safe_clause,
            clause_type="other",
            risk_level="unknown",
            explanation=format_guided_guidance(pack_config),
            suggested_question="Would you like a lawyer to review this clause?",
            status="guided",
            verified=False,
        )

    # Rule: any non-no_evidence finding requires a valid contract page AND citation
    if clause_page is None or clause_page < 1:
        return ClauseFinding(
            clause_index=clause_index,
            clause_page=None,
            clause_text=safe_clause,
            clause_type="other",
            risk_level="unknown",
            explanation=NO_EVIDENCE_LABEL,
            status="no_evidence",
            verified=False,
        )

    resolved_threshold = (
        PACK_THRESHOLDS.get(pack_config.pack_id) if threshold is UNSET_THRESHOLD else threshold
    )
    ret = retrieve(
        query=safe_clause,
        pack_id=pack_config.pack_id,
        state=state,
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        threshold=resolved_threshold,
        embedder=embedder,
        index=index,
    )
    if ret.status != "ok" or not ret.hits:
        return ClauseFinding(
            clause_index=clause_index,
            clause_page=clause_page,
            clause_text=safe_clause,
            clause_type="other",
            risk_level="unknown",
            explanation=NO_EVIDENCE_LABEL,
            status="no_evidence",
            verified=False,
        )

    passages = [h.chunk for h in ret.hits]
    sys_p, usr_p = build_clause_prompt(
        safe_clause,
        pack_config.checklist,
        passages,
        uses_state_law=pack_config.uses_state_law,
    )
    parsed, model_used, _, _ = call_llm_strict_json(
        sys_p,
        usr_p,
        required_keys=(
            "clause_type",
            "risk_level",
            "explanation",
            "rule_doc",
            "rule_section",
            "rule_excerpt",
            "suggested_question",
        ),
        provider_caller=provider_caller,
        preferred_model=preferred_model,
    )
    if parsed is None or parsed.get("insufficient_evidence") is True:
        return ClauseFinding(
            clause_index=clause_index,
            clause_page=clause_page,
            clause_text=safe_clause,
            clause_type="other",
            risk_level="unknown",
            explanation=NO_EVIDENCE_LABEL,
            model_used=model_used,
            status="no_evidence",
            verified=False,
        )

    verified_ok, _, matched_chunk, _ = verify_claim(
        {
            "user_issue": safe_clause,
            "explanation": str(parsed.get("explanation", "")),
            "rule_doc": str(parsed.get("rule_doc", "")),
            "rule_section": str(parsed.get("rule_section", "")),
            "rule_excerpt": str(parsed.get("rule_excerpt", "")),
        },
        passages=passages,
        verifier_enabled=verifier_enabled,
        provider_caller=provider_caller,
        preferred_model=preferred_model,
    )
    if not verified_ok or matched_chunk is None:
        return ClauseFinding(
            clause_index=clause_index,
            clause_page=clause_page,
            clause_text=safe_clause,
            clause_type="other",
            risk_level="unknown",
            explanation=NO_EVIDENCE_LABEL,
            model_used=model_used,
            status="no_evidence",
            verified=False,
        )

    clause_type = str(parsed.get("clause_type", "other")).strip()
    if clause_type not in pack_config.checklist:
        clause_type = "other"

    raw_risk = str(parsed.get("risk_level", "unknown")).strip().lower()
    if raw_risk == "medium":
        risk_level = "review"
    elif raw_risk in ("low", "review", "high", "unknown"):
        risk_level = raw_risk
    else:
        risk_level = "unknown"

    state_law_flag = pack_config.uses_state_law or (matched_chunk.jurisdiction == "AP")
    explanation = enforce_non_advisory_phrasing(
        str(parsed.get("explanation", "")),
        uses_state_law=state_law_flag,
    )
    excerpt = str(parsed.get("rule_excerpt", "")).strip()
    gloss = (translate(excerpt, "en", code) or "") if code != "en" else ""

    return ClauseFinding(
        clause_index=clause_index,
        clause_page=clause_page,
        clause_text=safe_clause,
        clause_type=clause_type,
        risk_level=risk_level,  # type: ignore[arg-type]
        explanation=explanation,
        rule_doc=matched_chunk.doc,
        rule_section=matched_chunk.section,
        rule_excerpt=excerpt,
        citation_gloss=gloss,
        suggested_question=str(parsed.get("suggested_question", "")).strip(),
        source_url=matched_chunk.source_url,
        last_verified=matched_chunk.last_verified,
        applicability_note=matched_chunk.applicability_note,
        jurisdiction=matched_chunk.jurisdiction,
        model_used=model_used,
        status="ok",
        verified=True,
    )


def analyze_contract_clauses(
    clauses: Sequence[str | ClauseSegment | dict[str, object]],
    pack_config: PackConfig,
    state: str = "Other",
    lang: str = "en",
    threshold: float | None | object = UNSET_THRESHOLD,
    verifier_enabled: bool = True,
    progress_callback: Callable[[int, int], None] | None = None,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    cache_dir: Path | None = None,
    embedder: Callable[[list[str]], np.ndarray] | None = None,
    index: PackIndex | None = None,
    provider_caller: ProviderCaller | None = None,
    preferred_model: str | None = None,
) -> list[ClauseFinding]:
    """Sequentially analyze up to 30 contract clauses with progress callbacks."""
    capped = list(clauses)[:MAX_CLAUSE_ANALYSIS_COUNT]
    total = len(capped)
    findings: list[ClauseFinding] = []
    for idx, item in enumerate(capped, start=1):
        if progress_callback is not None:
            progress_callback(idx, total)
        c_text, c_page = _coerce_clause_item(item)
        findings.append(
            analyze_single_clause(
                clause_text=c_text,
                clause_index=idx,
                clause_page=c_page,
                pack_config=pack_config,
                state=state,
                lang=lang,
                threshold=threshold,
                verifier_enabled=verifier_enabled,
                packs_dir=packs_dir,
                laws_dir=laws_dir,
                cache_dir=cache_dir,
                embedder=embedder,
                index=index,
                provider_caller=provider_caller,
                preferred_model=preferred_model,
            )
        )
    return findings


def compute_dashboard_metrics(
    findings: list[ClauseFinding],
    total_clauses: int | None = None,
) -> dict[str, object]:
    """Compute Dashboard counts by risk level and law source purely in code (zero LLM calls)."""
    risk_counts: Counter[str] = Counter(
        {"high": 0, "review": 0, "low": 0, "no_evidence": 0, "guided": 0}
    )
    source_counts: Counter[str] = Counter()

    for f in findings:
        if f.status == "no_evidence":
            risk_counts["no_evidence"] += 1
            source_counts[NO_EVIDENCE_LABEL] += 1
        elif f.status == "guided":
            risk_counts["guided"] += 1
            source_counts[GUIDED_LABEL] += 1
        else:
            lvl = "review" if f.risk_level in ("medium", "review") else f.risk_level
            if lvl not in ("high", "review", "low"):
                lvl = "review"
            risk_counts[lvl] += 1
            src = f.rule_doc or "Unspecified source"
            source_counts[src] += 1

    analyzed = len(findings)
    unassessed = max(0, (total_clauses or analyzed) - analyzed)
    return {
        "total_analyzed": analyzed,
        "unassessed_count": unassessed,
        "risk_counts": dict(risk_counts),
        "source_counts": dict(source_counts),
        "no_evidence_label": NO_EVIDENCE_LABEL,
        "guided_label": GUIDED_LABEL,
    }


def detect_missing_topics(
    pack_config: PackConfig,
    full_contract_text: str,
) -> list[str]:
    """Return checklist topics (excluding 'other') whose keywords do not appear in the contract."""
    low = (full_contract_text or "").lower()
    missing: list[str] = []
    for item in pack_config.checklist:
        if item == "other":
            continue
        keywords = pack_config.topic_keywords.get(item, [])
        if not keywords or not any(kw.lower() in low for kw in keywords):
            missing.append(item)
    return missing


def build_action_plan(
    findings: list[ClauseFinding],
    pack_config: PackConfig,
    full_contract_text: str = "",
    unassessed_clauses: Sequence[str | ClauseSegment | dict[str, object]] | None = None,
    lang: str = "en",
) -> dict[str, object]:
    """Build prioritized Action Plan (high -> review) and Markdown report with zero LLM calls."""
    code = validate_language(lang)
    high_items = [
        f for f in findings if f.status == "ok" and f.risk_level == "high"
    ]
    review_items = [
        f for f in findings if f.status == "ok" and f.risk_level in ("review", "medium")
    ]
    ordered = sorted(high_items, key=lambda x: x.clause_index) + sorted(
        review_items, key=lambda x: x.clause_index
    )

    topics_not_detected = detect_missing_topics(pack_config, full_contract_text)
    unassessed_list: list[dict[str, object]] = []
    for idx, item in enumerate(unassessed_clauses or [], start=1):
        txt, pg = _coerce_clause_item(item)
        unassessed_list.append(
            {
                "index": idx,
                "page": pg or 1,
                "preview": txt[:160],
            }
        )

    lines: list[str] = [
        f"# ClauseSense Action Plan — {pack_config.label}",
        "",
        f"Coverage: {pack_config.coverage_level}",
        f"Coverage note: {pack_config.coverage_note}",
        "",
        "## Priority Clauses (High then Review)",
    ]
    if not ordered:
        lines.append("- No high or review findings verified yet.")
    else:
        for item in ordered:
            risk_tag = item.risk_level.upper()
            lines.append(
                f"- **[{risk_tag}] Clause {item.clause_index} (Page {item.clause_page or '?'}, "
                f"{item.clause_type})**: {item.explanation} "
                f"| Citation: `{item.rule_doc}, {item.rule_section}` "
                f"| Suggested question: {item.suggested_question or 'Ask a lawyer to review.'}"
            )

    lines.extend(["", "## Topics Not Detected in Contract"])
    if topics_not_detected:
        for topic in topics_not_detected:
            lines.append(f"- {topic}")
    else:
        lines.append("- All checklist topics matched at least one keyword.")

    lines.extend(["", "## Unassessed Clauses"])
    if unassessed_list:
        for u in unassessed_list:
            lines.append(f"- Page {u['page']}: {u['preview']}")
    else:
        lines.append("- None.")

    lines.extend(["", "---", "Not legal advice. Consult a lawyer."])
    md_report = "\n".join(lines)

    spoken_summary_en = (
        f"Action plan for {pack_config.label}. "
        f"Found {len(high_items)} high priority items and {len(review_items)} review items. "
        f"{len(topics_not_detected)} checklist topics were not detected."
    )
    translated_spoken = (
        translate(spoken_summary_en, "en", code) if code != "en" else None
    )

    return {
        "ordered_items": ordered,
        "high_count": len(high_items),
        "review_count": len(review_items),
        "topics_not_detected": topics_not_detected,
        "unassessed_clauses": unassessed_list,
        "markdown": md_report,
        "spoken_text": translated_spoken or spoken_summary_en,
    }
