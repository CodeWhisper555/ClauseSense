"""Registry of the 13 supported Indian languages and locale validation."""

from __future__ import annotations

from typing import Final, TypedDict


class LanguageSpec(TypedDict):
    code: str
    name: str
    native_name: str
    script: str
    voice_locale: str
    stt: bool
    tts: bool
    preview_text: str


LANGUAGES: Final[dict[str, LanguageSpec]] = {
    "en": {
        "code": "en",
        "name": "English (India)",
        "native_name": "English",
        "script": "Latin",
        "voice_locale": "en-IN",
        "stt": True,
        "tts": True,
        "preview_text": "Namaste. Please describe your legal problem in your own words.",
    },
    "hi": {
        "code": "hi",
        "name": "Hindi",
        "native_name": "हिन्दी",
        "script": "Devanagari",
        "voice_locale": "hi-IN",
        "stt": True,
        "tts": True,
        "preview_text": "नमस्ते। कृपया अपनी समस्या अपने शब्दों में बताइए।",
    },
    "te": {
        "code": "te",
        "name": "Telugu",
        "native_name": "తెలుగు",
        "script": "Telugu",
        "voice_locale": "te-IN",
        "stt": True,
        "tts": True,
        "preview_text": "నమస్కారం. దయచేసి మీ సమస్యను మీ మాటల్లో చెప్పండి.",
    },
    "ta": {
        "code": "ta",
        "name": "Tamil",
        "native_name": "தமிழ்",
        "script": "Tamil",
        "voice_locale": "ta-IN",
        "stt": True,
        "tts": True,
        "preview_text": "வணக்கம். தயவுசெய்து உங்கள் பிரச்சனையை சொல்லுங்கள்.",
    },
    "kn": {
        "code": "kn",
        "name": "Kannada",
        "native_name": "ಕನ್ನಡ",
        "script": "Kannada",
        "voice_locale": "kn-IN",
        "stt": True,
        "tts": True,
        "preview_text": "ನಮಸ್ಕಾರ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು ವಿವರಿಸಿ.",
    },
    "ml": {
        "code": "ml",
        "name": "Malayalam",
        "native_name": "മലയാളം",
        "script": "Malayalam",
        "voice_locale": "ml-IN",
        "stt": True,
        "tts": True,
        "preview_text": "നമസ്കാരം. ദയവായി നിങ്ങളുടെ പ്രശ്നം പറയുക.",
    },
    "mr": {
        "code": "mr",
        "name": "Marathi",
        "native_name": "मराठी",
        "script": "Devanagari",
        "voice_locale": "mr-IN",
        "stt": True,
        "tts": True,
        "preview_text": "नमस्कार. कृपया तुमची समस्या तुमच्या शब्दांत सांगा.",
    },
    "gu": {
        "code": "gu",
        "name": "Gujarati",
        "native_name": "ગુજરાતી",
        "script": "Gujarati",
        "voice_locale": "gu-IN",
        "stt": True,
        "tts": True,
        "preview_text": "નમસ્તે. કૃપા કરીને તમારી સમસ્યા જણાવો.",
    },
    "bn": {
        "code": "bn",
        "name": "Bengali",
        "native_name": "বাংলা",
        "script": "Bengali",
        "voice_locale": "bn-IN",
        "stt": True,
        "tts": True,
        "preview_text": "নমস্কার। অনুগ্রহ করে আপনার সমস্যার কথা বলুন।",
    },
    "pa": {
        "code": "pa",
        "name": "Punjabi",
        "native_name": "ਪੰਜਾਬੀ",
        "script": "Gurmukhi",
        "voice_locale": "pa-IN",
        "stt": True,
        "tts": True,
        "preview_text": "ਸਤ ਸ੍ਰੀ ਅਕਾਲ। ਕਿਰਪਾ ਕਰਕੇ ਆਪਣੀ ਸਮੱਸਿਆ ਦੱਸੋ।",
    },
    "or": {
        "code": "or",
        "name": "Odia",
        "native_name": "ଓଡ଼ିଆ",
        "script": "Odia",
        "voice_locale": "or-IN",
        "stt": True,
        "tts": True,
        "preview_text": "ନମସ୍କାର। ଦୟାକରି ଆପଣଙ୍କ ସମସ୍ୟା କୁହନ୍ତୁ।",
    },
    "as": {
        "code": "as",
        "name": "Assamese",
        "native_name": "অসমীয়া",
        "script": "Bengali-Assamese",
        "voice_locale": "as-IN",
        "stt": True,
        "tts": True,
        "preview_text": "নমস্কাৰ। অনুগ্ৰহ কৰি আপোনাৰ সমস্যাটো কওক।",
    },
    "ur": {
        "code": "ur",
        "name": "Urdu",
        "native_name": "اردو",
        "script": "Perso-Arabic",
        "voice_locale": "ur-IN",
        "stt": True,
        "tts": True,
        "preview_text": "آداب۔ براہ کرم اپنا مسئلہ اپنے الفاظ میں بتائیں۔",
    },
}

_LOCALE_TO_CODE: Final[dict[str, str]] = {
    spec["voice_locale"].lower(): code for code, spec in LANGUAGES.items()
}


def validate_language(code_or_locale: str) -> str:
    """Validate an Indian language code or locale, returning the canonical 2-letter code.

    Raises ValueError('Language not supported') for non-Indian or unknown locales.
    """
    if not isinstance(code_or_locale, str):
        raise ValueError("Language not supported")
    cleaned = code_or_locale.strip().replace("_", "-").lower()
    if cleaned in LANGUAGES:
        return cleaned
    if cleaned in _LOCALE_TO_CODE:
        return _LOCALE_TO_CODE[cleaned]
    raise ValueError("Language not supported")


def get_language(code_or_locale: str) -> LanguageSpec:
    """Return LanguageSpec for a supported Indian language or raise ValueError."""
    code = validate_language(code_or_locale)
    return LANGUAGES[code]


def list_languages() -> list[LanguageSpec]:
    """Return all 13 supported language specifications in registry order."""
    return list(LANGUAGES.values())
