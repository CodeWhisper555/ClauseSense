"""Conservative fact extraction from wizard answers without inventing values."""

from __future__ import annotations

import re

from language.normalize import normalize_text
from schemas import WizardAnswers

_AMOUNT_RE = re.compile(
    r"(?:₹|Rs\.?|INR)\s*[\d,]+(?:\.\d{1,2})?|\b\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?\b",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"\b(?:\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|\d{4}-\d{2}-\d{2}|"
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s*\d{2,4}|"
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})\b",
    re.IGNORECASE,
)
_NAME_RE = re.compile(
    r"\b(?:Mr\.?|Mrs\.?|Ms\.?|Shri|Smt\.?)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b"
)


def extract_wizard_answers(
    category: str,
    slot_answers: dict[str, str],
    free_text: str = "",
) -> WizardAnswers:
    """Populate WizardAnswers strictly from provided slot_answers and free_text.

    Never invents missing amounts, dates, or names.
    """
    cleaned_slots = {k: normalize_text(v) for k, v in slot_answers.items() if normalize_text(v)}
    combined = normalize_text(" ".join([free_text, *cleaned_slots.values()]))

    amount_val = cleaned_slots.get("amount", "")
    if not amount_val and combined:
        amt_match = _AMOUNT_RE.search(combined)
        if amt_match:
            amount_val = amt_match.group(0).strip()

    when_val = cleaned_slots.get("when", "")
    if not when_val and combined:
        date_match = _DATE_RE.search(combined)
        if date_match:
            when_val = date_match.group(0).strip()

    who_val = cleaned_slots.get("who", "")
    if not who_val and combined:
        name_match = _NAME_RE.search(combined)
        if name_match:
            who_val = name_match.group(0).strip()

    return WizardAnswers(
        category=category,
        who=who_val,
        what=cleaned_slots.get("what", ""),
        when=when_val,
        where=cleaned_slots.get("where", ""),
        amount=amount_val,
        evidence=cleaned_slots.get("evidence", ""),
        desired_outcome=cleaned_slots.get("desired_outcome", ""),
        raw_answers=cleaned_slots,
        completed=bool(cleaned_slots),
        confirmed=False,
    )
