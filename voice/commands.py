"""Localized voice command parser mapping spoken phrases to wizard actions."""

from __future__ import annotations

from typing import Final

from language.langs import validate_language
from language.normalize import normalize_text

COMMAND_PHRASES: Final[dict[str, tuple[str, ...]]] = {
    "stop_listening": (
        "stop listening",
        "stop mic",
        "mute",
        "सुनना बंद",
        "बंद करो",
        "వినడం ఆపండి",
        "கேட்பதை நிறுத்து",
        "ಕೇಳುವುದನ್ನು ನಿಲ್ಲಿಸಿ",
        "കേൾക്കുന്നത് നിർത്തുക",
        "ऐकणे थांबवा",
        "સાંભળવાનું બંધ",
        "শোনা বন্ধ",
        "ਸੁਣਨਾ ਬੰਦ",
        "ଶୁଣିବା ବନ୍ଦ",
        "শুনা বন্ধ",
        "سننا بند",
    ),
    "change_language": (
        "change language",
        "switch language",
        "भाषा बदलें",
        "भाषा बदलो",
        "భాష మార్చండి",
        "மொழியை மாற்று",
        "ಭಾಷೆ ಬದಲಾಯಿಸಿ",
        "ഭാഷ മാറ്റുക",
        "भाषा बदला",
        "ભાષા બદલો",
        "ভাষা পরিবর্তন",
        "ਭਾਸ਼ਾ ਬਦਲੋ",
        "ଭାଷା ବଦଳାନ୍ତୁ",
        "ভাষা সলনি",
        "زبان بدلیں",
    ),
    "read_answer": (
        "read answer",
        "read back",
        "read it",
        "जवाब पढ़ो",
        "उत्तर पढ़ो",
        "సమాధానం చదవండి",
        "பதிலை படி",
        "ಉತ್ತರ ಓದಿ",
        "ഉത്തരം വായിക്കുക",
        "उत्तर वाचा",
        "જવાબ વાંચો",
        "উত্তর পড়ো",
        "ਜਵਾਬ ਪੜ੍ਹੋ",
        "ଉତ୍ତର ପଢ଼ନ୍ତୁ",
        "উত্তৰ পঢ়ক",
        "جواب پڑھیں",
    ),
    "next": (
        "next",
        "continue",
        "आगे",
        "अगला",
        "తర్వాత",
        "அடுத்து",
        "ಮುಂದೆ",
        "അടുത്തത്",
        "पुढे",
        "આગળ",
        "পরবর্তী",
        "ਅੱਗੇ",
        "ପରବର୍ତ୍ତୀ",
        "পৰৱৰ্তী",
        "اگلا",
    ),
    "back": (
        "back",
        "previous",
        "पीछे",
        "पिछला",
        "వెనక్కి",
        "பின்னால்",
        "ಹಿಂದೆ",
        "പിന്നിലേക്ക്",
        "मागे",
        "પાછળ",
        "পিছনে",
        "ਪਿੱਛੇ",
        "ପଛକୁ",
        "পিছলৈ",
        "پیچھے",
    ),
    "repeat": (
        "repeat",
        "say again",
        "दोहराएं",
        "फिर से बोलो",
        "మళ్లీ చెప్పండి",
        "மீண்டும் சொல்",
        "ಮತ್ತೆ ಹೇಳಿ",
        "വീണ്ടും പറയുക",
        "पुन्हा सांगा",
        "ફરીથી બોલો",
        "আবার বলো",
        "ਦੁਬਾਰਾ ਬੋਲੋ",
        "ପୁଣି କୁହନ୍ତୁ",
        "আকৌ কওক",
        "دہرائیں",
    ),
    "submit": (
        "submit",
        "finish",
        "done",
        "जमा करें",
        "सबमिट",
        "సమర్పించండి",
        "சமர்ப்பி",
        "ಸಲ್ಲಿಸಿ",
        "സമർപ്പിക്കുക",
        "सबमिट करा",
        "સબમિટ કરો",
        "জমা দিন",
        "ਜਮ੍ਹਾਂ ਕਰੋ",
        "ଦାଖଲ କରନ୍ତୁ",
        "জমা দিয়ক",
        "جمع کریں",
    ),
}


def parse_command(transcript: str, lang: str = "en") -> str | None:
    """Map a localized spoken or typed command phrase to a canonical action name.

    Returns one of: 'next', 'back', 'repeat', 'submit', 'change_language',
    'stop_listening', 'read_answer', or None if the input is not a command.
    """
    validate_language(lang)
    cleaned = normalize_text(transcript).lower()
    if not cleaned:
        return None

    # Check multi-word phrases first, then single-word exact/contained tokens
    for action, phrases in COMMAND_PHRASES.items():
        for phrase in phrases:
            p = phrase.lower()
            if cleaned == p or (len(cleaned.split()) <= 4 and p in cleaned):
                return action
    return None
