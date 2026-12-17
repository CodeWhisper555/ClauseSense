"""Phase 2 tests for packs, section chunking, index cache, jurisdiction retrieval, library, and procedure."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from config import CATEGORIES, PACKS_DIR
from knowledge.index import build_or_load_index, compute_pack_index_key
from knowledge.library import list_library_documents, list_pack_sections, search_library
from knowledge.packs import load_all_packs, load_pack, missing_document_notice
from knowledge.procedure import GAP_NOTICE, get_procedure_summary
from knowledge.retrieve import retrieve
from tests.fixtures.make_pdf import write_synthetic_pdf


def _keyword_embedder(texts: list[str]) -> np.ndarray:
    """Deterministic unit-norm 4D test embedder keyed on synthetic topic tokens."""
    vecs: list[list[float]] = []
    for txt in texts:
        low = txt.lower()
        v = [
            1.0 if ("deposit" in low or "alpha" in low) else 0.05,
            1.0 if ("ap_local" in low or "mandal" in low or "beta" in low) else 0.05,
            1.0 if ("repair" in low or "gamma" in low) else 0.05,
            0.1,
        ]
        arr = np.asarray(v, dtype=np.float32)
        arr = arr / np.linalg.norm(arr)
        vecs.append(arr.tolist())
    return np.asarray(vecs, dtype=np.float32)


def _setup_synthetic_pack_env(tmp_path: Path) -> tuple[Path, Path, Path]:
    packs_dir = tmp_path / "packs"
    laws_dir = tmp_path / "laws"
    cache_dir = tmp_path / "cache"
    (packs_dir / "tenancy").mkdir(parents=True)
    laws_dir.mkdir(parents=True)

    pack_payload = {
        "label": "Synthetic Tenancy Pack",
        "checklist": ["security_deposit", "maintenance", "other"],
        "topic_keywords": {
            "security_deposit": ["deposit", "alpha"],
            "maintenance": ["repair", "gamma"],
        },
        "uses_state_law": True,
        "coverage_level": "law-backed",
        "coverage_note": "Synthetic test pack only.",
        "documents": [
            {
                "file": "synth_central.pdf",
                "doc_name": "Synthetic Central Rules",
                "jurisdiction": "central",
                "source_url": "",
                "last_verified": "",
                "applicability_note": "Synthetic central fixture",
            },
            {
                "file": "synth_ap.pdf",
                "doc_name": "Synthetic AP Rules",
                "jurisdiction": "AP",
                "source_url": "",
                "last_verified": "",
                "applicability_note": "Synthetic AP fixture",
            },
        ],
    }
    (packs_dir / "tenancy" / "pack.json").write_text(
        json.dumps(pack_payload), encoding="utf-8"
    )
    (packs_dir / "tenancy" / "procedure.json").write_text("[]", encoding="utf-8")

    # Build synthetic PDFs with >170 words in Section 1 and distinct Section 2
    sec1_words = " ".join(f"alpha_word_{i}" for i in range(195))
    write_synthetic_pdf(
        laws_dir / "synth_central.pdf",
        [
            [
                "Section 1. Synthetic Deposit Rule",
                f"ALPHA_MARKER deposit return guideline {sec1_words}",
                "Section 2. Synthetic Maintenance Rule",
                "GAMMA_MARKER repair obligation wording stays strictly inside section two.",
            ]
        ],
    )
    write_synthetic_pdf(
        laws_dir / "synth_ap.pdf",
        [
            [
                "Section 10. Synthetic AP Mandal Provision",
                "AP_LOCAL mandal headquarters synthetic rule beta_token applies here.",
            ]
        ],
    )
    return packs_dir, laws_dir, cache_dir


def test_all_11_packs_load_and_guided_when_laws_empty(tmp_path: Path) -> None:
    empty_laws = tmp_path / "empty_laws"
    empty_laws.mkdir()

    packs = load_all_packs(packs_dir=PACKS_DIR, laws_dir=empty_laws)
    assert set(packs.keys()) == set(CATEGORIES.keys())
    for pack in packs.values():
        assert pack.coverage_level == "guided"
        for missing_file in pack.missing_documents:
            assert missing_document_notice(missing_file) == f"Document not added: {missing_file}"

    # Verify exact contract checklists & notes on repository packs
    tenancy = packs["tenancy"]
    assert tenancy.checklist == [
        "security_deposit",
        "rent_escalation",
        "lock_in",
        "eviction_notice",
        "maintenance",
        "penalty",
        "other",
    ]
    ap_doc = next(d for d in tenancy.documents if d.file == "ap_tenancy_2017.pdf")
    assert (
        ap_doc.applicability_note
        == "Commencement not verified; urban areas and mandal headquarters only"
    )

    contracts = packs["contracts"]
    assert contracts.checklist == [
        "payment",
        "termination",
        "liability",
        "indemnity",
        "penalty",
        "dispute_resolution",
        "restraint_of_trade",
        "other",
    ]

    banking = packs["banking"]
    assert banking.checklist == [
        "interest_rate",
        "fees_charges",
        "penal_charges",
        "repayment",
        "prepayment",
        "default_recovery",
        "key_facts_statement",
        "other",
    ]
    assert banking.coverage_note == "RBI rules here cover NBFC lenders only, not banks."
    assert [d.file for d in banking.documents] == ["rbi_nbfc_conduct.pdf"]

    other = packs["other"]
    assert other.coverage_level == "guided"
    assert other.documents == []


def test_index_key_stability_section_boundaries_and_cache(tmp_path: Path) -> None:
    packs_dir, laws_dir, cache_dir = _setup_synthetic_pack_env(tmp_path)

    key1 = compute_pack_index_key("tenancy", packs_dir=packs_dir, laws_dir=laws_dir)
    key2 = compute_pack_index_key("tenancy", packs_dir=packs_dir, laws_dir=laws_dir)
    assert key1 == key2

    idx1 = build_or_load_index(
        "tenancy",
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        embedder=_keyword_embedder,
    )
    assert idx1.from_cache is False
    assert len(idx1.chunks) >= 3

    # Chunk boundaries never cross sections, and each chunk <= 170 words
    for chunk in idx1.chunks:
        assert chunk.word_count <= 170
        if "Section 1." in chunk.section:
            assert "GAMMA_MARKER" not in chunk.text
        if "Section 2." in chunk.section:
            assert "ALPHA_MARKER" not in chunk.text

    idx2 = build_or_load_index(
        "tenancy",
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        embedder=_keyword_embedder,
    )
    assert idx2.from_cache is True
    assert len(idx2.chunks) == len(idx1.chunks)

    # Modifying PDF changes the hash key
    write_synthetic_pdf(laws_dir / "synth_ap.pdf", [["Section 10. Changed", "Updated body text"]])
    key3 = compute_pack_index_key("tenancy", packs_dir=packs_dir, laws_dir=laws_dir)
    assert key3 != key1


def test_jurisdiction_filtering_long_clause_and_threshold_gate(tmp_path: Path) -> None:
    packs_dir, laws_dir, cache_dir = _setup_synthetic_pack_env(tmp_path)

    # Gate 1: unset threshold blocks with no_evidence and zero LLM calls
    blocked = retrieve(
        "deposit refund",
        pack_id="tenancy",
        state="AP",
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        threshold=None,
        embedder=_keyword_embedder,
    )
    assert blocked.status == "no_evidence"
    assert blocked.blocked is True
    assert blocked.hits == []
    assert blocked.llm_calls == 0

    # Gate 2: below threshold returns no_evidence with zero LLM calls
    too_high = retrieve(
        "unrelated query",
        pack_id="tenancy",
        state="Other",
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        threshold=0.9999,
        embedder=_keyword_embedder,
    )
    assert too_high.status == "no_evidence"
    assert too_high.hits == []
    assert too_high.llm_calls == 0

    # Jurisdiction Other -> central only (must exclude AP chunks)
    other_res = retrieve(
        "ap_local mandal beta",
        pack_id="tenancy",
        state="Other",
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        threshold=0.1,
        embedder=_keyword_embedder,
    )
    assert other_res.status == "ok"
    assert other_res.jurisdiction_mode == "central"
    assert all(h.chunk.jurisdiction == "central" for h in other_res.hits)

    # Jurisdiction AP -> central + AP (AP chunk ranks #1 for AP query)
    ap_res = retrieve(
        "ap_local mandal beta",
        pack_id="tenancy",
        state="AP",
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        threshold=0.1,
        embedder=_keyword_embedder,
    )
    assert ap_res.status == "ok"
    assert ap_res.jurisdiction_mode == "AP"
    assert any(h.chunk.jurisdiction == "AP" for h in ap_res.hits)
    assert ap_res.hits[0].chunk.jurisdiction == "AP"

    # Long clause (>170 words) embeds in pieces and keeps best score
    long_query = ("filler " * 190) + "deposit alpha"
    long_res = retrieve(
        long_query,
        pack_id="tenancy",
        state="Other",
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        threshold=0.5,
        embedder=_keyword_embedder,
    )
    assert long_res.status == "ok"
    assert len(long_res.hits) <= 3
    assert long_res.llm_calls == 0


def test_library_and_procedure_no_llm_no_upload(tmp_path: Path) -> None:
    packs_dir, laws_dir, cache_dir = _setup_synthetic_pack_env(tmp_path)

    docs = list_library_documents("tenancy", packs_dir=packs_dir, laws_dir=laws_dir)
    assert len(docs) == 2
    assert all(d["exists"] is True for d in docs)

    sections = list_pack_sections(
        "tenancy",
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        embedder=_keyword_embedder,
    )
    assert len(sections) >= 3

    hits_ap = search_library(
        "tenancy",
        query="mandal",
        jurisdiction_filter="AP",
        packs_dir=packs_dir,
        laws_dir=laws_dir,
        cache_dir=cache_dir,
        embedder=_keyword_embedder,
    )
    assert len(hits_ap) == 1
    assert hits_ap[0].jurisdiction == "AP"

    proc = get_procedure_summary("tenancy", packs_dir=packs_dir)
    assert proc["has_verified_procedure"] is False
    assert proc["gap_notice"] == GAP_NOTICE
