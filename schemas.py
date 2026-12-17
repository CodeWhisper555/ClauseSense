"""Pydantic v2 data schemas for ClauseSense India."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:10]}"


class AudioRef(BaseModel):
    """Reference metadata for an in-memory audio clip (never written to disk)."""

    id: str = Field(default_factory=lambda: _new_id("aud"))
    mime_type: str = "audio/wav"
    duration_seconds: float | None = None
    lang: str = "en"
    in_memory_only: bool = True


class Transcript(BaseModel):
    """Transcribed or typed user utterance."""

    text: str
    lang: str = "en"
    provider: str = "text"
    confidence: float | None = None
    redacted: bool = False
    audio_ref: AudioRef | None = None


class VoiceTurn(BaseModel):
    """Single turn in the voice/text turn-taking conversation."""

    turn_index: int = 0
    role: Literal["assistant", "user"]
    text: str
    lang: str = "en"
    state: str = "idle"
    confirmed: bool = False
    transcript: Transcript | None = None
    created_at: str = Field(default_factory=_utc_now_iso)


class WizardAnswers(BaseModel):
    """Structured facts captured during the guided intake wizard."""

    category: str = "other"
    who: str = ""
    what: str = ""
    when: str = ""
    where: str = ""
    amount: str = ""
    evidence: str = ""
    desired_outcome: str = ""
    raw_answers: dict[str, str] = Field(default_factory=dict)
    completed: bool = False
    confirmed: bool = False


class Citation(BaseModel):
    """Source citation attached to a finding or draft (used in later phases)."""

    source_id: str
    title: str
    page: int | None = None
    section: str | None = None
    quote: str = ""


class Finding(BaseModel):
    """Legal or procedural finding item (populated in later phases)."""

    id: str = Field(default_factory=lambda: _new_id("fnd"))
    title: str
    summary: str
    severity: Literal["info", "warning", "urgent"] = "info"
    coverage: Literal["law-backed", "guided"] = "guided"
    citations: list[Citation] = Field(default_factory=list)


class Draft(BaseModel):
    """Actionable document draft (populated in later phases)."""

    title: str
    body: str
    lang: str = "en"
    coverage: Literal["law-backed", "guided"] = "guided"
    confirmed: bool = False
    citations: list[Citation] = Field(default_factory=list)


class Case(BaseModel):
    """Top-level intake case container held in session state."""

    case_id: str = Field(default_factory=lambda: _new_id("case"))
    language: str = "en"
    category: str = "other"
    complaint_text: str = ""
    redacted_text: str = ""
    coverage: Literal["law-backed", "guided"] = "guided"
    urgent_triggered: bool = False
    urgent_keywords: list[str] = Field(default_factory=list)
    wizard_answers: WizardAnswers = Field(default_factory=WizardAnswers)
    voice_turns: list[VoiceTurn] = Field(default_factory=list)
    documents: list[dict[str, Any]] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    drafts: list[Draft] = Field(default_factory=list)
    created_at: str = Field(default_factory=_utc_now_iso)


class PackDocument(BaseModel):
    """Reference to a statutory or regulatory PDF belonging to a category pack."""

    file: str
    doc_name: str
    jurisdiction: Literal["central", "AP"]
    source_url: str = ""
    last_verified: str = ""
    applicability_note: str = ""


class PackConfig(BaseModel):
    """Validated category pack configuration loaded from packs/<id>/pack.json."""

    pack_id: str = ""
    label: str
    checklist: list[str]
    topic_keywords: dict[str, list[str]] = Field(default_factory=dict)
    uses_state_law: bool = False
    coverage_level: Literal["law-backed", "guided"] = "guided"
    coverage_note: str = ""
    documents: list[PackDocument] = Field(default_factory=list)
    missing_documents: list[str] = Field(default_factory=list)


class LawChunk(BaseModel):
    """Section-aware 170-word law chunk stored in the per-pack retrieval index."""

    chunk_id: str
    doc: str
    doc_name: str = ""
    section: str
    page: int
    jurisdiction: Literal["central", "AP"]
    source_url: str = ""
    last_verified: str = ""
    applicability_note: str = ""
    text: str
    word_count: int = 0


class RetrievalHit(BaseModel):
    """Scored retrieval result returned from knowledge/retrieve.py."""

    chunk: LawChunk
    score: float


class RetrievalResult(BaseModel):
    """Outcome of threshold-gated retrieval (zero LLM calls in Phase 2)."""

    status: Literal["ok", "no_evidence", "blocked"]
    blocked: bool = False
    pack_id: str
    jurisdiction_mode: str = "central"
    hits: list[RetrievalHit] = Field(default_factory=list)
    reason: str = ""
    llm_calls: int = 0


class ProcedureStep(BaseModel):
    """Procedural guidance entry loaded strictly from packs/<id>/procedure.json."""

    step: str = "Not verified, ask legal aid"
    what_follows: str = "Not verified, ask legal aid"
    documents: list[str] = Field(default_factory=list)
    source: str = "Not verified, ask legal aid"
    last_verified: str = "Not verified, ask legal aid"


class LLMResponse(BaseModel):
    """Normalized response returned by answer/llm.py."""

    text: str
    model: str
    provider: str
    latency_ms: float = 0.0


class ClassificationResult(BaseModel):
    """Category suggestion awaiting explicit user confirmation."""

    model_config = ConfigDict(protected_namespaces=())

    suggested_category: str
    supported: bool = True
    confirmed: bool = False
    model_used: str = ""
    reason: str = ""


class CitationMetadata(BaseModel):
    """Verified citation backed strictly by retrieved LawChunk metadata."""

    doc: str
    doc_name: str = ""
    section: str
    page: int | None = None
    excerpt: str = ""
    jurisdiction: str = "central"
    source_url: str = ""
    last_verified: str = ""
    applicability_note: str = ""


class AnswerResult(BaseModel):
    """Threshold-gated and citation-verified plain-language explanation."""

    model_config = ConfigDict(protected_namespaces=())

    status: Literal["ok", "no_evidence", "guided"]
    coverage: Literal["law-backed", "guided"]
    summary: str = ""
    plain_english: str = ""
    translated_summary: str | None = None
    speakable_chunks: list[str] = Field(default_factory=list)
    citations: list[CitationMetadata] = Field(default_factory=list)
    model_used: str = ""
    verified: bool = False
    reason: str = ""
    llm_calls: int = 0


class ClauseFinding(BaseModel):
    """Contract-clause analysis entry matching the Phase 3/4 Finding schema."""

    model_config = ConfigDict(protected_namespaces=())

    clause_index: int
    clause_page: int | None = None
    clause_text: str = ""
    clause_type: str = "other"
    risk_level: Literal["low", "medium", "review", "high", "unknown"] = "unknown"
    explanation: str = ""
    rule_doc: str = ""
    rule_section: str = ""
    rule_excerpt: str = ""
    citation_gloss: str = ""
    suggested_question: str = ""
    source_url: str = ""
    last_verified: str = ""
    applicability_note: str = ""
    jurisdiction: str = ""
    model_used: str = ""
    status: Literal["ok", "no_evidence", "guided"] = "no_evidence"
    verified: bool = False


class AskTurn(BaseModel):
    """Single Q&A turn for follow-up ask history."""

    model_config = ConfigDict(protected_namespaces=())

    role: Literal["user", "assistant"]
    text: str
    citations: list[str] = Field(default_factory=list)
    model_used: str = ""


class PipelineResult(BaseModel):
    """End-to-end result returned by pipeline.run_case()."""

    case_id: str
    status: Literal[
        "ok",
        "no_evidence",
        "guided",
        "urgent_stopped",
        "awaiting_confirmation",
        "unsupported",
    ]
    coverage: Literal["law-backed", "guided"]
    category: str
    classification: ClassificationResult | None = None
    retrieval: RetrievalResult | None = None
    answer: AnswerResult | None = None
    citations: list[CitationMetadata] = Field(default_factory=list)
    procedure: dict[str, Any] = Field(default_factory=dict)
    urgent_message: str = ""
    reason: str = ""
