"""Phase 9 Multilingual Language Detection, Mixed-Language Normalization & 25-Language Capability Registry."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

KANNADA_UNICODE_RE = re.compile(r"[\u0C80-\u0CFF]")
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")
TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")
MALAYALAM_RE = re.compile(r"[\u0D00-\u0D7F]")
BENGALI_RE = re.compile(r"[\u0980-\u09FF]")
GUJARATI_RE = re.compile(r"[\u0A80-\u0AFF]")
GURMUKHI_RE = re.compile(r"[\u0A00-\u0A7F]")
ODIA_RE = re.compile(r"[\u0B00-\u0B7F]")
ARABIC_URDU_RE = re.compile(r"[\u0600-\u06FF]")
OL_CHIKI_RE = re.compile(r"[\u1C50-\u1C7F]")
MEETEI_MAYEK_RE = re.compile(r"[\uABC0-\uABFF]")

KANGLISH_MARKERS = {
    "madodu", "madbeku", "madi", "madu", "hege", "yavaga", "yaavaga", "nanna",
    "namma", "nimma", "beku", "illa", "aagide", "agide", "kelsa", "kodu",
    "kodi", "tere", "tegeyiri", "hogbeku", "hogi", "nododu", "nodi",
    "aadaya", "aadaaya", "pramana", "patra", "khata", "sakala", "seva",
    "arji", "dina", "dinagalu", "vilamba", "duru", "maahiti", "mahiti",
    "elli", "yake", "yaake", "ge", "alli", "inda", "banni", "helu", "heli",
    "bandilla", "sallisabeku", "sallisi", "kelasa", "hagu",
}

HINGLISH_MARKERS = {
    "kaise", "kahan", "kab", "mera", "meri", "karna", "karein", "banaye",
    "chahiye", "nahi", "aaya", "din", "shikayat", "darj", "kijiye", "batao",
    "bataiye", "praman", "patra", "milta", "hai",
}

KANGLISH_PHRASE_PATTERNS = [
    re.compile(r"\b(?:apply|open|check|status|download|file|track)\s+(?:mad|maad)\w*", re.IGNORECASE),
    re.compile(r"\b(?:ge|alli|inda)\s+(?:apply|hog|band|sig)\w*", re.IGNORECASE),
    re.compile(r"\b(?:hege|yavaga|yaake|madodu|madbeku|madi|nanna|bandilla)\b", re.IGNORECASE),
]

GOV_ABBREVIATIONS = {
    "gsc": "sakala acknowledgment",
    "rti": "right to information act 2005",
    "sla": "sakala statutory deadline",
    "ipgrs": "janaspandana integrated public grievance redressal system",
    "bbmp": "bruhat bengaluru mahanagara palike municipal",
    "bwssb": "bengaluru water supply and sewerage board",
    "bescom": "bangalore electricity supply company",
    "ec": "encumbrance certificate kaveri",
    "rtc": "record of rights tenancy and crops bhoomi",
    "pio": "public information officer rti",
    "faa": "first appellate authority rti section 19",
}


def detect_language(text: str, user_pref: str = "auto") -> str:
    """
    Detect language code across Kannada, English, Kanglish (kn-latn), Hinglish (hi-latn),
    code-mixed Indic-English, and scheduled Indian scripts. Falls back cleanly to user_pref when ambiguous.
    """
    if not text or not text.strip():
        return user_pref if user_pref and user_pref != "auto" else "en"

    has_kn_script = bool(KANNADA_UNICODE_RE.search(text))
    latin_words = re.findall(r"[A-Za-z]+", text.lower())
    has_latin = len(latin_words) > 0

    kanglish_hits = sum(1 for w in latin_words if w in KANGLISH_MARKERS)
    hinglish_hits = sum(1 for w in latin_words if w in HINGLISH_MARKERS)
    phrase_hit = any(p.search(text) for p in KANGLISH_PHRASE_PATTERNS)

    if has_kn_script and has_latin:
        kn_chars = len(KANNADA_UNICODE_RE.findall(text))
        if kn_chars >= 6 and len(latin_words) <= 1:
            return "kn"
        return "mixed"
    if has_kn_script:
        return "kn"

    # Other Indian scripts (with explicit user_pref disambiguation for shared scripts like Devanagari/Perso-Arabic/Bengali)
    if DEVANAGARI_RE.search(text):
        if user_pref in ("mr", "ne", "sa", "kok", "mai", "doi", "brx", "sd"):
            return user_pref
        return "hi"
    if TAMIL_RE.search(text):
        return "ta"
    if TELUGU_RE.search(text):
        return "te"
    if MALAYALAM_RE.search(text):
        return "ml"
    if BENGALI_RE.search(text):
        return "as" if user_pref == "as" else "bn"
    if GUJARATI_RE.search(text):
        return "gu"
    if GURMUKHI_RE.search(text):
        return "pa"
    if ODIA_RE.search(text):
        return "or"
    if ARABIC_URDU_RE.search(text):
        return "ks" if user_pref == "ks" else "ur"
    if OL_CHIKI_RE.search(text):
        return "sat"
    if MEETEI_MAYEK_RE.search(text):
        return "mni"

    if kanglish_hits >= 2 or (kanglish_hits >= 1 and phrase_hit):
        return "kn-latn"
    if hinglish_hits >= 2:
        return "hi-latn"

    # Ambiguous very short inputs (e.g. just "GSC12345" or "RTI") respect explicit user preference
    if user_pref and user_pref != "auto" and len(latin_words) <= 2 and all(w in GOV_ABBREVIATIONS or len(w) <= 3 for w in latin_words):
        return user_pref
    return "en"


def normalize_multilingual_query(text: str, user_pref: str = "auto") -> Tuple[str, str]:
    """Return (detected_language, normalized_text_with_english_hints) for RAG & routing."""
    lang = detect_language(text, user_pref=user_pref)
    hints: List[str] = []
    q_lower = (text or "").lower()

    mapping = {
        "ಆದಾಯ": "income certificate",
        "aadaya": "income certificate",
        "आय": "income certificate",
        "வருமான": "income certificate",
        "ఆదాయ": "income certificate",
        "آمدنی": "income certificate",
        "ಜಾತಿ": "caste certificate",
        "jati": "caste certificate",
        "जाति": "caste certificate",
        "ಖಾತಾ": "khata transfer",
        "ಸಕಾಲ": "sakala",
        "ಸೇವಾ ಸಿಂಧು": "seva sindhu",
        "ಜನಸ್ಪಂದನ": "janaspandana ipgrs",
        "ಲೋಕಾಯುಕ್ತ": "lokayukta",
        "ಮಾಹಿತಿ ಹಕ್ಕು": "rti",
        "ಆರ್‌ಟಿಐ": "rti",
        "ನಾಡಕಚೇರಿ": "nadakacheri",
        "ಭೂಮಿ": "bhoomi land records",
        "ಕಾವೇರಿ": "kaveri online",
        "ಆಧಾರ್": "uidai aadhaar",
        "ಪಾಸ್‌ಪೋರ್ಟ್": "passport seva",
        "ವಿಳಂಬ": "delay",
        "ಅರ್ಜಿ": "application",
        "ದೂರು": "grievance complaint",
        "ತೆರೆಯಿರಿ": "open website",
        "tere": "open website",
        "tegeyiri": "open website",
        "open madi": "open website",
        "madodu hege": "procedure",
        "madbeku": "apply",
        "check madi": "status deadline",
        "ಹೇಗೆ ಸಲ್ಲಿಸಬೇಕು": "file submit procedure",
        "kaise": "procedure",
        "shikayat": "grievance complaint",
    }
    for term, eng in mapping.items():
        if term in q_lower or term in (text or ""):
            hints.append(eng)

    tokens = set(re.findall(r"[a-z0-9]+", q_lower))
    for abbr, exp in GOV_ABBREVIATIONS.items():
        if abbr in tokens or (abbr == "gsc" and any(t.startswith("gsc") and len(t) > 3 and t[3:].isdigit() for t in tokens)):
            hints.append(exp)

    enriched = f"{text} {' '.join(dict.fromkeys(hints))}".strip() if hints else (text or "")
    return lang, enriched


# ==============================================================================
# PHASE 9 — CENTRALIZED 25-LANGUAGE CAPABILITY REGISTRY
# Status vocabulary:
#   "manually_verified" | "implemented" | "provider_dependent" | "experimental" | "unavailable"
# ==============================================================================

def _lang_entry(
    code: str,
    name: str,
    native_name: str,
    bcp47: str,
    scripts: List[str],
    direction: str,
    *,
    ui_status: str = "implemented",
    ai_status: str = "provider_dependent",
    translation_status: str = "provider_dependent",
    rag_status: str = "implemented",
    ml_status: str = "unavailable",
    pdf_font: str = "implemented",
    docx_font: str = "implemented",
    stt_status: str = "provider_dependent",
    tts_status: str = "provider_dependent",
    validation_status: str = "automated_key_parity_only",
    limitations: str = "Native-speaker linguistic review pending.",
) -> Dict[str, Any]:
    return {
        "code": code,
        "language_name": name,
        "native_name": native_name,
        "locale": bcp47,
        "supported_scripts": scripts,
        "text_direction": direction,
        "capabilities": {
            "ui_translation": ui_status,
            "ai_response": ai_status,
            "translation": translation_status,
            "rag_retrieval": rag_status,
            "ml_evaluation": ml_status,
            "pdf_font": pdf_font,
            "docx_font": docx_font,
            "speech_recognition": stt_status,
            "speech_synthesis": tts_status,
        },
        "validation_status": validation_status,
        "known_limitations": limitations,
    }


LANGUAGE_CAPABILITY_REGISTRY: List[Dict[str, Any]] = [
    _lang_entry("kn", "Kannada", "ಕನ್ನಡ", "kn-IN", ["Kannada", "Latin (Kanglish)"], "ltr",
                ui_status="manually_verified", ai_status="provider_dependent", rag_status="implemented",
                ml_status="implemented", pdf_font="implemented", docx_font="implemented",
                stt_status="provider_dependent", tts_status="provider_dependent",
                validation_status="primary_jurisdiction_reviewed",
                limitations="Web Speech STT/TTS quality depends on OS/Chrome installed Kannada voice pack."),
    _lang_entry("en", "English", "English", "en-IN", ["Latin"], "ltr",
                ui_status="manually_verified", ai_status="provider_dependent", rag_status="implemented",
                ml_status="implemented", pdf_font="implemented", docx_font="implemented",
                stt_status="provider_dependent", tts_status="provider_dependent",
                validation_status="primary_jurisdiction_reviewed",
                limitations="Live AI synthesis requires Gemini API connectivity; deterministic fallbacks work offline."),
    _lang_entry("hi", "Hindi", "हिन्दी", "hi-IN", ["Devanagari", "Latin (Hinglish)"], "ltr",
                ml_status="implemented", validation_status="tested_multilingual_benchmark",
                limitations="Legal terminology requires native-speaker review before public deployment."),
    _lang_entry("ta", "Tamil", "தமிழ்", "ta-IN", ["Tamil"], "ltr",
                ml_status="implemented", validation_status="tested_multilingual_benchmark",
                limitations="Native-speaker legal review pending; STT/TTS depends on browser/OS voice pack."),
    _lang_entry("te", "Telugu", "తెలుగు", "te-IN", ["Telugu"], "ltr",
                ml_status="implemented", validation_status="tested_multilingual_benchmark",
                limitations="Native-speaker legal review pending; STT/TTS depends on browser/OS voice pack."),
    _lang_entry("ur", "Urdu", "اردو", "ur-IN", ["Perso-Arabic (Nastaliq/Naskh)"], "rtl",
                ml_status="experimental", validation_status="rtl_layout_and_pdf_verified",
                limitations="RTL shaping verified via HarfBuzz/BiDi; native legal review & browser Urdu TTS voice availability vary."),
    _lang_entry("ml", "Malayalam", "മലയാളം", "ml-IN", ["Malayalam"], "ltr",
                ml_status="unavailable", limitations="ML classifier not benchmarked on Malayalam; native review pending."),
    _lang_entry("mr", "Marathi", "मराठी", "mr-IN", ["Devanagari"], "ltr",
                ml_status="unavailable", limitations="ML classifier not benchmarked on Marathi; shares Devanagari script with Hindi."),
    _lang_entry("bn", "Bengali", "বাংলা", "bn-IN", ["Bengali"], "ltr",
                ml_status="unavailable", limitations="ML classifier not benchmarked on Bengali; native review pending."),
    _lang_entry("gu", "Gujarati", "ગુજરાતી", "gu-IN", ["Gujarati"], "ltr",
                ml_status="unavailable", limitations="ML classifier not benchmarked on Gujarati; native review pending."),
    _lang_entry("pa", "Punjabi", "ਪੰਜਾਬੀ", "pa-IN", ["Gurmukhi"], "ltr",
                ml_status="unavailable", limitations="ML classifier not benchmarked on Punjabi; Gurmukhi script supported."),
    _lang_entry("or", "Odia", "ଓଡ଼ିଆ", "or-IN", ["Odia"], "ltr",
                ml_status="unavailable", limitations="Browser STT/TTS voices for Odia are rarely pre-installed on desktop OS."),
    _lang_entry("as", "Assamese", "অসমীয়া", "as-IN", ["Bengali-Assamese"], "ltr",
                stt_status="experimental", tts_status="unavailable",
                limitations="Browser native TTS generally unavailable for Assamese; text response always preserved."),
    _lang_entry("kok", "Konkani", "कोंकणी", "kok-IN", ["Devanagari", "Kannada"], "ltr",
                stt_status="experimental", tts_status="unavailable",
                limitations="Limited browser speech support; Devanagari UI bundle provided; native review pending."),
    _lang_entry("tcy", "Tulu", "ತುಳು", "tcy-IN", ["Kannada"], "ltr",
                ai_status="experimental", rag_status="experimental", stt_status="unavailable", tts_status="unavailable",
                limitations="Tulu rendered in Kannada script; browser STT/TTS unavailable; native-speaker review required."),
    _lang_entry("kfa", "Kodava", "ಕೊಡವ", "kfa-IN", ["Kannada"], "ltr",
                ai_status="experimental", rag_status="experimental", stt_status="unavailable", tts_status="unavailable",
                limitations="Kodava rendered in Kannada script; browser STT/TTS unavailable; native-speaker review required."),
    _lang_entry("ne", "Nepali", "नेपाली", "ne-NP", ["Devanagari"], "ltr",
                stt_status="provider_dependent", tts_status="experimental",
                limitations="ML classifier not benchmarked; native-speaker review pending."),
    _lang_entry("sa", "Sanskrit", "संस्कृतम्", "sa-IN", ["Devanagari"], "ltr",
                stt_status="unavailable", tts_status="unavailable",
                limitations="Browser STT/TTS unavailable; formal legal terminology requires scholarly review."),
    _lang_entry("sd", "Sindhi", "सिन्धी", "sd-IN", ["Devanagari", "Perso-Arabic"], "ltr",
                stt_status="unavailable", tts_status="unavailable",
                limitations="UI uses Devanagari (LTR); Perso-Arabic RTL script supported dynamically when entered in text."),
    _lang_entry("ks", "Kashmiri", "کٲشُر", "ks-IN", ["Perso-Arabic", "Devanagari"], "rtl",
                stt_status="unavailable", tts_status="unavailable", validation_status="rtl_layout_verified",
                limitations="UI uses Perso-Arabic (RTL); browser STT/TTS unavailable; native review pending."),
    _lang_entry("mai", "Maithili", "मैथिली", "mai-IN", ["Devanagari"], "ltr",
                stt_status="unavailable", tts_status="unavailable",
                limitations="Browser STT/TTS unavailable; native-speaker review pending."),
    _lang_entry("doi", "Dogri", "डोगरी", "doi-IN", ["Devanagari"], "ltr",
                stt_status="unavailable", tts_status="unavailable",
                limitations="Browser STT/TTS unavailable; native-speaker review pending."),
    _lang_entry("brx", "Bodo", "बर'", "brx-IN", ["Devanagari"], "ltr",
                stt_status="unavailable", tts_status="unavailable",
                limitations="Browser STT/TTS unavailable; native-speaker review pending."),
    _lang_entry("sat", "Santali", "ᱥᱟᱱᱛᱟᱲᱤ", "sat-IN", ["Ol Chiki"], "ltr",
                pdf_font="provider_dependent", stt_status="unavailable", tts_status="unavailable",
                limitations="PDF rendering requires Noto Sans Ol Chiki font installed on host OS; STT/TTS unavailable."),
    _lang_entry("mni", "Manipuri", "ꯃꯩꯇꯩꯂꯣꯟ", "mni-IN", ["Meitei Mayek", "Bengali"], "ltr",
                pdf_font="provider_dependent", stt_status="unavailable", tts_status="unavailable",
                limitations="PDF rendering requires Noto Sans Meitei Mayek font installed on host OS; STT/TTS unavailable."),
]


def get_language_capabilities(code: Optional[str] = None) -> Any:
    if code:
        c = code.strip().lower()
        for item in LANGUAGE_CAPABILITY_REGISTRY:
            if item["code"] == c:
                return item
        return None
    return LANGUAGE_CAPABILITY_REGISTRY
