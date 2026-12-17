"""Local draft template autofill with [PLACEHOLDER] preservation and bilingual DRAFT marks."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from answer.llm import BadRequestError, ProviderCaller, ServiceUnavailable, call_llm
from config import PACKS_DIR, get_api_key
from intake.redact import redact_pii
from knowledge.packs import load_pack
from language.langs import validate_language
from language.normalize import normalize_text
from safety.urgent import check_urgent_safety
from schemas import Citation, CitationMetadata, Draft, WizardAnswers

DRAFT_MARK_EN: Final[str] = (
    "DRAFT: review with a lawyer or your District Legal Services Authority"
)

DRAFT_MARKS: Final[dict[str, str]] = {
    "en": DRAFT_MARK_EN,
    "hi": "मसौदा (DRAFT): किसी वकील या अपने जिला विधिक सेवा प्राधिकरण से समीक्षा करवाएं",
    "te": "ముసాయిదా (DRAFT): న్యాయవాది లేదా మీ జిల్లా న్యాయ సేవా సంస్థతో సమీక్షించండి",
    "ta": "வரைவு (DRAFT): வழக்கறிஞர் அல்லது மாவட்ட சட்டப் பணிகள் ஆணையத்துடன் சரிபார்க்கவும்",
    "kn": "ಕರಡು (DRAFT): ವಕೀಲರು ಅಥವಾ ನಿಮ್ಮ ಜಿಲ್ಲಾ ಕಾನೂನು ಸೇವೆಗಳ ಪ್ರಾಧಿಕಾರದೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ",
    "ml": "കരട് (DRAFT): അഭിഭാഷകനുമായോ ജില്ലാ ലീഗൽ സർവീസസ് അതോറിറ്റിയുമായോ പരിശോധിക്കുക",
    "mr": "मसुदा (DRAFT): वकील किंवा जिल्हा विधिक सेवा प्राधिकरणाकडून तपासून घ्या",
    "gu": "મુસદ્દો (DRAFT): વકીલ અથવા જિલ્લા કાનૂની સેવા સત્તામંડળ સાથે તપાસો",
    "bn": "খসড়া (DRAFT): আইনজীবী বা জেলা আইনি সহায়তা কর্তৃপক্ষের সাথে যাচাই করুন",
    "pa": "ਖਰੜਾ (DRAFT): ਵਕੀਲ ਜਾਂ ਜ਼ਿਲ੍ਹਾ ਕਾਨੂੰਨੀ ਸੇਵਾਵਾਂ ਅਥਾਰਟੀ ਨਾਲ ਜਾਂਚ ਕਰੋ",
    "or": "ଖସଡ଼ା (DRAFT): ଓକିଲ କିମ୍ବା ଜିଲ୍ଲା ଆଇନ ସେବା ପ୍ରାଧିକରଣଙ୍କ ସହ ଯାଞ୍ଚ କରନ୍ତୁ",
    "as": "খচৰা (DRAFT): অধিবক্তা বা জিলা আইনী সেৱা প্ৰাধিকৰণৰ সৈতে পৰ্যালোচনা কৰক",
    "ur": "مسودہ (DRAFT): وکیل یا ضلعی لیگل سروسز اتھارٹی سے نظرثانی کروائیں",
}


class UrgentDraftBlocked(RuntimeError):
    """Raised when urgent safety triggers block document drafting."""


def get_draft_mark(lang: str = "en") -> tuple[str, str]:
    """Return (localized_draft_mark, english_draft_mark)."""
    code = validate_language(lang)
    return DRAFT_MARKS.get(code, DRAFT_MARK_EN), DRAFT_MARK_EN


def format_bilingual_draft_mark(lang: str = "en") -> str:
    """Return the DRAFT mark in both the user's language and English."""
    local_mark, en_mark = get_draft_mark(lang)
    if local_mark == en_mark:
        return en_mark
    return f"{local_mark}\n{en_mark}"


def _tidy_facts_with_llm(
    facts_text: str,
    provider_caller: ProviderCaller | None = None,
) -> str:
    """Optionally tidy the redacted facts paragraph via LLM; skip cleanly if no key."""
    if not facts_text.strip():
        return facts_text
    if provider_caller is None and not (get_api_key("gemini") or get_api_key("groq")):
        return facts_text
    system_prompt = (
        "You are a copy-editor. Clean grammar and clarity of the <DATA> paragraph ONLY. "
        "Do NOT invent any names, dates, amounts, statutes, sections, or outcomes. "
        "Return ONLY the cleaned plain-text paragraph."
    )
    user_prompt = f"<DATA type='facts'>\n{facts_text}\n</DATA>"
    try:
        resp = call_llm(system_prompt, user_prompt, provider_caller=provider_caller)
        cleaned = normalize_text(resp.text)
        return cleaned or facts_text
    except (ServiceUnavailable, BadRequestError):
        return facts_text


def fill_draft(
    pack_id: str,
    answers: WizardAnswers,
    lang: str = "en",
    complaint_text: str = "",
    sender_name: str = "",
    citations: list[CitationMetadata] | None = None,
    tidy_with_llm: bool = False,
    packs_dir: Path | None = None,
    laws_dir: Path | None = None,
    provider_caller: ProviderCaller | None = None,
) -> Draft:
    """Fill packs/<pack_id>/template.md locally from WizardAnswers.

    Missing values remain visible as [PLACEHOLDER] tokens and are never invented.
    """
    code = validate_language(lang)
    p_dir = packs_dir or PACKS_DIR
    pack = load_pack(pack_id, packs_dir=p_dir, laws_dir=laws_dir)

    template_path = p_dir / pack_id / "template.md"
    if not template_path.is_file():
        raise FileNotFoundError(f"Template not found: {template_path}")
    template_text = template_path.read_text(encoding="utf-8")

    raw_facts = normalize_text(answers.what or complaint_text)
    safe_facts, _ = redact_pii(raw_facts)
    urgent = check_urgent_safety(safe_facts, lang=code)
    if urgent.triggered:
        raise UrgentDraftBlocked(
            "Urgent safety stop triggered — drafting skipped; contact Police (112) or NALSA (15100)."
        )

    if tidy_with_llm and safe_facts:
        safe_facts = _tidy_facts_with_llm(safe_facts, provider_caller=provider_caller)

    def _fill_or_placeholder(val: str, placeholder: str) -> str:
        cleaned = normalize_text(redact_pii(val)[0]) if val else ""
        return cleaned if cleaned else placeholder

    facts_short = safe_facts[:80] + ("..." if len(safe_facts) > 80 else "")
    if not facts_short:
        facts_short = "[FACTS_SUMMARY_SHORT]"

    if citations:
        gloss_lines = [
            f"- {c.doc}, {c.section} (p.{c.page or '?'}, {c.jurisdiction}): {c.excerpt}"
            for c in citations
        ]
        citation_gloss = "\n".join(gloss_lines)
        schema_citations = [
            Citation(
                source_id=c.doc,
                title=c.doc_name or c.doc,
                page=c.page,
                section=c.section,
                quote=c.excerpt,
            )
            for c in citations
        ]
    else:
        citation_gloss = (
            "No verified law loaded — review statutory applicability with a lawyer or DLSA."
        )
        schema_citations = []

    replacements: dict[str, str] = {
        "[DRAFT_MARK]": format_bilingual_draft_mark(code),
        "[CATEGORY_LABEL]": pack.label,
        "[SENDER_NAME]": _fill_or_placeholder(sender_name, "[SENDER_NAME]"),
        "[RECIPIENT_NAME]": _fill_or_placeholder(answers.who, "[RECIPIENT_NAME]"),
        "[DATE]": _fill_or_placeholder(answers.when, "[DATE]"),
        "[PLACE]": _fill_or_placeholder(answers.where, "[PLACE]"),
        "[AMOUNT]": _fill_or_placeholder(answers.amount, "[AMOUNT]"),
        "[EVIDENCE_LIST]": _fill_or_placeholder(answers.evidence, "[EVIDENCE_LIST]"),
        "[DESIRED_OUTCOME]": _fill_or_placeholder(
            answers.desired_outcome, "[DESIRED_OUTCOME]"
        ),
        "[FACTS_PARAGRAPH]": safe_facts if safe_facts else "[FACTS_PARAGRAPH]",
        "[FACTS_SUMMARY_SHORT]": facts_short,
        "[CITATION_GLOSS]": citation_gloss,
    }

    filled = template_text
    for token, value in replacements.items():
        filled = filled.replace(token, value)

    title_prefix = "Complaint Draft" if pack_id == "criminal" else "Draft Notice"
    return Draft(
        title=f"{title_prefix} — {pack.label}",
        body=filled.strip(),
        lang=code,
        coverage=pack.coverage_level,
        confirmed=False,
        citations=schema_citations,
    )
