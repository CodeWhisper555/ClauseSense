"""Translate filled drafts section-by-section for TTS readback while keeping English citation gloss."""

from __future__ import annotations

from typing import Final, Literal

from documents.fill import format_bilingual_draft_mark, get_draft_mark
from language.langs import validate_language
from language.speakable import to_speakable
from language.translate import translate
from schemas import Draft
from voice.readback import parse_confirmation

READ_AGAIN_PROMPTS: Final[dict[str, str]] = {
    "en": "Shall I read the draft again?",
    "hi": "क्या मैं मसौदा फिर से पढ़कर सुनाऊं?",
    "te": "నేను ముసాయిదాను మళ్లీ చదవాలా?",
    "ta": "வரைவை மீண்டும் படிக்கட்டுமா?",
    "kn": "ನಾನು ಕರಡನ್ನು ಮತ್ತೆ ಓದಲೇ?",
    "ml": "ഞാൻ കരട് വീണ്ടും വായിക്കട്ടെ?",
    "mr": "मी मसुदा पुन्हा वाचून दाखवू का?",
    "gu": "શું હું મુસદ્દો ફરીથી વાંચું?",
    "bn": "আমি কি খসড়াটি আবার পড়ে শোনাব?",
    "pa": "ਕੀ ਮੈਂ ਖਰੜਾ ਦੁਬਾਰਾ ਪੜ੍ਹ ਕੇ ਸੁਣਾਵਾਂ?",
    "or": "ମୁଁ ଖସଡ଼ାଟି ପୁଣି ପଢ଼ିବି କି?",
    "as": "মই খচৰাটো আকৌ পঢ়ি শুনাম নেকি?",
    "ur": "کیا میں مسودہ دوبارہ پڑھ کر سناؤں؟",
}


def _split_draft_sections(body: str) -> list[tuple[str, str]]:
    blocks = [b.strip() for b in body.split("\n\n") if b.strip()]
    sections: list[tuple[str, str]] = []
    for idx, block in enumerate(blocks, start=1):
        lines = block.splitlines()
        heading = lines[0].lstrip("#* ").strip() if lines else f"Section {idx}"
        sections.append((heading[:60], block))
    return sections


def translate_draft_for_readback(
    draft: Draft,
    target_lang: str = "en",
) -> dict[str, object]:
    """Build section-by-section readback payload with bilingual DRAFT mark and English citation gloss."""
    code = validate_language(target_lang)
    local_mark, en_mark = get_draft_mark(code)

    english_citations_gloss = [
        f"{c.source_id}, {c.section or 'Section'} (p.{c.page or '?'}): {c.quote}"
        for c in draft.citations
    ]

    readback_sections: list[dict[str, object]] = [
        {
            "title": "DRAFT Notice",
            "text": format_bilingual_draft_mark(code),
            "speakable_chunks": [local_mark, en_mark] if local_mark != en_mark else [en_mark],
            "is_draft_mark": True,
        }
    ]

    for title, sec_text in _split_draft_sections(draft.body):
        # Skip duplicating the raw DRAFT mark block if already in section 0
        if en_mark in sec_text and len(sec_text) <= len(format_bilingual_draft_mark(code)) + 10:
            continue
        translated_sec = (
            translate(sec_text, "en", code)
            if code != "en"
            else sec_text
        )
        final_sec_text = translated_sec or sec_text
        readback_sections.append(
            {
                "title": title,
                "text": final_sec_text,
                "speakable_chunks": to_speakable(final_sec_text),
                "is_draft_mark": False,
            }
        )

    return {
        "lang": code,
        "bilingual_draft_mark": format_bilingual_draft_mark(code),
        "sections": readback_sections,
        "english_citations_gloss": english_citations_gloss,
        "repeat_prompt": READ_AGAIN_PROMPTS.get(code, READ_AGAIN_PROMPTS["en"]),
    }


def parse_read_again_reply(reply_text: str, lang: str = "en") -> Literal["confirm", "retry", "unknown"]:
    """Interpret spoken or typed yes/no reply to 'Shall I read the draft again?'."""
    return parse_confirmation(reply_text, lang=lang)
