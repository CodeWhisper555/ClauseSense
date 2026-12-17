"""Tests for PII redaction, segmentation, urgent stop, wizard, and coverage."""

from __future__ import annotations

import pytest

from config import CATEGORIES
from intake.extract import extract_wizard_answers
from intake.intake_router import route_text_input, route_voice_input
from intake.questions import get_questions_for_category
from intake.redact import redact_pii
from intake.segment import segment_pages
from intake.wizard import (
    confirm_current_readback,
    finalize_wizard_submission,
    init_wizard_state,
    submit_wizard_step,
)
from safety.coverage import get_category_coverage, missing_document_notice
from safety.urgent import check_urgent_safety


def test_categories_count_and_guided_flags() -> None:
    assert len(CATEGORIES) == 11
    for meta in CATEGORIES.values():
        assert "label" in meta
        assert isinstance(meta["guided"], bool)


def test_redact_pii_masks_phone_email_pan_aadhaar() -> None:
    raw = (
        "Call me on +91 9876543210 or email user.test@example.com. "
        "PAN ABCDE1234F and Aadhaar 1234 5678 9012."
    )
    redacted, counts = redact_pii(raw)
    assert "9876543210" not in redacted
    assert "user.test@example.com" not in redacted
    assert "ABCDE1234F" not in redacted
    assert "1234 5678 9012" not in redacted
    assert counts == {"aadhaar": 1, "phone": 1, "email": 1, "pan": 1}


def test_segment_clauses_and_short_fallback() -> None:
    sample = (
        "Clause 1: The landlord received the full security deposit of forty five thousand rupees.\n"
        "Clause 2: The tenant must give thirty days prior written notice before vacating the premises.\n"
        "Clause 3: Repairs caused by normal wear and tear shall not be deducted from the deposit."
    )
    res = segment_pages([(1, sample)])
    assert res.ok is True
    assert len(res.clauses) == 3
    assert all(c.page == 1 for c in res.clauses)

    # Fewer than 3 clauses -> 100-word chunking with notice
    unstructured = " ".join(["word"] * 120)
    chunked = segment_pages([(1, unstructured)])
    assert chunked.ok is True
    assert chunked.notice is not None
    assert "100-word chunks" in chunked.notice

    # Too short / unreadable
    bad = segment_pages([(1, "short")])
    assert bad.ok is False
    assert bad.error == "No readable text found"


def test_urgent_safety_triggers_english_and_local() -> None:
    res = check_urgent_safety("someone is threatening to hurt me tonight", lang="te")
    assert res.triggered is True
    assert "15100" in " ".join(res.helplines)
    assert res.english_message
    assert res.local_message != res.english_message

    res_hi = check_urgent_safety("मुझे मारने की धमकी मिल रही है", lang="hi")
    assert res_hi.triggered is True

    safe_res = check_urgent_safety("My landlord has not returned my deposit.", lang="en")
    assert safe_res.triggered is False


def test_wizard_end_to_end_text_flow_without_api_keys(clear_api_keys: None) -> None:
    state: dict[str, object] = {}
    init_wizard_state(state, category="tenancy")
    questions = get_questions_for_category("tenancy", "en")
    assert 1 <= len(questions) <= 5

    for idx in range(len(questions)):
        rb = submit_wizard_step(state, f"Answer number {idx + 1} for Mr. Demo", lang="en")
        assert rb["status"] == "readback"
        saved = confirm_current_readback(state, lang="en")
        assert saved["status"] in ("saved", "ready_to_submit")

    with pytest.raises(ValueError, match="Explicit confirmation"):
        finalize_wizard_submission(state, confirmed=False)

    final_answers = finalize_wizard_submission(state, confirmed=True)
    assert final_answers.completed is True
    assert final_answers.confirmed is True

    # Voice degrades cleanly to text when no key
    routed_voice = route_voice_input(b"fake-wav", lang="te", voice_enabled=True)
    assert routed_voice.ok is False
    assert routed_voice.mode == "text"
    assert routed_voice.notice is not None

    routed_txt = route_text_input("Deposit Rs. 45,000 not returned on 30-11-2026", lang="en")
    assert routed_txt.ok is True
    extracted = extract_wizard_answers("tenancy", {}, free_text=routed_txt.transcript.text)  # type: ignore[union-attr]
    assert extracted.amount == "Rs. 45,000"
    assert extracted.when == "30-11-2026"

    assert get_category_coverage("employment") == "guided"
    assert missing_document_notice("rent_act.pdf") == "Document not added: rent_act.pdf"
