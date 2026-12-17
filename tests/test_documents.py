"""Phase 5 tests for draft autofill, bilingual DRAFT exports, readback, eval, demo persistence, and pack discovery."""

from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
import pytest
from docx import Document as DocxDocument

import answer.llm as llm_mod
from config import PACK_THRESHOLDS, PACKS_DIR
from documents.export import export_docx, export_markdown, export_plaintext
from documents.fill import DRAFT_MARK_EN, DRAFT_MARKS, UrgentDraftBlocked, fill_draft
from documents.translate_doc import parse_read_again_reply, translate_draft_for_readback
from eval.run_eval import evaluate_testset
from knowledge.index import build_or_load_index
from knowledge.packs import load_all_packs
from pipeline import load_saved_demo_result, save_demo_result
from schemas import CitationMetadata, PipelineResult, WizardAnswers
from tests.fixtures.make_pdf import write_synthetic_pdf


def test_draft_autofill_keeps_placeholders_and_never_invents() -> None:
    answers = WizardAnswers(
        category="tenancy",
        who="Mr. Demo Landlord",
        what="Security deposit of Rs. 45,000 was not refunded after vacating.",
        when="",
        where="Bengaluru",
        amount="Rs. 45,000",
        evidence="",
        desired_outcome="Refund of security deposit",
    )
    draft = fill_draft(
        pack_id="tenancy",
        answers=answers,
        lang="te",
        citations=[
            CitationMetadata(
                doc="transfer_of_property_act_1882.pdf",
                section="Section 108",
                page=12,
                excerpt="lessee rights on termination",
                jurisdiction="central",
            )
        ],
    )
    assert "Mr. Demo Landlord" in draft.body
    assert "Rs. 45,000" in draft.body
    assert "Bengaluru" in draft.body
    # Missing fields must remain [PLACEHOLDER]
    assert "[DATE]" in draft.body
    assert "[EVIDENCE_LIST]" in draft.body
    assert "[SENDER_NAME]" in draft.body
    assert DRAFT_MARK_EN in draft.body
    assert DRAFT_MARKS["te"] in draft.body


def test_criminal_pack_produces_complaint_not_legal_notice() -> None:
    answers = WizardAnswers(
        category="criminal",
        who="Unknown Caller",
        what="Unauthorized impersonation call demanding money.",
        when="01-12-2026",
        where="Hyderabad",
    )
    draft = fill_draft(pack_id="criminal", answers=answers, lang="en")
    assert "COMPLAINT" in draft.body.upper()
    assert "NOT A LEGAL NOTICE" in draft.body.upper()
    assert "Station House Officer" in draft.body


def test_urgent_blocks_draft_generation() -> None:
    answers = WizardAnswers(
        category="tenancy",
        what="Someone is threatening to hurt me if I do not leave tonight.",
    )
    with pytest.raises(UrgentDraftBlocked):
        fill_draft(pack_id="tenancy", answers=answers, lang="hi")


def test_exports_have_bilingual_draft_mark_in_md_txt_and_docx_header() -> None:
    answers = WizardAnswers(
        category="consumer",
        who="Demo Seller",
        what="Damaged product delivered and refund refused.",
    )
    draft = fill_draft(pack_id="consumer", answers=answers, lang="hi")

    md = export_markdown(draft, lang="hi")
    txt = export_plaintext(draft, lang="hi")
    docx_bytes = export_docx(draft, lang="hi")

    for content in (md, txt):
        assert DRAFT_MARK_EN in content
        assert DRAFT_MARKS["hi"] in content

    parsed_docx = DocxDocument(io.BytesIO(docx_bytes))
    header_text = "\n".join(p.text for sec in parsed_docx.sections for p in sec.header.paragraphs)
    body_text = "\n".join(p.text for p in parsed_docx.paragraphs)
    assert DRAFT_MARK_EN in header_text
    assert DRAFT_MARKS["hi"] in header_text
    assert DRAFT_MARK_EN in body_text
    assert DRAFT_MARKS["hi"] in body_text


def test_section_readback_bilingual_mark_and_repeat_reply(clear_api_keys: None) -> None:
    answers = WizardAnswers(category="other", what="General dispute description.")
    draft = fill_draft(
        pack_id="other",
        answers=answers,
        lang="te",
        citations=[
            CitationMetadata(
                doc="synth.pdf",
                section="Sec 1",
                page=1,
                excerpt="synthetic quote",
                jurisdiction="central",
            )
        ],
    )
    rb = translate_draft_for_readback(draft, target_lang="te")
    first_sec = rb["sections"][0]  # type: ignore[index]
    assert first_sec["is_draft_mark"] is True
    assert DRAFT_MARKS["te"] in first_sec["speakable_chunks"]
    assert DRAFT_MARK_EN in first_sec["speakable_chunks"]
    assert rb["english_citations_gloss"]
    assert parse_read_again_reply("yes", "en") == "confirm"
    assert parse_read_again_reply("no", "en") == "retry"


def test_demo_persistence_roundtrip(tmp_path: Path) -> None:
    res = PipelineResult(
        case_id="case_demo",
        status="guided",
        coverage="guided",
        category="other",
        reason="No verified law loaded",
    )
    saved_path = save_demo_result("general", res, findings=[], demo_dir=tmp_path)
    assert saved_path.is_file()
    loaded = load_saved_demo_result("general", demo_dir=tmp_path)
    assert loaded is not None
    assert loaded["demo_name"] == "general"
    assert "saved_at" in loaded


def test_eval_runs_zero_llm_calls_and_suggests_threshold(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _forbid_llm(*args: object, **kwargs: object) -> object:
        raise AssertionError("eval/run_eval.py must make ZERO LLM calls")

    monkeypatch.setattr(llm_mod, "call_llm", _forbid_llm)

    def _eval_embedder(texts: list[str]) -> np.ndarray:
        vecs = []
        for t in texts:
            low = t.lower()
            v = [1.0 if ("deposit" in low or "security" in low) else 0.05, 0.2, 0.1, 0.05]
            arr = np.asarray(v, dtype=np.float32)
            arr = arr / np.linalg.norm(arr)
            vecs.append(arr.tolist())
        return np.asarray(vecs, dtype=np.float32)

    packs_dir = tmp_path / "packs"
    laws_dir = tmp_path / "laws"
    cache_dir = tmp_path / "cache"
    (packs_dir / "tenancy").mkdir(parents=True)
    laws_dir.mkdir(parents=True)
    (packs_dir / "tenancy" / "pack.json").write_text(
        json.dumps(
            {
                "label": "Tenancy",
                "checklist": ["security_deposit", "other"],
                "topic_keywords": {"security_deposit": ["deposit"]},
                "uses_state_law": False,
                "coverage_level": "law-backed",
                "coverage_note": "Synthetic",
                "documents": [
                    {
                        "file": "synth.pdf",
                        "doc_name": "Synth",
                        "jurisdiction": "central",
                        "source_url": "",
                        "last_verified": "",
                        "applicability_note": "",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    write_synthetic_pdf(
        laws_dir / "synth.pdf",
        [["Section 1. Deposit", "Security deposit refund terms apply here."]],
    )
    idx = build_or_load_index(
        "tenancy",
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        embedder=_eval_embedder,
    )

    testset_path = tmp_path / "testset.jsonl"
    testset_path.write_text(
        "\n".join(
            [
                json.dumps({"pack_id": "tenancy", "label": "match", "state": "Other", "query": "security deposit"}),
                json.dumps({"pack_id": "tenancy", "label": "unrelated", "state": "Other", "query": "chocolate recipe"}),
            ]
        ),
        encoding="utf-8",
    )
    report = evaluate_testset(
        testset_path=testset_path,
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        embedder=_eval_embedder,
        indexes={"tenancy": idx},
    )
    assert report["tenancy"]["status"] == "evaluated"
    assert report["tenancy"]["configured_threshold"] == PACK_THRESHOLDS["tenancy"]
    assert isinstance(report["tenancy"]["suggested_threshold"], float)


def test_new_pack_folder_discovered_without_code_change(tmp_path: Path) -> None:
    packs_dir = tmp_path / "packs"
    laws_dir = tmp_path / "laws"
    laws_dir.mkdir()
    (packs_dir / "custom_tax").mkdir(parents=True)
    (packs_dir / "custom_tax" / "pack.json").write_text(
        json.dumps(
            {
                "label": "Custom Pack",
                "checklist": ["topic_a", "other"],
                "topic_keywords": {"topic_a": ["keyword_a"]},
                "uses_state_law": False,
                "coverage_level": "guided",
                "coverage_note": "Guided custom pack",
                "documents": [],
            }
        ),
        encoding="utf-8",
    )
    discovered = load_all_packs(packs_dir=packs_dir, laws_dir=laws_dir)
    assert "custom_tax" in discovered
    assert discovered["custom_tax"].coverage_level == "guided"
    # Verify real packs directory still loads cleanly
    real_packs = load_all_packs(packs_dir=PACKS_DIR)
    assert len(real_packs) >= 11
