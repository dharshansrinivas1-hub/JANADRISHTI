"""Phase 4 Structured Citizen Problem Extraction & Evidence-Based Grievance Routing Engine."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.ai.language import normalize_multilingual_query
from app.services.rag_retriever import retrieve_verified_evidence
from app.services.sakala_checker import check_sakala_deadline

_ACK_RE = re.compile(r"\b((?:GSC|RD|SAK|KA|ACK|RT)[A-Z0-9\-/]{4,24})\b", re.IGNORECASE)
_ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_DMY_DATE_RE = re.compile(r"\b(\d{2})[/-](\d{2})[/-](\d{4})\b")

_OFFICE_HINTS = [
    "tahsildar", "nadakacheri", "bbmp", "aro office", "rto", "bescom",
    "bwssb", "sub-registrar", "kaveri", "taluk office", "gram panchayat",
    "food inspector", "dc office", "ತಹಶೀಲ್ದಾರ್", "ನಾಡಕಚೇರಿ", "ಬಿಬಿಎಂಪಿ",
]


def extract_citizen_issue_entities(
    text: str,
    prior_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Extract factual workflow entities from natural language without inventing missing fields."""
    prior = prior_context or {}
    _, enriched = normalize_multilingual_query(text or "")
    lowered = enriched.lower()

    rule = janadrishti_ai.search_rules(enriched, allow_default=False)
    service_name = (rule.get("service_name") if rule else None) or prior.get("active_service_name")
    service_code = (rule.get("service_code") if rule else None) or prior.get("active_service_code")
    department = (rule.get("department") if rule else None) or prior.get("active_department")

    ack_match = _ACK_RE.search(text or "")
    app_ref = ack_match.group(1) if ack_match else prior.get("application_reference")

    sub_date = prior.get("submission_date")
    iso_m = _ISO_DATE_RE.search(text or "")
    if iso_m:
        sub_date = iso_m.group(1)
    else:
        dmy_m = _DMY_DATE_RE.search(text or "")
        if dmy_m:
            try:
                dt = datetime.strptime(f"{dmy_m.group(1)}-{dmy_m.group(2)}-{dmy_m.group(3)}", "%d-%m-%Y").date()
                sub_date = dt.isoformat()
            except ValueError:
                pass

    detected_office = prior.get("office")
    for hint in _OFFICE_HINTS:
        if hint in lowered:
            detected_office = hint.title() if hint.isascii() else hint
            break

    is_info_seeking = (
        re.search(r"\brti\b", lowered) is not None
        or any(
            k in lowered
            for k in (
                "where is my file", "file status", "status unavailable", "reasons for rejection",
                "reasons for delay", "official records", "which officer", "file movement", "ಮಾಹಿತಿ",
                "ಕಡತ ಎಲ್ಲಿ", "ಕಾರಣ", "ಆರ್‌ಟಿಐ",
            )
        )
    )
    is_rejection = any(k in lowered for k in ("rejected", "rejection", "dismissed", "refused", "ತಿರಸ್ಕೃತ", "ತಿರಸ್ಕರಿಸ"))
    is_repeated_visits = any(
        k in lowered for k in ("several times", "multiple times", "repeatedly", "many visits", "visited", "ಅನೇಕ ಬಾರಿ", "ಹಲವು ಸಲ")
    )
    is_delay = any(
        k in lowered
        for k in ("delay", "delayed", "pending", "not arrived", "exceeded", "waiting", "late", "days", "ವಿಳಂಬ", "ಬಾಕಿ", "ಬಂದಿಲ್ಲ")
    )
    is_doc_dispute = any(k in lowered for k in ("incorrect document", "wrong document", "demanding extra", "unnecessary document"))
    is_persistent_maladmin = any(
        k in lowered for k in ("harassment", "lokayukta", "maladministration", "ignored appeal", "second appeal unresolved")
    )

    if is_rejection:
        category = "UNEXPLAINED_REJECTION"
    elif is_info_seeking and not any(k in lowered for k in ("file complaint", "submit a complaint", "complain")):
        category = "INFORMATION_REQUEST"
    elif is_repeated_visits:
        category = "REPEATED_VISITS"
    elif is_doc_dispute:
        category = "DOCUMENT_DISPUTE"
    elif is_delay:
        category = "SERVICE_DELAY"
    elif "status" in lowered:
        category = "STATUS_UNAVAILABLE"
    else:
        category = "ADMINISTRATIVE_GRIEVANCE"

    clarifications: List[str] = []
    if not service_name:
        clarifications.append("Which specific government service or certificate did you apply for?")
    if (is_delay or category == "SERVICE_DELAY") and not sub_date:
        clarifications.append("What was your application submission date (YYYY-MM-DD)?")

    return {
        "service_name": service_name,
        "service_code": service_code,
        "department": department,
        "office": detected_office,
        "application_reference": app_ref,
        "submission_date": sub_date,
        "problem_category": category,
        "repeated_visits": is_repeated_visits,
        "unexplained_rejection": is_rejection,
        "status_unavailable": "status unavailable" in lowered or "status is unavailable" in lowered,
        "seeking_records": is_info_seeking,
        "persistent_maladministration_alleged": is_persistent_maladmin,
        "clarification_questions": clarifications,
        "service_rule_verified": bool(rule),
    }


def recommend_grievance_route(
    db: Session,
    *,
    query: str,
    extracted: Optional[Dict[str, Any]] = None,
    sakala_check: Optional[Dict[str, Any]] = None,
    previous_grievances_count: int = 0,
) -> Dict[str, Any]:
    """Recommend grounded primary and alternative citizen redressal mechanisms without forcing all delays into one route."""
    info = extracted or extract_citizen_issue_entities(query)
    svc_name = info.get("service_name")
    dept_name = info.get("department")
    category = info.get("problem_category", "ADMINISTRATIVE_GRIEVANCE")

    if sakala_check is None and svc_name and info.get("submission_date"):
        sakala_check = check_sakala_deadline(
            db,
            service_code=info.get("service_code"),
            service_name=svc_name,
            submission_date_str=info.get("submission_date"),
            acknowledgment_number=info.get("application_reference"),
        )

    rag_ev = retrieve_verified_evidence(
        db,
        query,
        top_k=3,
        service_name=svc_name,
        allow_external_embed=False,
    )
    sources = rag_ev.get("citations", [])[:3]

    rule = janadrishti_ai.search_rules(svc_name or query, allow_default=False)
    is_central_or_dept = bool(rule and ("Ministry of External Affairs" in (rule.get("department") or "") or "KERC" in (rule.get("statutory_act") or "")))
    sla_status = (sakala_check or {}).get("status")
    rule_verified = bool(rule and rule.get("sla_days") is not None)

    alternatives: List[Dict[str, Any]] = []
    uncertainties: List[str] = []

    if not rule_verified:
        uncertainties.append("Applicable Sakala statutory SLA deadline could not be verified automatically for this service.")
    if sakala_check and sakala_check.get("holiday_uncertainty_note"):
        uncertainties.append(sakala_check["holiday_uncertainty_note"])

    q_low = (query or "").lower()
    is_info_route = bool(
        category == "INFORMATION_REQUEST"
        or (info.get("seeking_records") and category != "SERVICE_DELAY")
        or re.search(
            r"\b(?:rti|right\s+to\s+information|file\s+noting|file\s+notings|certified\s+cop(?:y|ies)|inspection\s+of|public\s+information\s+officer|pio)\b",
            q_low,
        )
    )
    has_bribe_or_corruption = bool(
        re.search(r"\b(?:bribe|bribery|corrupt|corruption|illegal\s+gratification|demanded\s+money|demanding\s+money|kickback)\b", q_low)
    )
    has_concrete_evidence_cue = bool(
        re.search(r"\b(?:documented|audio|video|recording|receipt|witness|proof|evidence|trap|written)\b", q_low)
    )
    is_lokayukta_route = bool(
        (has_bribe_or_corruption and has_concrete_evidence_cue)
        or (info.get("persistent_maladministration_alleged") and previous_grievances_count >= 1)
    )
    explicit_sakala_overdue = bool(
        re.search(
            r"\b(?:overdue|exceeded|exceeding|breach(?:ed)?|lapsed|expired|past\s+(?:the\s+)?(?:sakala|statutory|deadline|sla|timeline)|beyond\s+(?:the\s+)?(?:statutory|sakala|deadline|sla|timeline|\d+\s*(?:working\s*)?days?)|sakala\s+appeal|form[\s\-]?1)\b",
            q_low,
        )
    )

    # Mechanism Decision Logic
    if is_info_route:
        primary = {
            "mechanism": "RTI",
            "title": "Right to Information (RTI) Application under Section 6(1), RTI Act 2005",
            "reason": "You are seeking official records, file location, officer accountability, or documented reasons rather than filing a direct service-delivery appeal.",
            "eligibility": "Any Indian citizen seeking existing records held by a Public Authority.",
            "required_information": ["Department / Public Authority name", "Specific list of records or file movement details", "Time period & application reference"],
            "official_portal_url": "https://rtionline.karnataka.gov.in/",
            "note": "RTI is an information-access mechanism and does not directly order service delivery; file Sakala Appeal or iPGRS separately if resolution is required.",
        }
        alternatives.append({
            "mechanism": "IPGRS",
            "title": "Janaspandana / iPGRS Grievance",
            "reason": "Use in parallel if you want administrative intervention to resolve an active grievance.",
            "official_portal_url": "https://ipgrs.karnataka.gov.in/",
        })
    elif is_central_or_dept and rule:
        primary = {
            "mechanism": "DEPARTMENTAL_APPEAL",
            "title": f"Departmental Grievance / Regulatory Escalation ({rule.get('first_appellate')})",
            "reason": f"{svc_name} is governed by department-specific statutory/regulatory frameworks ({rule.get('statutory_act')}).",
            "eligibility": "Applicants with a valid file/application number awaiting departmental or regulatory action.",
            "required_information": ["Application/consumer/file number", "Office/PSK/ESCOM division", "Factual chronology"],
            "official_portal_url": rule.get("official_portal_url", "https://pgportal.gov.in/"),
            "note": "Track or escalate on the designated department or CPGRAMS portal.",
        }
        if "Sakala" in (rule.get("statutory_act") or ""):
            alternatives.append({
                "mechanism": "SAKALA_APPEAL",
                "title": "Sakala Form-1 First Appeal",
                "reason": "Also eligible under Karnataka Sakala timelines where verified.",
                "official_portal_url": "https://sakala.kar.nic.in/",
            })
        else:
            alternatives.append({
                "mechanism": "RTI",
                "title": "RTI Section 6(1) Status Request",
                "reason": "Request recorded processing reasons if file status remains unexplained.",
                "official_portal_url": "https://rtionline.karnataka.gov.in/",
            })
    elif rule_verified and (sla_status == "Deadline exceeded" or explicit_sakala_overdue):
        overdue_msg = (
            f"Application has exceeded the verified {rule['sla_days']}-working-day Sakala deadline by {sakala_check.get('overdue_days')} day(s)."
            if sakala_check and sakala_check.get("overdue_days")
            else f"Query indicates overdue status beyond the verified {rule['sla_days']}-working-day Sakala deadline; submit exact application date (YYYY-MM-DD) to verify statutory overdue days."
        )
        primary = {
            "mechanism": "SAKALA_APPEAL",
            "title": f"Sakala Form-1 First Appeal ({rule.get('first_appellate')})",
            "reason": overdue_msg,
            "eligibility": "Submitted Sakala application with valid GSC/acknowledgment number exceeding notified delivery timeline.",
            "required_information": ["GSC / Acknowledgment number", "Submission date", "Office / Designated Officer details"],
            "official_portal_url": "https://sakala.kar.nic.in/",
            "note": f"Designated Officer: {rule.get('designated_officer')}; First Appellate Authority: {rule.get('first_appellate')}.",
        }
        alternatives.extend([
            {
                "mechanism": "IPGRS",
                "title": "Janaspandana / iPGRS Grievance",
                "reason": "Parallel escalation to Karnataka integrated public grievance cell.",
                "official_portal_url": "https://ipgrs.karnataka.gov.in/",
            },
            {
                "mechanism": "RTI",
                "title": "RTI Application (Section 6(1))",
                "reason": "Request file movement notes and delay reasons if transparency on holding desk is needed.",
                "official_portal_url": "https://rtionline.karnataka.gov.in/",
            },
        ])
    elif category == "UNEXPLAINED_REJECTION" or info.get("unexplained_rejection"):
        primary = {
            "mechanism": "IPGRS",
            "title": "Janaspandana / iPGRS Administrative Grievance & Review",
            "reason": "For unexplained rejections or disputed documentary grounds, an administrative grievance seeks substantive review.",
            "eligibility": "Any citizen with a rejected or adversely disposed government application.",
            "required_information": ["Application number", "Rejection date/order copy if any", "Submitted document list"],
            "official_portal_url": "https://ipgrs.karnataka.gov.in/",
            "note": "Combine with an RTI Section 6(1) request if written rejection reasons were not provided.",
        }
        alternatives.append({
            "mechanism": "RTI",
            "title": "RTI Request for Written Rejection Reasons",
            "reason": "Obtain certified copies of scrutiny notes and rejection order under RTI Act 2005.",
            "official_portal_url": "https://rtionline.karnataka.gov.in/",
        })
    elif is_lokayukta_route:
        primary = {
            "mechanism": "LOKAYUKTA",
            "title": "Karnataka Lokayukta Complaint (Formal Maladministration Review)",
            "reason": (
                "Documented bribery/corruption demand with concrete supporting evidence or repeated unresolved grievances justify formal Karnataka Lokayukta review."
            ),
            "eligibility": "Substantiated administrative grievance supported by prior application/appeal history and factual records.",
            "required_information": ["Prior complaint/appeal references", "Chronology of office visits", "Documentary evidence (no unverified accusations)"],
            "official_portal_url": "https://lokayukta.karnataka.gov.in/",
            "note": "Notice: Service delay alone never establishes corruption; Lokayukta assesses documented maladministration.",
        }
        alternatives.append({
            "mechanism": "IPGRS",
            "title": "Janaspandana / iPGRS",
            "reason": "Maintain concurrent departmental tracking.",
            "official_portal_url": "https://ipgrs.karnataka.gov.in/",
        })
    else:
        # Default safe administrative route for unknown services, repeated visits, or within-deadline complaints
        primary = {
            "mechanism": "IPGRS",
            "title": "Janaspandana / iPGRS Citizen Grievance Portal",
            "reason": (
                "Repeated office visits, status uncertainty, or unverified service timelines are best addressed through "
                "Janaspandana / iPGRS rather than filing an unverified statutory deadline appeal."
            ),
            "eligibility": "Available to any resident facing administrative delay, repeated visits, or service difficulty in Karnataka.",
            "required_information": ["Service & Department name", "Office location", "Factual visit/issue chronology"],
            "official_portal_url": "https://ipgrs.karnataka.gov.in/",
            "note": (
                f"Sakala deadline status currently stands at '{sla_status}'. Escalate under Sakala Form-1 once verified deadline is exceeded."
                if rule_verified and sla_status
                else "Verify applicable service rules on sakala.kar.nic.in if your service is notified under Sakala."
            ),
        }
        if rule_verified:
            alternatives.append({
                "mechanism": "SAKALA_APPEAL",
                "title": "Sakala Appeal (if notified SLA is exceeded)",
                "reason": f"Available once the verified {rule['sla_days']}-day SLA expires.",
                "official_portal_url": "https://sakala.kar.nic.in/",
            })
        alternatives.append({
            "mechanism": "RTI",
            "title": "RTI Application (Section 6(1))",
            "reason": "Obtain existing processing status/file records if status remains unavailable.",
            "official_portal_url": "https://rtionline.karnataka.gov.in/",
        })

    # Explicitly document why Lokayukta is NOT auto-recommended for simple delay
    lokayukta_note = (
        "Karnataka Lokayukta is reserved for substantiated maladministration or unresolved prior escalations; "
        "ordinary processing delays do not justify assuming corruption."
    )

    return {
        "recommended_mechanism": primary["mechanism"],
        "primary_recommendation": primary,
        "alternatives": alternatives,
        "lokayukta_guidance": lokayukta_note,
        "extracted_details": info,
        "sakala_assessment": sakala_check,
        "supporting_sources": sources,
        "uncertainties": uncertainties,
    }
