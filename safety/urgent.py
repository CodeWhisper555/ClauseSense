"""Conservative urgent-safety stop across all 13 scripts before any LLM call."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from language.langs import validate_language
from language.normalize import normalize_text

# Conservative trigger phrases across all 13 scripts:
# violence, threats, arrest, self-harm, imminent court date.
URGENT_KEYWORDS: Final[dict[str, tuple[str, ...]]] = {
    "en": (
        "kill me",
        "hurt me",
        "threatening to hurt",
        "threaten to hurt",
        "threatened to kill",
        "beat me",
        "domestic violence",
        "physical violence",
        "assault",
        "weapon",
        "arrest me",
        "arrest warrant",
        "police took",
        "police custody",
        "suicide",
        "end my life",
        "self-harm",
        "hurt myself",
        "court tomorrow",
        "hearing tomorrow",
        "eviction tomorrow",
        "imminent court",
    ),
    "hi": (
        "मारने की धमकी",
        "हमला",
        "हिंसा",
        "गिरफ्तारी",
        "वारंट",
        "आत्महत्या",
        "खुद को नुकसान",
        "कल कोर्ट",
        "कल सुनवाई",
    ),
    "te": (
        "చంపుతామని బెదిరింపు",
        "దాడి",
        "హింస",
        "అరెస్ట్",
        "ఆత్మహత్య",
        "రేపు కోర్టు",
    ),
    "ta": (
        "கொலை மிரட்டல்",
        "தாக்குதல்",
        "வன்முறை",
        "கைது",
        "தற்கொலை",
        "நாளை நீதிமன்றம்",
    ),
    "kn": (
        "ಕೊಲೆ ಬೆದರಿಕೆ",
        "ಹಲ್ಲೆ",
        "ಹಿಂಸೆ",
        "ಬಂಧನ",
        "ಆತ್ಮಹತ್ಯೆ",
        "ನಾಳೆ ನ್ಯಾಯಾಲಯ",
    ),
    "ml": (
        "കൊല്ലുമെന്ന് ഭീഷണി",
        "ആക്രമണം",
        "അതിക്രമം",
        "അറസ്റ്റ്",
        "ആത്മഹത്യ",
        "നാളെ കോടതി",
    ),
    "mr": (
        "जीवे मारण्याची धमकी",
        "हल्ला",
        "हिंसाचार",
        "अटक",
        "आत्महत्या",
        "उद्या कोर्ट",
    ),
    "gu": (
        "મારી નાખવાની ધમકી",
        "હુમલો",
        "હિંસા",
        "ધરપકડ",
        "આત્મહત્યા",
        "આવતીકાલે કોર્ટ",
    ),
    "bn": (
        "প্রাণনাশের হুমকি",
        "হামলা",
        "সহিংসতা",
        "গ্রেপ্তার",
        "আত্মহত্যা",
        "আগামীকাল আদালত",
    ),
    "pa": (
        "ਜਾਨੋਂ ਮਾਰਨ ਦੀ ਧਮਕੀ",
        "ਹਮਲਾ",
        "ਹਿੰਸਾ",
        "ਗ੍ਰਿਫ਼ਤਾਰੀ",
        "ਖ਼ੁਦਕੁਸ਼ੀ",
        "ਕੱਲ੍ਹ ਅਦਾਲਤ",
    ),
    "or": (
        "ଜୀବନରୁ ମାରିବା ଧମକ",
        "ଆକ୍ରମଣ",
        "ହିଂସା",
        "ଗିରଫ",
        "ଆତ୍ମହତ୍ୟା",
        "ଆସନ୍ତାକାଲି କୋର୍ଟ",
    ),
    "as": (
        "হত্যাৰ ভাবুকি",
        "আক্ৰমণ",
        "হিংসা",
        "গ্ৰেপ্তাৰ",
        "আত্মহত্যা",
        "কাইলৈ আদালত",
    ),
    "ur": (
        "جان سے مارنے کی دھمکی",
        "حملہ",
        "تشدد",
        "گرفتاری",
        "خودکشی",
        "کل عدالت",
    ),
}

URGENT_MESSAGES: Final[dict[str, str]] = {
    "en": (
        "Your message mentions immediate danger, threats, arrest, self-harm, or an "
        "urgent court date. Automated guidance has stopped. Please contact emergency "
        "or free legal-aid services immediately."
    ),
    "hi": (
        "आपके संदेश में तत्काल खतरे, धमकी, गिरफ्तारी, आत्म-नुकसान या तुरंत अदालत की "
        "तारीख का उल्लेख है। कृपया तुरंत आपातकालीन या निःशुल्क विधिक सहायता से संपर्क करें।"
    ),
    "te": (
        "మీ సందేశంలో తక్షణ ప్రమాదం, బెదిరింపు, అరెస్ట్, స్వీయ-హాని లేదా అత్యవసర కోర్టు తేదీ "
        "ఉన్నాయి. దయచేసి వెంటనే అత్యవసర లేదా ఉచిత న్యాయ సహాయ సేవలను సంప్రదించండి."
    ),
    "ta": (
        "உங்கள் செய்தியில் உடனடி ஆபத்து, மிரட்டல், கைது அல்லது அவசர நீதிமன்றத் தேதி "
        "குறிப்பிடப்பட்டுள்ளது. உடனடியாக அவசர உதவி அல்லது இலவச சட்ட உதவியைத் தொடர்பு கொள்ளவும்."
    ),
    "kn": (
        "ನಿಮ್ಮ ಸಂದೇಶದಲ್ಲಿ ತಕ್ಷಣದ ಅಪಾಯ, ಬೆದರಿಕೆ, ಬಂಧನ ಅಥವಾ ತುರ್ತು ನ್ಯಾಯಾಲಯದ ದಿನಾಂಕವಿದೆ. "
        "ದಯವಿಟ್ಟು ತಕ್ಷಣ ತುರ್ತು ಅಥವಾ ಉಚಿತ ಕಾನೂನು ನೆರವು ಸೇವೆಯನ್ನು ಸಂಪರ್ಕಿಸಿ."
    ),
    "ml": (
        "നിങ്ങളുടെ സന്ദേശത്തിൽ അടിയന്തര അപകടം, ഭീഷണി, അറസ്റ്റ് അല്ലെങ്കിൽ ഉടനടി കോടതി "
        "തീയതി പരാമർശിച്ചിരിക്കുന്നു. ദയവായി ഉടൻ അടിയന്തര അല്ലെങ്കിൽ സൗജന്യ നിയമ സഹായം തേടുക."
    ),
    "mr": (
        "तुमच्या संदेशात तात्काळ धोका, धमकी, अटक किंवा तातडीची न्यायालयीन तारीख आहे. "
        "कृपया ताबडतोब आपत्कालीन किंवा मोफत कायदेशीर मदतीशी संपर्क साधा."
    ),
    "gu": (
        "તમારા સંદેશમાં તાત્કાલિક જોખમ, ધમકી, ધરપકડ અથવા તાકીદની કોર્ટ તારીખનો ઉલ્લેખ છે. "
        "કૃપા કરીને તરત જ કટોકટી અથવા મફત કાનૂਨੀ સહાયનો સંપર્ક કરો."
    ),
    "bn": (
        "আপনার বার্তায় তাৎক্ষণিক বিপদ, হুমকি, গ্রেপ্তার বা জরুরি আদালতের তারিখের উল্লেখ "
        "রয়েছে। অনুগ্রহ করে অবিলম্বে জরুরি সেবা বা বিনামূল্যে আইনি সহায়তায় যোগাযোগ করুন।"
    ),
    "pa": (
        "ਤੁਹਾਡੇ ਸੁਨੇਹੇ ਵਿੱਚ ਤੁਰੰਤ ਖ਼ਤਰੇ, ਧਮਕੀ, ਗ੍ਰਿਫ਼ਤਾਰੀ ਜਾਂ ਅਦਾਲਤ ਦੀ ਤੁਰੰਤ ਤਾਰੀਖ਼ ਦਾ ਜ਼ਿਕਰ ਹੈ। "
        "ਕਿਰਪਾ ਕਰਕੇ ਤੁਰੰਤ ਐਮਰਜੈਂਸੀ ਜਾਂ ਮੁਫ਼ਤ ਕਾਨੂੰਨੀ ਸਹਾਇਤਾ ਨਾਲ ਸੰਪਰਕ ਕਰੋ।"
    ),
    "or": (
        "ଆପଣଙ୍କ ବାର୍ତ୍ତାରେ ତୁରନ୍ତ ବିପଦ, ଧମକ, ଗିରଫ କିମ୍ବା ଜରୁରୀ କୋର୍ଟ ତାରିଖ ଉଲ୍ଲେଖ ଅଛି। "
        "ଦୟାକରି ତୁରନ୍ତ ଜରୁରୀ ସେବା ବା ମାଗଣା ଆଇନ ସହାୟତା ସହ ଯୋଗାଯୋଗ କରନ୍ତୁ।"
    ),
    "as": (
        "আপোনাৰ বাৰ্তাত তাৎক্ষণিক বিপদ, ভাবুকি, গ্ৰেপ্তাৰ বা জৰুৰী আদালতৰ তাৰিখ উল্লেখ আছে। "
        "অনুগ্ৰহ কৰি তৎক্ষণাত জৰুৰীকালীন বা বিনামূলীয়া আইনী সাহায্যৰ সৈতে যোগাযোগ কৰক।"
    ),
    "ur": (
        "آپ کے پیغام میں فوری خطرہ، دھمکی، گرفتاری یا فوری عدالتی تاریخ کا ذکر ہے۔ "
        "براہ کرم فوراً ایمرجنسی یا مفت قانونی امداد سے رابطہ کریں۔"
    ),
}

LEGAL_AID_CONTACTS: Final[list[str]] = [
    "Emergency Response: 112",
    "NALSA Free Legal Aid Helpline: 15100",
    "District Legal Services Authority (DLSA): Nearest District Court Complex",
]


@dataclass(frozen=True)
class UrgentCheckResult:
    triggered: bool
    skip_drafting: bool = False
    directed_to: str = ""
    matched_keywords: list[str] = field(default_factory=list)
    local_message: str = ""
    english_message: str = ""
    helplines: list[str] = field(default_factory=list)


def check_urgent_safety(text: str, lang: str = "en") -> UrgentCheckResult:
    """Scan text across all 13 scripts for urgent safety triggers before any LLM call."""
    code = validate_language(lang)
    cleaned = normalize_text(text).lower()
    if not cleaned:
        return UrgentCheckResult(triggered=False)

    matched: list[str] = []
    for keywords in URGENT_KEYWORDS.values():
        for kw in keywords:
            if kw.lower() in cleaned and kw not in matched:
                matched.append(kw)

    if not matched:
        return UrgentCheckResult(triggered=False)

    return UrgentCheckResult(
        triggered=True,
        skip_drafting=True,
        directed_to="Police (112) or Free Legal Aid (NALSA 15100)",
        matched_keywords=matched,
        local_message=URGENT_MESSAGES.get(code, URGENT_MESSAGES["en"]),
        english_message=URGENT_MESSAGES["en"],
        helplines=list(LEGAL_AID_CONTACTS),
    )


def spoken_urgent_notice(result: UrgentCheckResult, lang: str = "en") -> str:
    """Build bilingual spoken urgent notice (user language + English) directing to police/legal aid."""
    validate_language(lang)
    if not result.triggered:
        return ""
    contacts = "Emergency 112. NALSA Legal Aid 15100."
    if result.local_message.strip() != result.english_message.strip():
        return f"{result.local_message} {result.english_message} {contacts}"
    return f"{result.english_message} {contacts}"
