"""Readback confirmation flow ('I heard: ... Is that right?') across 13 languages."""

from __future__ import annotations

from typing import Final, Literal

from language.langs import validate_language
from language.normalize import normalize_text

READBACK_TEMPLATES: Final[dict[str, str]] = {
    "en": 'I heard: "{text}". Is that right?',
    "hi": 'मैंने सुना: "{text}"। क्या यह सही है?',
    "te": 'నేను విన్నది: "{text}". ఇది సరైనదేనా?',
    "ta": 'நான் கேட்டது: "{text}". இது சரியா?',
    "kn": 'ನಾನು ಕೇಳಿಸಿಕೊಂಡಿದ್ದು: "{text}". ಇದು ಸರಿಯೇ?',
    "ml": 'ഞാൻ കേട്ടത്: "{text}". ഇത് ശരിയാണോ?',
    "mr": 'मी ऐकले: "{text}". हे बरोबर आहे का?',
    "gu": 'મેં સાંભળ્યું: "{text}". શું આ સાચું છે?',
    "bn": 'আমি শুনেছি: "{text}"। এটা কি ঠিক?',
    "pa": 'ਮੈਂ ਸੁਣਿਆ: "{text}"। ਕੀ ਇਹ ਸਹੀ ਹੈ?',
    "or": 'ମୁଁ ଶୁଣିଲି: "{text}"। ଏହା ଠିକ୍ କି?',
    "as": 'মই শুনিলোঁ: "{text}"। এইটো ঠিক নেকি?',
    "ur": 'میں نے سنا: "{text}"۔ کیا یہ صحیح ہے؟',
}

_CONFIRM_WORDS: Final[tuple[str, ...]] = (
    "yes",
    "yeah",
    "yep",
    "correct",
    "right",
    "ok",
    "okay",
    "confirm",
    "हाँ",
    "हां",
    "सही",
    "ठीक है",
    "అవును",
    "సరి",
    "ஆம்",
    "சரி",
    "ಹೌದು",
    "ಸರಿ",
    "അതെ",
    "ശരി",
    "होय",
    "बरोबर",
    "હા",
    "સાચું",
    "হ্যাঁ",
    "ঠিক",
    "ਹਾਂ",
    "ਸਹੀ",
    "ହଁ",
    "ଠିକ୍",
    "হয়",
    "ঠিক আছে",
    "جی ہاں",
    "صحیح",
)

_RETRY_WORDS: Final[tuple[str, ...]] = (
    "no",
    "nope",
    "wrong",
    "incorrect",
    "retry",
    "change",
    "edit",
    "नहीं",
    "गलत",
    "कादु",
    "కాదు",
    "తప్పు",
    "இல்லை",
    "தவறு",
    "ಇಲ್ಲ",
    "ತಪ್ಪು",
    "അല്ല",
    "തെറ്റ്",
    "नाही",
    "चूक",
    "ના",
    "ખોટું",
    "না",
    "ভুল",
    "ਨਹੀਂ",
    "ਗਲਤ",
    "ନା",
    "ଭୁଲ୍",
    "নহয়",
    "نہیں",
    "غلط",
)


def format_readback(text: str, lang: str = "en") -> str:
    """Format the localized 'I heard: ... Is that right?' confirmation prompt."""
    code = validate_language(lang)
    cleaned = normalize_text(text)
    template = READBACK_TEMPLATES.get(code, READBACK_TEMPLATES["en"])
    return template.format(text=cleaned)


def parse_confirmation(
    response_text: str,
    lang: str = "en",
) -> Literal["confirm", "retry", "unknown"]:
    """Interpret spoken or typed confirmation response as confirm, retry, or unknown."""
    validate_language(lang)
    cleaned = normalize_text(response_text).lower()
    if not cleaned:
        return "unknown"
    tokens = set(cleaned.replace(".", "").replace(",", "").split())
    for word in _RETRY_WORDS:
        if word in tokens or cleaned == word:
            return "retry"
    for word in _CONFIRM_WORDS:
        if word in tokens or cleaned == word:
            return "confirm"
    return "unknown"
