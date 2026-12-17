"""Curated everyday legal intake term map across Indian languages.

Only stores known, plain-language equivalents; never invents law or citations.
"""

from __future__ import annotations

from typing import Final

from language.langs import validate_language

GLOSSARY: Final[dict[str, dict[str, str]]] = {
    "landlord": {
        "en": "landlord",
        "hi": "मकान मालिक",
        "te": "ఇంటి యజమాని",
        "ta": "வீட்டு உரிமையாளர்",
        "kn": "ಮನೆ ಮಾಲೀಕರು",
        "ml": "വീട്ടുടമസ്ഥൻ",
        "mr": "घरमालक",
        "gu": "મકાનમાલિક",
        "bn": "বাড়িওয়ালা",
        "pa": "ਮਕਾਨ ਮਾਲਕ",
        "or": "ଘର ମାଲିକ",
        "as": "ঘৰৰ মালিক",
        "ur": "مکان مالک",
    },
    "tenant": {
        "en": "tenant",
        "hi": "किरायेदार",
        "te": "అద్దెదారు",
        "ta": "வாடகைதாரர்",
        "kn": "ಬಾಡಿಗೆದಾರರು",
        "ml": "വാടകക്കാരൻ",
        "mr": "भाडेकरू",
        "gu": "ભાડૂત",
        "bn": "ভাড়াটে",
        "pa": "ਕਿਰਾਏਦਾਰ",
        "or": "ଭଡ଼ାଟିଆ",
        "as": "ভাড়াতীয়া",
        "ur": "کرایہ دار",
    },
    "security deposit": {
        "en": "security deposit",
        "hi": "सुरक्षा जमा राशि",
        "te": "సెక్యూరిటీ డిపాజిట్",
        "ta": "பாதுகாப்பு வைப்புத்தொகை",
        "kn": "ಭದ್ರತಾ ಠೇವಣಿ",
        "ml": "സെക്യൂരിറ്റി ഡെപ്പോസിറ്റ്",
        "mr": "सुरक्षा अनामत रक्कम",
        "gu": "સિક્યોરિટી ડિપોઝિટ",
        "bn": "সিকিউরিটি ডিপোজিট",
        "pa": "ਸੁਰੱਖਿਆ ਜਮ੍ਹਾਂ ਰਾਸ਼ੀ",
        "or": "ସୁରକ୍ଷା ଜମା",
        "as": "নিৰাপত্তা জমা",
        "ur": "سیکیورٹی ڈپازٹ",
    },
    "complaint": {
        "en": "complaint",
        "hi": "शिकायत",
        "te": "ఫిర్యాదు",
        "ta": "புகார்",
        "kn": "ದೂರು",
        "ml": "പരാതി",
        "mr": "तक्रार",
        "gu": "ફરિયાદ",
        "bn": "অভিযোগ",
        "pa": "ਸ਼ਿਕਾਇਤ",
        "or": "ଅଭିଯୋଗ",
        "as": "অভিযোগ",
        "ur": "شکایت",
    },
    "receipt": {
        "en": "receipt",
        "hi": "रसीद",
        "te": "రసీదు",
        "ta": "ரசீது",
        "kn": "ರಸೀದಿ",
        "ml": "രസീത്",
        "mr": "पावती",
        "gu": "રસીદ",
        "bn": "রসিদ",
        "pa": "ਰਸੀਦ",
        "or": "ରସିଦ",
        "as": "ৰচিদ",
        "ur": "رسید",
    },
    "agreement": {
        "en": "agreement",
        "hi": "समझौता / अनुबंध",
        "te": "ఒప్పందం",
        "ta": "ஒப்பந்தம்",
        "kn": "ಒಪ್ಪಂದ",
        "ml": "കരാർ",
        "mr": "करार",
        "gu": "કરાર",
        "bn": "চুক্তি",
        "pa": "ਇਕਰਾਰਨਾਮਾ",
        "or": "ଚୁକ୍ତିନାମା",
        "as": "চুক্তি",
        "ur": "معاہدہ",
    },
    "legal aid": {
        "en": "legal aid",
        "hi": "निःशुल्क विधिक सहायता",
        "te": "ఉచిత న్యాయ సహాయం",
        "ta": "இலவச சட்ட உதவி",
        "kn": "ಉಚಿತ ಕಾನೂನು ನೆರವು",
        "ml": "സൗജന്യ നിയമ സഹായം",
        "mr": "मोफत कायदेशीर मदत",
        "gu": "મફત કાનૂਨੀ સહાય",
        "bn": "বিনামূল্যে আইনি সহায়তা",
        "pa": "ਮੁਫ਼ਤ ਕਾਨੂੰਨੀ ਸਹਾਇਤਾ",
        "or": "ମାଗଣା ଆଇନ ସହାୟତା",
        "as": "বিনামূলীয়া আইনী সাহায্য",
        "ur": "مفت قانونی مدد",
    },
}


def lookup_term(term: str, target_lang: str) -> str | None:
    """Return known localized term for an English legal-intake term, or None."""
    lang = validate_language(target_lang)
    entry = GLOSSARY.get(term.strip().lower())
    if not entry:
        return None
    return entry.get(lang)
