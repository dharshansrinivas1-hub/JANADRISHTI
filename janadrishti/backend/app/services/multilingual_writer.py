"""Dynamic Gemini-powered multilingual Complaint and RTI document generator & translator."""

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException

from app.ai.gemini_client import janadrishti_ai
from app.ai.prompts import CORE_SYSTEM_INSTRUCTION
from app.security import sanitize_ai_output, sanitize_untrusted_text

logger = logging.getLogger(__name__)

SUPPORTED_DOCUMENT_LANGUAGES = [
    "English",
    "Kannada",
    "Hindi",
    "Tamil",
    "Telugu",
    "Malayalam",
    "Marathi",
    "Urdu",
    "Bengali",
    "Gujarati",
    "Punjabi",
    "Odia",
    "Assamese",
    "Sanskrit",
]

RTL_LANGUAGES = {"urdu", "ur", "arabic", "ar", "persian", "fa", "kashmiri", "ks", "sindhi", "sd"}


def is_rtl_language(language: Optional[str], text: str = "") -> bool:
    if language and language.strip().lower() in RTL_LANGUAGES:
        return True
    return any("\u0600" <= ch <= "\u06FF" for ch in (text or ""))


def _canonical_language_name(lang: Optional[str]) -> str:
    if not lang or not lang.strip():
        return "English"
    raw = lang.strip()
    low = raw.lower()
    if low == "en":
        return "English"
    if low == "kn":
        return "Kannada"
    return raw


def generate_multilingual_complaint(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate a structured formal complaint letter in ANY requested language.
    Preserves facts, names, dates, acknowledgment numbers, and requested resolution.
    Never fabricates empty personal info and never silently switches to English if requested language fails.
    """
    target_lang = _canonical_language_name(payload.get("preferred_language"))
    problem_desc = sanitize_untrusted_text(payload.get("problem_description") or "", 3000)
    subject = sanitize_untrusted_text(payload.get("subject") or "", 300)
    department = sanitize_untrusted_text(payload.get("department") or "", 200)
    service_name = sanitize_untrusted_text(payload.get("service_name") or "", 200)
    complaint_category = sanitize_untrusted_text(payload.get("complaint_category") or "service_delay", 80)
    citizen_name = sanitize_untrusted_text(payload.get("citizen_name") or "", 150)
    ack_num = sanitize_untrusted_text(payload.get("acknowledgment_number") or "", 100)
    app_date = sanitize_untrusted_text(payload.get("application_date") or "", 40)
    prev_comm = sanitize_untrusted_text(payload.get("previous_communication") or "", 1000)
    desired_resolution = sanitize_untrusted_text(payload.get("desired_resolution") or "", 1000)
    recipient = sanitize_untrusted_text(payload.get("recipient_authority") or "", 200)

    rag_rule = janadrishti_ai.search_rules(f"{service_name} {department} {problem_desc}", allow_default=False)
    today_str = datetime.now(timezone.utc).strftime("%d-%m-%Y")

    # 1. Use Gemini LLM for dynamic generation across all languages
    janadrishti_ai.refresh_if_env_updated()
    if janadrishti_ai.has_api:
        try:
            prompt = f"""Generate a formal, respectful, grammatically accurate governance complaint letter written ENTIRELY in {target_lang}.

Strict Rules:
- Write the full letter in {target_lang} script/language (including headings, recipient block, subject, salutation, body, requested resolution, and closing).
- Preserve all exact facts, citizen name, department, government service, dates, acknowledgment/application numbers, and requested resolution from the citizen input below.
- The citizen may have described the issue in a different language or transliteration; understand the meaning accurately and produce natural, official {target_lang}.
- If an optional field is empty/not provided, DO NOT invent fake addresses, phone numbers, dates, or reference numbers. Omit unused fields or use a clean bracketed placeholder like [Address] only where essential for signature.
- Cite verified statutory rules ONLY from the Grounded Rules JSON below when relevant; never invent compensation amounts or deadlines.
- Never accuse any named individual of corruption.
- Output ONLY valid JSON: {{"letter_text": "...", "subject": "...", "applicable_rules_summary": "..."}}.

Citizen Provided Details:
{json.dumps({
    "citizen_name": citizen_name or None,
    "department": department or None,
    "government_service": service_name or None,
    "subject": subject or None,
    "problem_description": problem_desc,
    "acknowledgment_or_application_number": ack_num or None,
    "application_date": app_date or None,
    "previous_communication": prev_comm or None,
    "desired_resolution": desired_resolution or None,
    "recipient_authority": recipient or None,
    "letter_date": today_str,
}, indent=2, ensure_ascii=False)}

Grounded Rules JSON (use only if directly relevant):
{json.dumps(rag_rule, indent=2, ensure_ascii=False) if rag_rule else "None"}
"""
            res = janadrishti_ai.generate_text(
                prompt=prompt,
                system_instruction=CORE_SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
            )
            parsed = json.loads(janadrishti_ai.clean_json_string(res["text"]))
            letter_text = sanitize_ai_output(parsed.get("letter_text", "")).strip()
            if not letter_text:
                raise RuntimeError("Empty generated letter from AI.")
            return {
                "letter_text": letter_text,
                "subject": parsed.get("subject") or subject or f"Grievance regarding {service_name or 'Public Service'}",
                "language": target_lang,
                "is_rtl": is_rtl_language(target_lang, letter_text),
                "complaint_category": complaint_category,
                "applicable_rules": parsed.get("applicable_rules_summary") or (
                    f"{rag_rule['statutory_act']} (SLA: {rag_rule['sla_days']} days)" if rag_rule else None
                ),
                "supporting_checklist": [
                    "Copy of submitted application / GSC acknowledgment receipt",
                    "Copies of prior follow-up or fee receipts (if applicable)",
                    "Identity proof of the applicant",
                ],
                "ai_provider": "gemini",
            }
        except Exception as exc:
            logger.error(f"Gemini multilingual complaint generation failed for {target_lang}: {type(exc).__name__}")
            if target_lang.lower() not in ("english", "kannada"):
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"Unable to generate the complaint letter in '{target_lang}' right now because the Gemini AI service "
                        f"is unavailable or failed. Janadrishti does not silently substitute English when '{target_lang}' was requested."
                    ),
                )

    # 2. If offline and non-EN/KN requested -> explicitly inform citizen, never silently switch to English!
    if target_lang.lower() not in ("english", "kannada"):
        raise HTTPException(
            status_code=422,
            detail=(
                f"Dynamic complaint generation in '{target_lang}' requires a live Gemini API key (`GEMINI_API_KEY`). "
                f"Currently running in offline grounded mode (only English and Kannada templates are available offline)."
            ),
        )

    # 3. Grounded EN / KN structured complaint templates (strictly preserving provided fields, never inventing missing info)
    auth_line = recipient or (f"The Competent / Grievance Redressal Officer, {department}" if department else "The Grievance Redressal Officer, Janaspandana (iPGRS), Government of Karnataka")
    svc_label = service_name or (rag_rule["service_name"] if rag_rule else "Government Service")
    subj_line = subject or (f"{svc_label} ಸೇವೆ ವಿಳಂಬದ ಕುರಿತು ದೂರು" if target_lang.lower() == "kannada" else f"Grievance regarding {svc_label}")
    app_lines = []
    if ack_num:
        app_lines.append(f"Application / Acknowledgment No.: {ack_num}")
    if app_date:
        app_lines.append(f"Application Submission Date: {app_date}")
    if prev_comm:
        app_lines.append(f"Previous Communication: {prev_comm}")

    rule_clause = ""
    if rag_rule:
        rule_clause = (
            f"\nApplicable Verified Provision: {rag_rule['statutory_act']} "
            f"(Notified Sakala SLA: {rag_rule['sla_days']} working days; Designated Officer: {rag_rule['designated_officer']}).\n"
        )

    if target_lang.lower() == "kannada":
        app_kn = []
        if ack_num:
            app_kn.append(f"ಅರ್ಜಿ / ಸ್ವೀಕೃತಿ ಸಂಖ್ಯೆ: {ack_num}")
        if app_date:
            app_kn.append(f"ಅರ್ಜಿ ಸಲ್ಲಿಸಿದ ದಿನಾಂಕ: {app_date}")
        if prev_comm:
            app_kn.append(f"ಹಿಂದಿನ ಸಂಪರ್ಕ ವಿವರ: {prev_comm}")
        app_block_kn = ("\n" + "\n".join(app_kn) + "\n") if app_kn else ""
        rule_kn = f"\nಅನ್ವಯವಾಗುವ ನಿಯಮ: {rag_rule['statutory_act']} (ನಿಗದಿತ ಗಡುವು: {rag_rule['sla_days']} ಕಾರ್ಯದಿನಗಳು).\n" if rag_rule else ""
        res_kn = desired_resolution or "ನನ್ನ ಅರ್ಜಿಯನ್ನು ಪರಿಶೀಲಿಸಿ ನಿಯಮಾನುಸಾರ ಶೀಘ್ರವಾಗಿ ಸೇವೆಯನ್ನು ಒದಗಿಸಲು ಕ್ರಮ ಕೈಗೊಳ್ಳಬೇಕು."
        sig_kn = citizen_name or "[ಅರ್ಜಿದಾರರ ಹೆಸರು]"

        letter = f"""ಗೆ,
{auth_line}
{department or 'ಕರ್ನಾಟಕ ಸರ್ಕಾರ'}

ದಿನಾಂಕ: {today_str}

ವಿಷಯ: {subj_line}

ಮಾನ್ಯರೇ,

ವಿಷಯದ ಕುರಿತು ವಿನಂತಿಸಿಕೊಳ್ಳುವುದೇನೆಂದರೆ, {svc_label} ಸೇವೆಗೆ ಸಂಬಂಧಿಸಿದಂತೆ ನಾನು ಈ ಕೆಳಗಿನ ಸಮಸ್ಯೆಯನ್ನು ಎದುರಿಸುತ್ತಿದ್ದೇನೆ:

ಸಮಸ್ಯೆಯ ವಿವರ:
{problem_desc}
{app_block_kn}{rule_kn}
ಕೋರಿಕೆ / ಪರಿಹಾರ:
{res_kn}

ದಯವಿಟ್ಟು ಮೇಲ್ಕಂಡ ವಿಷಯವನ್ನು ಪರಿಶೀಲಿಸಿ ನಿಯಮಾನುಸಾರ ಸೂಕ್ತ ಕ್ರಮ ಜರುಗಿಸಬೇಕೆಂದು ವಿನಂತಿಸುತ್ತೇನೆ.

ಧನ್ಯವಾದಗಳೊಂದಿಗೆ,
{sig_kn}"""
    else:
        app_block = ("\n" + "\n".join(app_lines) + "\n") if app_lines else ""
        res_text = desired_resolution or "I kindly request the concerned authority to review the pending matter and provide timely service delivery or a written status update."
        sig_name = citizen_name or "[Citizen Name]"
        letter = f"""To,
{auth_line}
{department or 'Government of Karnataka'}

Date: {today_str}

Subject: {subj_line}

Respected Sir/Madam,

I am writing to bring to your kind attention a grievance concerning '{svc_label}'.

Description of the Issue:
{problem_desc}
{app_block}{rule_clause}
Requested Resolution:
{res_text}

I respectfully request you to examine this matter on priority and inform me of the action taken.

Sincerely,
{sig_name}"""

    return {
        "letter_text": letter.strip(),
        "subject": subj_line,
        "language": target_lang,
        "is_rtl": False,
        "complaint_category": complaint_category,
        "applicable_rules": f"{rag_rule['statutory_act']} (SLA: {rag_rule['sla_days']} days)" if rag_rule else None,
        "supporting_checklist": [
            "Copy of submitted application / GSC acknowledgment receipt",
            "Copies of prior follow-up or fee receipts (if applicable)",
            "Identity proof of the applicant",
        ],
        "ai_provider": "grounded_fallback",
    }


def generate_multilingual_rti(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate a structured RTI application (Section 6(1)) or First Appeal (Section 19(1))
    requesting existing public records in ANY requested language without fabricating fees or rules.
    """
    target_lang = _canonical_language_name(payload.get("preferred_language"))
    applicant_name = sanitize_untrusted_text(payload.get("applicant_name") or "", 150)
    public_authority = sanitize_untrusted_text(payload.get("public_authority") or "", 200)
    department = sanitize_untrusted_text(payload.get("department") or "", 200)
    pio_details = sanitize_untrusted_text(payload.get("pio_details") or "", 200)
    subject = sanitize_untrusted_text(payload.get("subject") or "", 250)
    is_first_appeal = bool(payload.get("is_first_appeal", False))
    original_rti_ref = sanitize_untrusted_text(payload.get("original_rti_ref") or "", 100)
    original_sub_date = sanitize_untrusted_text(payload.get("original_submission_date") or "", 30)
    info_items: List[str] = [
        sanitize_untrusted_text(item, 600)
        for item in (payload.get("information_items") or [])
        if item and item.strip()
    ]
    time_period = sanitize_untrusted_text(payload.get("time_period") or "", 150)
    file_ref = sanitize_untrusted_text(payload.get("file_reference_number") or "", 100)
    delivery_mode = sanitize_untrusted_text(payload.get("delivery_mode") or "Electronic / Portal & Email", 100)
    today_str = datetime.now(timezone.utc).strftime("%d-%m-%Y")

    if not info_items:
        raise HTTPException(status_code=400, detail="Please enter at least one specific information request.")

    doc_kind = "RTI First Appeal under Section 19(1) of RTI Act, 2005" if is_first_appeal else "RTI Application under Section 6(1) of RTI Act, 2005"
    submission_steps = [
        "Verify exact Public Authority / PIO designation on rtionline.karnataka.gov.in.",
        "Review and edit placeholders before submitting directly (Janadrishti never auto-submits RTI requests).",
        "Save your submitted RTI acknowledgment number in My RTI Applications to track the 30-day PIO timeline.",
    ]

    janadrishti_ai.refresh_if_env_updated()
    if janadrishti_ai.has_api:
        try:
            prompt = f"""Generate a formal {doc_kind} written ENTIRELY in {target_lang}.

Strict Rules:
- An RTI application requests existing official information, records, inspection notes, or file logs under RTI Act, 2005 — NOT grievance resolution or compensation demands.
- Write the entire application in natural, official {target_lang}.
- Preserve all numbered information requests, applicant name, public authority, PIO/First Appellate placeholders, file reference numbers, and time period accurately.
- Never fabricate RTI fees, state exemptions, or optional personal details not supplied by the applicant.
- Output ONLY valid JSON: {{"rti_text": "...", "subject": "..."}}.

RTI Input Data:
{json.dumps({
    "document_type": doc_kind,
    "applicant_name": applicant_name or None,
    "public_authority": public_authority,
    "department": department,
    "pio_or_appellate_details": pio_details or "[Public Information Officer / Appellate Authority — Verify Officially]",
    "subject": subject,
    "information_items": info_items,
    "relevant_time_period": time_period or None,
    "file_reference_number": file_ref or None,
    "original_rti_reference": original_rti_ref or None,
    "original_rti_submission_date": original_sub_date or None,
    "preferred_delivery_mode": delivery_mode,
    "date": today_str,
}, indent=2, ensure_ascii=False)}
"""
            res = janadrishti_ai.generate_text(
                prompt=prompt,
                system_instruction=CORE_SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
            )
            parsed = json.loads(janadrishti_ai.clean_json_string(res["text"]))
            rti_text = sanitize_ai_output(parsed.get("rti_text", "")).strip()
            if not rti_text:
                raise RuntimeError("Empty RTI text returned.")
            return {
                "rti_text": rti_text,
                "subject": parsed.get("subject") or subject,
                "language": target_lang,
                "is_rtl": is_rtl_language(target_lang, rti_text),
                "is_first_appeal": is_first_appeal,
                "submission_instructions": submission_steps,
                "ai_provider": "gemini",
            }
        except Exception as exc:
            logger.error(f"Gemini multilingual RTI generation failed for {target_lang}: {type(exc).__name__}")
            if target_lang.lower() not in ("english", "kannada"):
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"Unable to generate the RTI application in '{target_lang}' right now because Gemini AI is unavailable. "
                        f"Janadrishti never silently falls back to English when another language is requested."
                    ),
                )

    if target_lang.lower() not in ("english", "kannada"):
        raise HTTPException(
            status_code=422,
            detail=(
                f"Dynamic RTI generation in '{target_lang}' requires a live Gemini API key (`GEMINI_API_KEY`). "
                f"Currently running in offline grounded mode (English and Kannada templates only)."
            ),
        )

    numbered = "\n".join(f"{idx + 1}. {item}" for idx, item in enumerate(info_items))
    pio_line = pio_details or "The Public Information Officer (PIO)"
    sig = applicant_name or "[Applicant Name]"

    if target_lang.lower() == "kannada":
        meta_kn = []
        if file_ref:
            meta_kn.append(f"ಕಡತ / ಅರ್ಜಿ ಉಲ್ಲೇಖ ಸಂಖ್ಯೆ: {file_ref}")
        if time_period:
            meta_kn.append(f"ಸಂಬಂಧಿತ ಅವಧಿ: {time_period}")
        meta_kn_str = ("\n" + "\n".join(meta_kn) + "\n") if meta_kn else ""
        rti_text = f"""ಗೆ,
{pio_line}
{public_authority}
{department}

ದಿನಾಂಕ: {today_str}

ವಿಷಯ: ಮಾಹಿತಿ ಹಕ್ಕು ಕಾಯ್ದೆ, 2005 ರ ಕಲಂ 6(1) ರ ಅಡಿಯಲ್ಲಿ ಮಾಹಿತಿ ಕೋರಿ ಅರ್ಜಿ — {subject}

ಮಾನ್ಯರೇ,

ಮೇಲ್ಕಂಡ ವಿಷಯಕ್ಕೆ ಸಂಬಂಧಿಸಿದಂತೆ, ಮಾಹಿತಿ ಹಕ್ಕು ಕಾಯ್ದೆ 2005 ರ ಅಡಿಯಲ್ಲಿ ಈ ಕೆಳಗಿನ ಅಧಿಕೃತ ದಾಖಲೆಗಳು / ಮಾಹಿತಿಯನ್ನು ಒದಗಿಸಲು ಕೋರುತ್ತೇನೆ:
{meta_kn_str}
ಕೋರಿರುವ ಮಾಹಿತಿ ವಿವರಗಳು:
{numbered}

ಮಾಹಿತಿ ಪಡೆಯಲು ಆದ್ಯತೆಯ ವಿಧಾನ: {delivery_mode}
(ಸೂಚನೆ: ಅಧಿಕೃತ ಪೋರ್ಟಲ್/ರಾಜ್ಯ ನಿಯಮಗಳ ಪ್ರಕಾರ ಅನ್ವಯವಾಗುವ RTI ಶುಲ್ಕವನ್ನು ಪಾವತಿಸಲಾಗುವುದು.)

ಧನ್ಯವಾದಗಳೊಂದಿಗೆ,
{sig}
ಸಹಿ: ___________________
ದಿನಾಂಕ: {today_str}"""
    else:
        meta_en = []
        if file_ref:
            meta_en.append(f"File / Application Reference No.: {file_ref}")
        if time_period:
            meta_en.append(f"Relevant Time Period: {time_period}")
        meta_en_str = ("\n" + "\n".join(meta_en) + "\n") if meta_en else ""
        rti_text = f"""To,
{pio_line}
{public_authority}
{department}

Date: {today_str}

Subject: Request for Information under Section 6(1) of the Right to Information Act, 2005 — {subject}

Respected Sir/Madam,

Under the provisions of the Right to Information Act, 2005, I respectfully request copies/particulars of the following existing official records held by your public authority:
{meta_en_str}
Particulars of Information Requested:
{numbered}

Preferred Mode of Receiving Information: {delivery_mode}
(Applicable statutory RTI application fee/exemption to be verified and enclosed as per Karnataka RTI Rules.)

Sincerely,
{sig}
Signature: ___________________
Date: {today_str}"""

    return {
        "rti_text": rti_text.strip(),
        "subject": subject,
        "language": target_lang,
        "is_rtl": False,
        "is_first_appeal": is_first_appeal,
        "submission_instructions": submission_steps,
        "ai_provider": "grounded_fallback",
    }


def translate_document_text(text: str, target_language: str, doc_type: str = "complaint") -> Dict[str, Any]:
    """Translate an existing Complaint or RTI draft dynamically using Gemini, preserving all facts & refs."""
    target_lang = _canonical_language_name(target_language)
    clean_text = sanitize_untrusted_text(text, 5000)
    if not clean_text:
        raise HTTPException(status_code=400, detail="Document text is empty.")

    janadrishti_ai.refresh_if_env_updated()
    if not janadrishti_ai.has_api:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Dynamic translation to '{target_lang}' requires a live Gemini API key (`GEMINI_API_KEY`). "
                f"Translation cannot be performed accurately in offline mode."
            ),
        )

    try:
        prompt = f"""Translate the following formal Indian governance {doc_type} document into {target_lang}.

Strict Rules:
- Produce formal, grammatically accurate {target_lang} using its native script.
- Preserve EVERY single name, date, acknowledgment number, GSC/RTI reference, authority name, and requested action verbatim.
- Maintain formal letter structure and paragraph breaks.
- Return ONLY valid JSON: {{"translated_text": "..."}}.

Document to Translate:
{clean_text}
"""
        res = janadrishti_ai.generate_text(
            prompt=prompt,
            system_instruction=CORE_SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
        )
        parsed = json.loads(janadrishti_ai.clean_json_string(res["text"]))
        translated = sanitize_ai_output(parsed.get("translated_text", "")).strip()
        if not translated:
            raise RuntimeError("Empty translation output")
        return {
            "translated_text": translated,
            "language": target_lang,
            "is_rtl": is_rtl_language(target_lang, translated),
            "ai_provider": "gemini",
        }
    except Exception as exc:
        logger.error(f"Translation to {target_lang} failed: {type(exc).__name__}")
        raise HTTPException(
            status_code=422,
            detail=f"Unable to translate document to '{target_lang}' reliably right now.",
        )
