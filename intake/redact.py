"""Pre-server PII redaction for phone, email, PAN, and Aadhaar across scripts."""

from __future__ import annotations

import re

# Aadhaar: 12 digits, optionally grouped 4-4-4 (Unicode \d covers Indic numerals too)
_AADHAAR_RE = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")

# Indian mobile / phone: optional +91 / 0 prefix + 10 digits (or 10 digits starting 6-9)
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?\s*91[\s-]?|0)?[6-9\u096C-\u096F\u0C6C-\u0C6F\u0BEC-\u0BEF]\d{9}(?!\d)"
)

# Email addresses
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")

# Indian PAN card: 5 letters + 4 digits + 1 letter
_PAN_RE = re.compile(r"\b[A-Za-z]{5}\d{4}[A-Za-z]\b")


def redact_pii(text: str) -> tuple[str, dict[str, int]]:
    """Mask Aadhaar, phone numbers, email addresses, and PAN before server calls.

    Returns (redacted_text, counts_by_type).
    """
    counts: dict[str, int] = {"aadhaar": 0, "phone": 0, "email": 0, "pan": 0}
    if not text:
        return "", counts

    def _sub_aadhaar(match: re.Match[str]) -> str:
        counts["aadhaar"] += 1
        return "[REDACTED_AADHAAR]"

    def _sub_phone(match: re.Match[str]) -> str:
        counts["phone"] += 1
        return "[REDACTED_PHONE]"

    def _sub_email(match: re.Match[str]) -> str:
        counts["email"] += 1
        return "[REDACTED_EMAIL]"

    def _sub_pan(match: re.Match[str]) -> str:
        counts["pan"] += 1
        return "[REDACTED_PAN]"

    result = _AADHAAR_RE.sub(_sub_aadhaar, text)
    result = _PHONE_RE.sub(_sub_phone, result)
    result = _EMAIL_RE.sub(_sub_email, result)
    result = _PAN_RE.sub(_sub_pan, result)
    return result, counts
