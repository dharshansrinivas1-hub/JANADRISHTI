"""Phase 6 Multilingual Governance Text Preprocessing & Complaint Taxonomy."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from app.ai.language import normalize_multilingual_query
from app.security import anonymize_citizen_text, sanitize_untrusted_text

COMPLAINT_TAXONOMY: List[str] = [
    "SERVICE_DELAY",
    "REPEATED_OFFICE_VISITS",
    "APPLICATION_STATUS_UNAVAILABLE",
    "UNEXPLAINED_REJECTION",
    "DOCUMENT_VERIFICATION_ISSUE",
    "TECHNICAL_PORTAL_ISSUE",
    "PROCEDURAL_COMPLEXITY",
    "COMMUNICATION_GAP",
    "SERVICE_ACCESSIBILITY",
    "MANUAL_PROCESS_DEPENDENCY",
    "PAYMENT_OR_FEE_ISSUE",
    "OTHER_ADMINISTRATIVE_ISSUE",
]

ROUTING_TO_TAXONOMY_MAP: Dict[str, str] = {
    "Service Delay / Sakala Appeal": "SERVICE_DELAY",
    "SLA_DELAY": "SERVICE_DELAY",
    "Service Delivery": "SERVICE_DELAY",
    "REPEATED_VISITS": "REPEATED_OFFICE_VISITS",
    "STATUS_UNAVAILABLE": "APPLICATION_STATUS_UNAVAILABLE",
    "UNEXPLAINED_REJECTION": "UNEXPLAINED_REJECTION",
    "DOCUMENT_DISPUTE": "DOCUMENT_VERIFICATION_ISSUE",
    "Procedural Deficiency / Non-Response": "PROCEDURAL_COMPLEXITY",
    "Janaspandana (iPGRS) Grievance": "COMMUNICATION_GAP",
    "Departmental Escalation": "SERVICE_DELAY",
    "Compensation Claim Request": "SERVICE_DELAY",
}

_KN_LATN_HINTS = (
    "nanna", "arji", "tilisi", "yavaga", "kottilla", "baki", "kacheri",
    "tahsildar", "pramanapatra", "vilamba", "dayavittu", "khata", "saakagu",
    "bari", "illa", "agilla", "barutte", "kelasa", "maadbeku", "hogi", "bandilla",
)

_MISCONDUCT_REPORT_MARKERS = (
    "bribe", "corruption", "demanded money", "commission", "ಲಂಚ", "ಹಣ ಕೇಳಿ",
)


def detect_text_language(text: str) -> str:
    """Detect Indic script, Urdu Perso-Arabic, transliterated Kannada, or English cleanly."""
    if not text:
        return "en"
    counts = {
        "kn": sum(1 for c in text if "\u0C80" <= c <= "\u0CFF"),
        "hi_mr": sum(1 for c in text if "\u0900" <= c <= "\u097F"),
        "ta": sum(1 for c in text if "\u0B80" <= c <= "\u0BFF"),
        "te": sum(1 for c in text if "\u0C00" <= c <= "\u0C7F"),
        "ml": sum(1 for c in text if "\u0D00" <= c <= "\u0D7F"),
        "ur": sum(1 for c in text if "\u0600" <= c <= "\u06FF"),
    }
    top_lang, top_cnt = max(counts.items(), key=lambda x: x[1])
    if top_cnt >= 2:
        if top_lang == "hi_mr":
            low = text.lower()
            if any(w in text for w in ("आहे", "नाही", "माझी", "तक्रार", "प्रमाणपत्र", "मिळाले")):
                return "mr"
            return "hi"
        return top_lang

    low = text.lower()
    if any(re.search(rf"\b{re.escape(w)}\b", low) for w in _KN_LATN_HINTS):
        return "kn-latn"
    return "en"


def extract_secondary_tags(text: str, primary: str) -> List[str]:
    """Detect optional secondary issue tags without asserting corruption or misconduct."""
    low = (text or "").lower()
    tags: List[str] = []
    checks = [
        ("REPEATED_OFFICE_VISITS", ("visited", "several times", "multiple times", "ಅನೇಕ ಬಾರಿ", "ಹಲವು ಬಾರಿ", "many visits")),
        ("APPLICATION_STATUS_UNAVAILABLE", ("status not updating", "status unavailable", "blank status", "ಟ್ರ್ಯಾಕ್", "ಸ್ಥಿತಿ ಕಾಣಿಸುತ್ತಿಲ್ಲ")),
        ("MANUAL_PROCESS_DEPENDENCY", ("offline", "paper register", "physical copy", "manual ledger", "ಹಸ್ತಪ್ರತಿ")),
        ("TECHNICAL_PORTAL_ISSUE", ("portal error", "otp", "server down", "login failed", "upload failed", "ಸರ್ವರ್")),
        ("PAYMENT_OR_FEE_ISSUE", ("receipt", "double payment", "challan", "fee deducted", "ಶುಲ್ಕ")),
    ]
    for tag, kws in checks:
        if tag != primary and any(k in low for k in kws):
            tags.append(tag)
    if any(m in low for m in _MISCONDUCT_REPORT_MARKERS):
        tags.append("REPORTED_ALLEGATION_UNVERIFIED")
    return tags[:3]


_MULTILINGUAL_CONCEPT_HINTS = {
    "ವಿಳಂಬ": "ml_delay deadline overdue",
    "ಬಾಕಿ": "ml_delay pending",
    "ಅವಧಿ": "ml_delay deadline",
    "ಗಡುವು": "ml_delay deadline",
    "delay": "ml_delay",
    "overdue": "ml_delay",
    "lapsed": "ml_delay",
    "stalled": "ml_delay",
    "pending": "ml_delay",
    "ಅಲೆದಾಡಿದ": "ml_visits",
    "ಮತ್ತೆ ಬನ್ನಿ": "ml_visits",
    "ಬಾರಿ": "ml_visits",
    "hogi bande": "ml_visits",
    "naale banni": "ml_visits",
    "visits": "ml_visits",
    "trips": "ml_visits",
    "bounced": "ml_visits",
    "ಸ್ಥಿತಿ": "ml_status",
    "ಟ್ರ್ಯಾಕ್": "ml_status",
    "kaanistilla": "ml_status",
    "blank": "ml_status",
    "tracking": "ml_status",
    "ತಿರಸ್ಕರಿಸ": "ml_reject",
    "ವಜಾ": "ml_reject",
    "reject": "ml_reject",
    "dismissed": "ml_reject",
    "ದಾಖಲೆ": "ml_docs",
    "ಪರಿಶೀಲನೆ": "ml_docs",
    "extra document": "ml_docs",
    "affidavit": "ml_docs",
    "ಸರ್ವರ್": "ml_portal",
    "ಓಟಿಪಿ": "ml_portal",
    "ಪೋರ್ಟಲ್": "ml_portal",
    "server": "ml_portal",
    "otp": "ml_portal",
    "upload": "ml_portal",
    "ಶುಲ್ಕ": "ml_fee",
    "ರಶೀದಿ": "ml_fee",
    "challan": "ml_fee",
    "fee": "ml_fee",
    "ಕೈಬರಹ": "ml_manual",
    "ಕಾಗದ": "ml_manual",
    "paper": "ml_manual",
    "ledger": "ml_manual",
    "ಸಹಾಯವಾಣಿ": "ml_comm",
    "ಪ್ರತಿಕ್ರಿಯೆ": "ml_comm",
    "unanswered": "ml_comm",
    "reply": "ml_comm",
    "ಗ್ರಾಮೀಣ": "ml_access",
    "ಹಿರಿಯ ನಾಗರಿಕ": "ml_access",
    "wheelchair": "ml_access",
    "rural": "ml_access",
}


def preprocess_governance_text(text: str) -> Dict[str, Any]:
    """
    Multilingual governance NLP preprocessing:
    - NFKC normalization & PII redaction (without altering meaning/negation)
    - Indic-safe tokenization (never applies English stemming to Kannada/Indian scripts)
    - Multilingual/transliteration signal bridge + exact dedup fingerprint
    """
    safe_raw = sanitize_untrusted_text(text or "", 3500)
    nfkc = unicodedata.normalize("NFKC", safe_raw)
    masked = anonymize_citizen_text(nfkc)
    ws_clean = re.sub(r"\s+", " ", masked).strip()

    lang = detect_text_language(ws_clean)
    _, bridged = normalize_multilingual_query(ws_clean)
    concept_tokens = [
        hint
        for k, hint in _MULTILINGUAL_CONCEPT_HINTS.items()
        if k in ws_clean.lower() or k in ws_clean
    ]
    combined_for_tokens = f"{bridged} {' '.join(concept_tokens)}".strip()
    # Remove punctuation cleanly while keeping Unicode letters/digits, negations & service codes
    cleaned_tokens = re.findall(r"[\w\u0600-\u0DFF\-]+", combined_for_tokens.lower(), flags=re.UNICODE)
    model_text = " ".join(cleaned_tokens)

    dedup_norm = re.sub(r"[^\w\u0600-\u0DFF]+", "", ws_clean.lower())
    dedup_hash = hashlib.sha256(dedup_norm.encode("utf-8")).hexdigest()[:24]

    return {
        "anonymized_text": ws_clean,
        "model_text": model_text,
        "language": lang,
        "token_count": len(cleaned_tokens),
        "dedup_hash": dedup_hash,
        "contains_reported_allegation": any(m in ws_clean.lower() for m in _MISCONDUCT_REPORT_MARKERS),
    }


def map_existing_category_to_taxonomy(raw_cat: Optional[str]) -> Optional[str]:
    if not raw_cat:
        return None
    up = raw_cat.strip().upper().replace(" ", "_")
    if up in COMPLAINT_TAXONOMY:
        return up
    return ROUTING_TO_TAXONOMY_MAP.get(raw_cat.strip(), None)
