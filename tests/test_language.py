"""Tests for language registry, detection, normalization, glossary, and speakable chunks."""

from __future__ import annotations

import pytest

from language.detect import detect_lang
from language.glossary import lookup_term
from language.langs import LANGUAGES, get_language, list_languages, validate_language
from language.normalize import normalize_text
from language.speakable import to_speakable
from language.translate import translate


def test_registry_has_13_indian_languages() -> None:
    expected = {"en", "hi", "te", "ta", "kn", "ml", "mr", "gu", "bn", "pa", "or", "as", "ur"}
    assert set(LANGUAGES.keys()) == expected
    assert len(list_languages()) == 13
    for code, spec in LANGUAGES.items():
        assert spec["code"] == code
        assert spec["voice_locale"].endswith("-IN")
        assert isinstance(spec["stt"], bool)
        assert isinstance(spec["tts"], bool)


@pytest.mark.parametrize("bad_locale", ["fr", "fr-FR", "es-ES", "en-US", "ja-JP", "", "xx"])
def test_non_indian_locale_raises(bad_locale: str) -> None:
    with pytest.raises(ValueError, match="Language not supported"):
        validate_language(bad_locale)
    with pytest.raises(ValueError, match="Language not supported"):
        get_language(bad_locale)


def test_script_detection() -> None:
    assert detect_lang("My landlord kept my deposit.") == "en"
    assert detect_lang("मेरे मकान मालिक ने जमा राशि वापस नहीं की।") == "hi"
    assert detect_lang("నా ఇంటి యజమాని డిపాజిట్ తిరిగి ఇవ్వలేదు.") == "te"
    assert detect_lang("என் வீட்டு உரிமையாளர் பணத்தை திருப்பித் தரவில்லை.") == "ta"
    assert detect_lang("ಮನೆ ಮಾಲೀಕರು ಹಣವನ್ನು ವಾಪಸು ನೀಡಿಲ್ಲ.") == "kn"
    assert detect_lang("എന്റെ വീട്ടുടമസ്ഥൻ പണം തിരികെ തന്നില്ല.") == "ml"
    assert detect_lang("મારા મકાનમાલિકે ડિપોઝિટ પાછી આપી નથી.") == "gu"
    assert detect_lang("আমার বাড়িওয়ালা জমা টাকা ফেরত দেননি।") == "bn"
    assert detect_lang("ਮੇਰੇ ਮਕਾਨ ਮਾਲਕ ਨੇ ਪੈਸੇ ਵਾਪਸ ਨਹੀਂ ਕੀਤੇ।") == "pa"
    assert detect_lang("ମୋ ଘର ମାଲିକ ଜମା ଟଙ୍କା ଫେରସ୍ତ ଦେଇନାହାନ୍ତି।") == "or"
    assert detect_lang("میرا مکان مالک سیکیورٹی ڈپازٹ واپس نہیں کر رہا۔") == "ur"


def test_normalize_and_speakable() -> None:
    raw = "  Hello\u200b   world!   How are you?  I am fine.  Please help. "
    cleaned = normalize_text(raw)
    assert "\u200b" not in cleaned
    assert "  " not in cleaned

    chunks = to_speakable(cleaned, max_sentences=2)
    assert len(chunks) == 2
    assert chunks[0] == "Hello world! How are you?"
    assert chunks[1] == "I am fine. Please help."


def test_glossary_and_non_blocking_translate(clear_api_keys: None) -> None:
    assert lookup_term("landlord", "te") == "ఇంటి యజమాని"
    assert lookup_term("unknown_term_xyz", "hi") is None
    assert translate("Hello", "en", "en") == "Hello"
    assert translate("Hello", "en", "te") is None
