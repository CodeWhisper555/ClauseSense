"""End-to-end Phase 3 orchestration pipeline: redact -> urgent -> classify -> confirm -> retrieve -> gate -> explain -> verify -> plan."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, MutableMapping

import numpy as np

from answer.classify import confirm_classification, suggest_category
from answer.explain import build_guided_answer, explain_with_passages
from answer.llm import ProviderCaller
from config import CATEGORIES, PACKS_DIR, UNSET_THRESHOLD
from intake.redact import redact_pii
from knowledge.index import PackIndex
from knowledge.packs import load_pack
from knowledge.procedure import get_procedure_summary
from knowledge.retrieve import retrieve
from language.normalize import normalize_text
from safety.coverage import get_category_coverage
from safety.urgent import check_urgent_safety
from schemas import Case, ClassificationResult, PipelineResult, WizardAnswers

def clear_analysis_state(state_store: MutableMapping[str, object]) -> None:
    """Clear findings, ask chat history, and case answer when type/state/language changes."""
    state_store["clause_findings"] = []
    state_store["ask_history"] = []
    state_store["ask_last_result"] = None
    state_store["case_pipeline_result"] = None
    state_store["case_classification"] = None


def _combine_case_text(case: Case, answers: WizardAnswers) -> str:
    parts = [
        case.redacted_text or case.complaint_text,
        answers.who,
        answers.what,
        answers.when,
        answers.where,
        answers.amount,
        answers.evidence,
        answers.desired_outcome,
    ]
    return normalize_text(" ".join(p for p in parts if p and p.strip()))


def run_case(
    case: Case,
    answers: WizardAnswers,
    state: str = "Other",
    threshold: float | None | object = UNSET_THRESHOLD,
    verifier_enabled: bool = True,
    classification_confirmed: bool = False,
    classification_result: ClassificationResult | None = None,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    cache_dir: Path | None = None,
    embedder: Callable[[list[str]], np.ndarray] | None = None,
    index: PackIndex | None = None,
    provider_caller: ProviderCaller | None = None,
    preferred_model: str | None = None,
) -> PipelineResult:
    """Run the Phase 3 retrieval-gated pipeline and return a structured PipelineResult."""
    # 1. Redact
    combined_raw = _combine_case_text(case, answers)
    safe_text, _ = redact_pii(combined_raw)
    active_cat = (
        answers.category
        if answers.category in CATEGORIES
        else (case.category if case.category in CATEGORIES else "other")
    )
    coverage = get_category_coverage(active_cat, laws_dir=laws_dir, packs_dir=packs_dir)

    # 2. Urgent safety stop before ANY LLM call
    urgent_res = check_urgent_safety(safe_text, lang=case.language)
    if urgent_res.triggered:
        return PipelineResult(
            case_id=case.case_id,
            status="urgent_stopped",
            coverage=coverage,
            category=active_cat,
            citations=[],
            urgent_message=urgent_res.local_message,
            reason="Urgent safety stop triggered before LLM call.",
        )

    # 3. Classify + 4. Confirm
    cls_res = classification_result
    if cls_res is None:
        if classification_confirmed:
            cls_res = ClassificationResult(
                suggested_category=active_cat,
                supported=True,
                confirmed=True,
                reason="Confirmed by user.",
            )
        else:
            cls_res = suggest_category(
                safe_text,
                provider_caller=provider_caller,
                preferred_model=preferred_model,
            )
            if "service unavailable" in cls_res.reason.lower():
                return PipelineResult(
                    case_id=case.case_id,
                    status="no_evidence",
                    coverage=coverage,
                    category=active_cat,
                    classification=cls_res,
                    citations=[],
                    reason=cls_res.reason,
                )

    if not cls_res.supported:
        return PipelineResult(
            case_id=case.case_id,
            status="unsupported",
            coverage="guided",
            category="other",
            classification=cls_res,
            citations=[],
            reason=cls_res.reason or "Unsupported category; refer to legal aid (NALSA 15100).",
        )

    if classification_confirmed and not cls_res.confirmed:
        cls_res = confirm_classification(cls_res, confirmed=True)

    if not cls_res.confirmed:
        return PipelineResult(
            case_id=case.case_id,
            status="awaiting_confirmation",
            coverage=get_category_coverage(
                cls_res.suggested_category, laws_dir=laws_dir, packs_dir=packs_dir
            ),
            category=cls_res.suggested_category,
            classification=cls_res,
            citations=[],
            reason="Awaiting user confirmation of category before generating answer.",
        )

    active_cat = (
        cls_res.suggested_category
        if cls_res.suggested_category in CATEGORIES
        else active_cat
    )
    pack = load_pack(active_cat, packs_dir=packs_dir, laws_dir=laws_dir)
    procedure = get_procedure_summary(active_cat, packs_dir=packs_dir or PACKS_DIR)

    # Guided pack short-circuit (no legal claims / sections / deadlines / fees / forums)
    if pack.coverage_level == "guided":
        guided_ans = build_guided_answer(pack, lang=case.language)
        return PipelineResult(
            case_id=case.case_id,
            status="guided",
            coverage="guided",
            category=active_cat,
            classification=cls_res,
            answer=guided_ans,
            citations=[],
            procedure=procedure,
            reason="No verified law loaded",
        )

    # 5. Retrieve + 6. Threshold gate
    ret = retrieve(
        query=safe_text,
        pack_id=active_cat,
        state=state,
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        threshold=threshold,
        embedder=embedder,
        index=index,
    )
    if ret.status != "ok":
        return PipelineResult(
            case_id=case.case_id,
            status="no_evidence",
            coverage="law-backed",
            category=active_cat,
            classification=cls_res,
            retrieval=ret,
            citations=[],
            procedure=procedure,
            reason=ret.reason or "no_evidence",
        )

    # 7. Explain + 8. Verify
    ans = explain_with_passages(
        complaint_text=safe_text,
        answers=answers,
        retrieval_result=ret,
        lang=case.language,
        verifier_enabled=verifier_enabled,
        uses_state_law=pack.uses_state_law,
        provider_caller=provider_caller,
        preferred_model=preferred_model,
    )
    if ans.status != "ok":
        return PipelineResult(
            case_id=case.case_id,
            status="no_evidence",
            coverage="law-backed",
            category=active_cat,
            classification=cls_res,
            retrieval=ret,
            answer=ans,
            citations=[],
            procedure=procedure,
            reason=ans.reason or "no_evidence",
        )

    # 9. Plan (procedure.json only; draft via documents/fill.py)
    return PipelineResult(
        case_id=case.case_id,
        status="ok",
        coverage="law-backed",
        category=active_cat,
        classification=cls_res,
        retrieval=ret,
        answer=ans,
        citations=ans.citations,
        procedure=procedure,
        reason="",
    )


def save_demo_result(
    demo_name: str,
    pipeline_result: PipelineResult,
    findings: list[object] | None = None,
    demo_dir: Path | None = None,
) -> Path:
    """Persist a successful demo run to demo/<name>_result.json."""
    target_dir = demo_dir or (Path(__file__).resolve().parent / "demo")
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / f"{demo_name}_result.json"
    payload = {
        "demo_name": demo_name,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "pipeline_result": pipeline_result.model_dump(),
        "findings": [
            f.model_dump() if hasattr(f, "model_dump") else f for f in (findings or [])
        ],
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def load_saved_demo_result(
    demo_name: str,
    demo_dir: Path | None = None,
) -> dict[str, object] | None:
    """Load saved demo/<name>_result.json if a prior successful run was persisted."""
    target_dir = demo_dir or (Path(__file__).resolve().parent / "demo")
    path = target_dir / f"{demo_name}_result.json"
    if not path.is_file():
        return None
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or "pipeline_result" not in data or "saved_at" not in data:
        return None
    return data
