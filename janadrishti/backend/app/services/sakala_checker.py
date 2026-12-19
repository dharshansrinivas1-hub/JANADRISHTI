"""Phase 4 Deterministic Sakala Service Deadline, Holiday Calendar & Compensation Engine."""
from __future__ import annotations

from difflib import SequenceMatcher
import re
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.ai.language import normalize_multilingual_query
from app.models import HolidayCalendar, Service

IST = ZoneInfo("Asia/Kolkata")


def ist_today() -> date:
    return datetime.now(IST).date()


def _parse_iso_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    try:
        return datetime.strptime(val.strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _is_second_or_fourth_saturday(d: date) -> bool:
    return d.weekday() == 5 and ((8 <= d.day <= 14) or (22 <= d.day <= 28))


def load_verified_holidays(
    db: Session,
    years: Set[int],
    region: Optional[str] = "Karnataka",
) -> Tuple[Dict[str, Dict[str, Any]], bool]:
    """Load strictly VERIFIED official public/regional holidays for the requested years and region."""
    if not years:
        return {}, False
    rows = (
        db.query(HolidayCalendar)
        .filter(
            HolidayCalendar.verification_status == "VERIFIED",
            HolidayCalendar.applicable_year.in_(list(years)),
        )
        .all()
    )
    reg_low = (region or "Karnataka").strip().lower()
    matched: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        r_region = (r.state_or_region or "Karnataka").strip().lower()
        if r_region == "karnataka" or r_region == reg_low or (reg_low and reg_low in r_region):
            matched[r.holiday_date] = {
                "holiday_date": r.holiday_date,
                "holiday_name": r.holiday_name,
                "holiday_classification": r.holiday_classification,
                "state_or_region": r.state_or_region,
                "official_notification_ref": r.official_notification_ref,
                "source_title": r.source_title,
            }
    return matched, len(matched) > 0


def _is_non_working_day(
    d: date,
    *,
    day_basis: str,
    verified_holiday_dates: Set[str],
    exclude_second_fourth_saturday: bool = False,
) -> bool:
    if day_basis == "calendar_days":
        return False
    if d.weekday() == 6:  # Sunday
        return True
    if exclude_second_fourth_saturday and _is_second_or_fourth_saturday(d):
        return True
    if d.isoformat() in verified_holiday_dates:
        return True
    return False


def add_statutory_days(
    start_date: date,
    days_count: int,
    *,
    day_basis: str = "working_days_mon_sat",
    verified_holiday_dates: Optional[Set[str]] = None,
    exclude_second_fourth_saturday: bool = False,
) -> Tuple[date, int]:
    """Advance forward by statutory days, returning (expected_date, skipped_holidays_count)."""
    if days_count <= 0:
        return start_date, 0
    hols = verified_holiday_dates or set()
    if day_basis == "calendar_days":
        return start_date + timedelta(days=days_count), 0

    current = start_date
    added = 0
    skipped_hols = 0
    while added < days_count:
        current += timedelta(days=1)
        if current.isoformat() in hols and current.weekday() != 6:
            skipped_hols += 1
        if not _is_non_working_day(
            current,
            day_basis=day_basis,
            verified_holiday_dates=hols,
            exclude_second_fourth_saturday=exclude_second_fourth_saturday,
        ):
            added += 1
    return current, skipped_hols


def count_statutory_days_between(
    start_date: date,
    end_date: date,
    *,
    day_basis: str = "working_days_mon_sat",
    verified_holiday_dates: Optional[Set[str]] = None,
    exclude_second_fourth_saturday: bool = False,
) -> Tuple[int, List[str]]:
    """Count elapsed statutory days strictly after start_date up to end_date (inclusive)."""
    if end_date <= start_date:
        return 0, []
    hols = verified_holiday_dates or set()
    if day_basis == "calendar_days":
        return (end_date - start_date).days, []

    current = start_date
    count = 0
    encountered_hols: List[str] = []
    while current < end_date:
        current += timedelta(days=1)
        iso = current.isoformat()
        if iso in hols and current.weekday() != 6:
            encountered_hols.append(iso)
        if not _is_non_working_day(
            current,
            day_basis=day_basis,
            verified_holiday_dates=hols,
            exclude_second_fourth_saturday=exclude_second_fourth_saturday,
        ):
            count += 1
    return count, encountered_hols


def _extract_verified_compensation_terms(rule: Dict[str, Any]) -> Dict[str, Any]:
    """Derive compensation rate/cap strictly from verified rule fields without inventing unverified rates."""
    if rule.get("compensation_rate_per_day") is not None and rule.get("compensation_max_amount") is not None:
        return {
            "has_verified_compensation": True,
            "rate_per_day": float(rule["compensation_rate_per_day"]),
            "max_amount": float(rule["compensation_max_amount"]),
        }
    penalty = rule.get("penalty_clause") or ""
    stat_act = rule.get("statutory_act") or ""
    if "Sakala Services Act, 2011" in stat_act and "Rs 20" in penalty and "500" in penalty:
        return {
            "has_verified_compensation": True,
            "rate_per_day": 20.0,
            "max_amount": 500.0,
        }
    return {
        "has_verified_compensation": False,
        "rate_per_day": None,
        "max_amount": None,
    }


def assess_compensation_eligibility(
    rule: Optional[Dict[str, Any]],
    *,
    status: str,
    overdue_days: int,
    holiday_calendar_verified: bool,
) -> Dict[str, Any]:
    """Deterministic compensation eligibility & indicative estimate strictly grounded in verified rules."""
    if not rule or status == "Insufficient information":
        return {
            "eligibility_status": "Insufficient information",
            "rate_per_day": None,
            "max_amount": None,
            "indicative_amount": None,
            "statutory_basis": rule.get("statutory_act") if rule else None,
            "claim_procedure": "Verify applicable service rule and supply complete submission dates.",
            "notice": "Compensation applicability cannot be evaluated without a verified rule and submission date.",
        }

    terms = _extract_verified_compensation_terms(rule)
    if not terms["has_verified_compensation"]:
        return {
            "eligibility_status": "Requires official determination",
            "rate_per_day": None,
            "max_amount": None,
            "indicative_amount": None,
            "statutory_basis": rule.get("statutory_act"),
            "claim_procedure": (
                f"File escalation before {rule.get('first_appellate') or 'Competent Authority'} "
                "or verify current compensatory provisions on the official portal."
            ),
            "notice": "No verified daily monetary compensation rate is stored in the local rule for this service.",
        }

    if overdue_days <= 0:
        return {
            "eligibility_status": "Not eligible under the verified rule",
            "rate_per_day": terms["rate_per_day"],
            "max_amount": terms["max_amount"],
            "indicative_amount": 0.0,
            "statutory_basis": rule.get("statutory_act"),
            "claim_procedure": "Applicable only when notified delivery deadline is exceeded without justified cause.",
            "notice": "No overdue days were computed relative to the statutory deadline.",
        }

    raw_est = min(overdue_days * terms["rate_per_day"], terms["max_amount"])
    eligibility = "Potential eligibility" if holiday_calendar_verified else "Requires official determination"
    return {
        "eligibility_status": eligibility,
        "rate_per_day": terms["rate_per_day"],
        "max_amount": terms["max_amount"],
        "indicative_amount": round(raw_est, 2),
        "statutory_basis": rule.get("statutory_act"),
        "appellate_authority": rule.get("first_appellate"),
        "claim_procedure": (
            f"Submit Sakala Form-1 appeal before {rule.get('first_appellate')} requesting determination "
            f"of compensatory payment ({rule.get('penalty_clause')})."
        ),
        "notice": (
            "Indicative statutory calculation only (not an approved government payout). "
            "Final entitlement depends on Competent Officer verification, exclusions, and official public holidays."
        ),
    }


def list_sakala_catalog(db: Session, department: Optional[str] = None, query: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return unified Sakala & statutory service catalog from verified rules_catalog + DB Services."""
    items: List[Dict[str, Any]] = []
    seen_names: Set[str] = set()

    for r in janadrishti_ai.rules:
        dept = r.get("department", "")
        name = r.get("service_name", "")
        if department and department.lower() not in dept.lower():
            continue
        if query and query.lower() not in f"{name} {r.get('service_name_kn', '')} {dept} {r.get('service_code', '')}".lower():
            continue
        seen_names.add(name.lower())
        comp_terms = _extract_verified_compensation_terms(r)
        items.append({
            "service_code": r.get("service_code"),
            "service_name": name,
            "service_name_kn": r.get("service_name_kn", name),
            "department": dept,
            "sla_days": r.get("sla_days"),
            "statutory_days": r.get("sla_days"),
            "day_basis": r.get("day_basis", "working_days_mon_sat"),
            "exclude_second_fourth_saturday": bool(r.get("exclude_second_fourth_saturday", False)),
            "statutory_act": r.get("statutory_act"),
            "designated_officer": r.get("designated_officer"),
            "first_appellate": r.get("first_appellate"),
            "second_appellate": r.get("second_appellate"),
            "compensation_info": r.get("penalty_clause"),
            "compensation_rate_per_day": comp_terms["rate_per_day"],
            "compensation_max_amount": comp_terms["max_amount"],
            "official_portal_url": r.get("official_portal_url", "https://sakala.kar.nic.in/"),
            "source_title": r.get("source_title", "Karnataka Sakala Services"),
            "source_url": r.get("source_url", "https://sakala.kar.nic.in/"),
            "rule_verified": r.get("sla_days") is not None,
        })

    for svc in db.query(Service).all():
        clean_name = svc.service_name.split(" (")[0].strip()
        if any(clean_name.lower() in s or s in clean_name.lower() for s in seen_names):
            continue
        if department and department.lower() not in svc.department.lower():
            continue
        if query and query.lower() not in f"{svc.service_name} {svc.department}".lower():
            continue
        items.append({
            "service_code": f"DB-SVC-{svc.service_id}",
            "service_name": svc.service_name,
            "service_name_kn": svc.service_name,
            "department": svc.department,
            "sla_days": svc.sakala_deadline_days,
            "statutory_days": svc.sakala_deadline_days,
            "day_basis": "working_days_mon_sat",
            "exclude_second_fourth_saturday": False,
            "statutory_act": "Karnataka Sakala Services Act, 2011",
            "designated_officer": "Designated Department Officer (verify exact office on Sakala portal)",
            "first_appellate": "First Appellate Authority (as notified under Sakala)",
            "second_appellate": "Second Appellate Authority",
            "compensation_info": "Verify statutory delay compensation applicability on sakala.kar.nic.in.",
            "compensation_rate_per_day": None,
            "compensation_max_amount": None,
            "official_portal_url": "https://sakala.kar.nic.in/",
            "source_title": "Janadrishti Services Database",
            "source_url": "https://sakala.kar.nic.in/",
            "rule_verified": svc.sakala_deadline_days is not None,
        })

    return items


_UNVERIFIED_DOMESTIC_SERVICES = (
    "birth certificate",
    "death certificate",
    "residence certificate",
    "domicile certificate",
    "marriage certificate",
    "character certificate",
    "police clearance",
)

_SAKALA_ALIAS_CODES: List[Tuple[Tuple[str, ...], str, Optional[str]]] = [
    (("income certificate", "aadaya", "aadaaya", "ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ"), "REV-INCOME", None),
    (("caste certificate", "jati", "ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ"), "REV-CASTE", None),
    (("khata transfer", "khata extract", "e-khata", "khata", "ಖಾತಾ"), "REV-KHATA", None),
    (("encumbrance certificate", "encumbrance", "kaveri ec", "property registration", "ಋಣಭಾರ"), "STAMP-EC", None),
    (("driving license renewal", "driving licence renewal", "renewal of driving license", "renewal of driving licence", "dl renewal"), "TRAN-DL", "Matched closely to verified Transport Department rule 'Issue of Driving License' (TRAN-DL). Verify renewal-specific Sarathi/RTO timelines on sakala.kar.nic.in."),
    (("driving license", "driving licence", "learner license", "ಚಾಲನಾ ಪರವಾನಗಿ"), "TRAN-DL", None),
    (("ration card", "ಪಡಿತರ ಚೀಟಿ"), "FCS-RATION", None),
    (("indian passport", "passport renewal", "passport application", "passport", "ಪಾಸ್‌ಪೋರ್ಟ್"), "CENT-PASSPORT", None),
    (("building plan", "ಕಟ್ಟಡ ನಕ್ಷೆ"), "MUNI-BUILD", None),
    (("water connection", "water supply", "bwssb", "ನೀರು ಸಂಪರ್ಕ"), "MUNI-WATER", None),
    (("electricity connection", "bescom", "kptcl", "mescom", "hescom", "gescom", "cesc", "ವಿದ್ಯುತ್ ಸಂಪರ್ಕ"), "KPTCL-CONN", None),
    (("land conversion", "pahani", "bhoomi", "mutation", "ಭೂ ಪರಿವರ್ತನೆ", "ಪಹಣಿ"), "REV-LAND", None),
]


def resolve_sakala_service(
    db: Session,
    *,
    service_code: Optional[str] = None,
    service_name: Optional[str] = None,
) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    """Hybrid Sakala service identification: exact code/name, controlled aliases, token + fuzzy matching with ambiguity detection."""
    catalog = list_sakala_catalog(db)
    meta: Dict[str, Any] = {
        "match_type": "none",
        "rule_match_note": None,
        "clarification_candidates": [],
    }

    if service_code:
        exact = next((s for s in catalog if s["service_code"].lower() == service_code.strip().lower()), None)
        if exact:
            meta["match_type"] = "exact_code"
            return exact, meta

    if not service_name or not service_name.strip():
        return None, meta

    _, enriched = normalize_multilingual_query(service_name.strip())
    sn = service_name.strip().lower()
    enr_low = enriched.lower()

    # Exact unverified service boundary: never falsely map missing statutory categories to another rule
    if any(unv in sn for unv in _UNVERIFIED_DOMESTIC_SERVICES):
        meta["match_type"] = "unverified_service"
        meta["rule_match_note"] = (
            f"'{service_name}' is not mapped to a single static local SLA row because Sakala/civil-registration timelines "
            "vary across local authorities (e.g. eJanMa / BBMP / Municipal / Revenue tiers). Verify on sakala.kar.nic.in."
        )
        return None, meta

    def _clean_title(txt: str) -> str:
        t = re.sub(r"\([^)]*\)", " ", (txt or "").lower())
        t = re.sub(r"^(issue of|new|application for)\s+", "", t.strip())
        return re.sub(r"\s+", " ", t).strip()

    sn_clean = _clean_title(sn)

    # 1. Exact clean name or Kannada name
    for s in catalog:
        t_clean = _clean_title(s["service_name"])
        kn_clean = (s.get("service_name_kn") or "").strip().lower()
        if sn == s["service_name"].lower() or sn_clean == t_clean or (kn_clean and sn == kn_clean):
            meta["match_type"] = "exact_name"
            return s, meta

    # 2. Controlled alias / transliteration match (boundary-safe for short codes like EC/DL/RTC)
    for phrases, code, note in _SAKALA_ALIAS_CODES:
        if any(p in enr_low for p in phrases):
            hit = next((s for s in catalog if s["service_code"] == code), None)
            if hit:
                meta["match_type"] = "alias" if note else "alias_exact"
                meta["rule_match_note"] = note
                return hit, meta
    for tok_abbr, code in (("ec", "STAMP-EC"), ("dl", "TRAN-DL"), ("rtc", "REV-LAND")):
        if re.search(rf"\b{tok_abbr}\b", enr_low):
            hit = next((s for s in catalog if s["service_code"] == code), None)
            if hit:
                meta["match_type"] = "abbreviation"
                return hit, meta

    # 3. Substring (only if specific query >= 5 chars)
    if len(sn_clean) >= 5 and sn_clean not in {"certificate", "license", "permit", "service", "application"}:
        sub_hits = [s for s in catalog if sn_clean in _clean_title(s["service_name"]) or _clean_title(s["service_name"]) in sn_clean]
        if len(sub_hits) == 1:
            meta["match_type"] = "substring"
            return sub_hits[0], meta
        if len(sub_hits) > 1:
            meta["match_type"] = "ambiguous"
            meta["clarification_candidates"] = [
                {"service_code": s["service_code"], "service_name": s["service_name"]} for s in sub_hits[:4]
            ]
            return None, meta

    # 4. Token overlap + fuzzy similarity (high threshold to forbid unrelated phantom permits)
    q_tokens = set(re.findall(r"[a-z]{3,}", enr_low)) - {
        "certificate", "license", "licence", "permit", "application", "service",
        "karnataka", "sakala", "issue", "renewal", "online", "portal", "check", "days",
    }
    scored: List[Tuple[float, Dict[str, Any]]] = []
    for s in catalog:
        cand = _clean_title(s["service_name"])
        c_tokens = set(re.findall(r"[a-z]{3,}", cand)) - {"certificate", "license", "permit", "application", "service", "issue"}
        overlap = len(q_tokens & c_tokens) / max(1, len(q_tokens | c_tokens)) if q_tokens and c_tokens else 0.0
        ratio = SequenceMatcher(None, sn_clean, cand).ratio()
        combined = (0.65 * overlap) + (0.35 * ratio)
        if combined >= 0.55 and (q_tokens & c_tokens):
            scored.append((combined, s))

    scored.sort(key=lambda x: x[0], reverse=True)
    if scored:
        top_score, top_svc = scored[0]
        if len(scored) > 1 and abs(top_score - scored[1][0]) < 0.06:
            meta["match_type"] = "ambiguous"
            meta["clarification_candidates"] = [
                {"service_code": s["service_code"], "service_name": s["service_name"]} for _, s in scored[:4]
            ]
            return None, meta
        meta["match_type"] = "fuzzy"
        meta["rule_match_note"] = (
            f"Matched '{service_name}' via similarity to verified service '{top_svc['service_name']}' ({top_svc['service_code']})."
        )
        return top_svc, meta

    return None, meta


def check_sakala_deadline(
    db: Session,
    service_code: Optional[str] = None,
    service_name: Optional[str] = None,
    submission_date_str: Optional[str] = None,
    acknowledgment_number: Optional[str] = None,
    is_completed: bool = False,
    actual_completion_date_str: Optional[str] = None,
    region: Optional[str] = "Karnataka",
    day_basis_override: Optional[str] = None,
    verified_extension_days: int = 0,
    extension_reference: Optional[str] = None,
    reference_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Deterministic rule-driven deadline, holiday calendar & compensation assessment (Asia/Kolkata)."""
    matched, match_meta = resolve_sakala_service(db, service_code=service_code, service_name=service_name)

    if not matched or matched.get("sla_days") is None:
        sub_d = _parse_iso_date(submission_date_str)
        comp_d = _parse_iso_date(actual_completion_date_str)
        # If the user explicitly supplies completion confirmation + valid dates even without a local SLA rule,
        # record "Completed" honestly without inventing statutory_days / sla_days.
        if (is_completed or comp_d is not None) and sub_d and (comp_d is None or comp_d >= sub_d):
            today = reference_date or ist_today()
            eff_end = comp_d or today
            return {
                "status": "Completed",
                "reason": match_meta.get("rule_match_note")
                or "Application is marked Completed. Its exact Sakala SLA is not verified in the local rule catalog (no default 15-day SLA assumed).",
                "service_name": service_name,
                "acknowledgment_number": acknowledgment_number,
                "submission_date": sub_d.isoformat(),
                "actual_completion_date": eff_end.isoformat(),
                "elapsed_calendar_days": max(0, (eff_end - sub_d).days),
                "rule_verified": False,
                "sla_days": None,
                "statutory_days": None,
                "effective_sla_days": None,
                "overdue_days": 0,
                "historical_delay_days": None,
                "rule_match_type": match_meta.get("match_type"),
                "rule_match_note": match_meta.get("rule_match_note"),
                "holiday_calendar_verified": False,
                "holiday_uncertainty_note": "Sakala rule could not be verified locally; statutory delay could not be computed.",
                "compensation_assessment": assess_compensation_eligibility(None, status="Insufficient information", overdue_days=0, holiday_calendar_verified=False),
                "official_sakala_url": "https://sakala.kar.nic.in/",
            }
        return {
            "status": "Insufficient information",
            "reason": match_meta.get("rule_match_note")
            or (
                "Multiple possible Sakala services matched; please clarify the exact service name."
                if match_meta.get("clarification_candidates")
                else "The selected government service could not be matched to a verified Sakala SLA rule. Janadrishti never assumes a default 15-day statutory deadline."
            ),
            "service_name": service_name,
            "rule_verified": False,
            "sla_days": None,
            "statutory_days": None,
            "rule_match_type": match_meta.get("match_type"),
            "clarification_candidates": match_meta.get("clarification_candidates", []),
            "holiday_calendar_verified": False,
            "holiday_uncertainty_note": "Sakala rule could not be matched; holiday calendar applicability not evaluated.",
            "compensation_assessment": assess_compensation_eligibility(None, status="Insufficient information", overdue_days=0, holiday_calendar_verified=False),
            "official_sakala_url": "https://sakala.kar.nic.in/",
        }

    if not submission_date_str:
        return {
            **matched,
            "acknowledgment_number": acknowledgment_number,
            "submission_date": None,
            "actual_completion_date": actual_completion_date_str,
            "expected_completion_date": None,
            "elapsed_days": None,
            "elapsed_calendar_days": None,
            "remaining_days": None,
            "overdue_days": 0,
            "historical_delay_days": 0,
            "holiday_calendar_verified": False,
            "holiday_uncertainty_note": "Submission date is required before checking applicable public holidays.",
            "applied_holidays": [],
            "status": "Insufficient information",
            "reason": "Provide the application submission date to compute elapsed, remaining, or overdue days.",
            "compensation_assessment": assess_compensation_eligibility(matched, status="Insufficient information", overdue_days=0, holiday_calendar_verified=False),
            "escalation_procedure": f"1. Designated Officer: {matched['designated_officer']} -> 2. First Appellate Authority: {matched['first_appellate']} -> 3. Second Appellate Authority: {matched['second_appellate']}",
            "official_sakala_url": "https://sakala.kar.nic.in/",
        }

    sub_date = _parse_iso_date(submission_date_str)
    if not sub_date:
        return {
            **matched,
            "status": "Insufficient information",
            "reason": "Invalid submission date format. Expected YYYY-MM-DD.",
            "holiday_calendar_verified": False,
            "compensation_assessment": assess_compensation_eligibility(matched, status="Insufficient information", overdue_days=0, holiday_calendar_verified=False),
            "official_sakala_url": "https://sakala.kar.nic.in/",
        }

    comp_date: Optional[date] = None
    if actual_completion_date_str:
        comp_date = _parse_iso_date(actual_completion_date_str)
        if not comp_date:
            return {
                **matched,
                "status": "Insufficient information",
                "reason": "Invalid actual completion date format. Expected YYYY-MM-DD.",
                "holiday_calendar_verified": False,
                "official_sakala_url": "https://sakala.kar.nic.in/",
            }
        if comp_date < sub_date:
            return {
                **matched,
                "status": "Insufficient information",
                "reason": "Actual completion date cannot precede application submission date.",
                "holiday_calendar_verified": False,
                "official_sakala_url": "https://sakala.kar.nic.in/",
            }

    today = reference_date or ist_today()
    if is_completed and comp_date is None:
        comp_date = today
    effective_end_date = comp_date if (is_completed or comp_date is not None) else today

    base_sla_days = int(matched["sla_days"])
    applied_ext = int(verified_extension_days) if (verified_extension_days and verified_extension_days > 0 and extension_reference) else 0
    effective_sla_days = base_sla_days + applied_ext

    day_basis = day_basis_override if day_basis_override in {"working_days_mon_sat", "calendar_days"} else matched.get("day_basis", "working_days_mon_sat")
    exclude_2nd_4th_sat = bool(matched.get("exclude_second_fourth_saturday", False))

    years_spanned = set(range(sub_date.year, max(effective_end_date.year, sub_date.year) + 2))
    verified_hols_map, hols_verified = load_verified_holidays(db, years_spanned, region=region)
    verified_hol_dates = set(verified_hols_map.keys()) if hols_verified else set()

    expected_date, skipped_expected_hols = add_statutory_days(
        sub_date,
        effective_sla_days,
        day_basis=day_basis,
        verified_holiday_dates=verified_hol_dates,
        exclude_second_fourth_saturday=exclude_2nd_4th_sat,
    )
    elapsed_statutory, skipped_elapsed_hols = count_statutory_days_between(
        sub_date,
        effective_end_date,
        day_basis=day_basis,
        verified_holiday_dates=verified_hol_dates,
        exclude_second_fourth_saturday=exclude_2nd_4th_sat,
    )
    elapsed_calendar = max(0, (effective_end_date - sub_date).days)

    historical_delay_days = 0
    if is_completed or actual_completion_date_str:
        status = "Completed"
        remaining_days = 0
        overdue_days = 0
        if elapsed_statutory > effective_sla_days:
            historical_delay_days = elapsed_statutory - effective_sla_days
    elif sub_date > today:
        status = "Insufficient information"
        remaining_days = effective_sla_days
        overdue_days = 0
    elif elapsed_statutory > effective_sla_days:
        status = "Deadline exceeded"
        remaining_days = 0
        overdue_days = elapsed_statutory - effective_sla_days
    else:
        remaining_days = max(0, effective_sla_days - elapsed_statutory)
        overdue_days = 0
        status = "Approaching deadline" if remaining_days <= max(2, int(effective_sla_days * 0.2)) else "Within deadline"

    applied_holidays_details = [verified_hols_map[d] for d in sorted(set(skipped_elapsed_hols)) if d in verified_hols_map]
    basis_label = "Calendar Days" if day_basis == "calendar_days" else (
        "Working Days (Mon–Sat excluding Sundays & verified public holidays)"
        + (", plus notified 2nd/4th Saturdays" if exclude_2nd_4th_sat else "; Saturdays counted unless specifically exempt")
    )

    holiday_note = (
        f"Verified holiday calendar applied ({len(verified_hols_map)} holiday(s) in period; {len(applied_holidays_details)} fell within window)."
        if hols_verified
        else "No verified official Karnataka holiday calendar is available for these dates; statutory public holidays could not be deducted automatically."
    )
    ext_note = (
        f" Includes verified {applied_ext}-day extension ({extension_reference})." if applied_ext > 0 else ""
    )

    comp_assessment = assess_compensation_eligibility(
        matched,
        status=status,
        overdue_days=historical_delay_days if status == "Completed" else overdue_days,
        holiday_calendar_verified=hols_verified,
    )

    return {
        **matched,
        "acknowledgment_number": acknowledgment_number,
        "submission_date": sub_date.isoformat(),
        "actual_completion_date": comp_date.isoformat() if comp_date else None,
        "expected_completion_date": expected_date.isoformat(),
        "sla_days": base_sla_days,
        "statutory_days": base_sla_days,
        "verified_extension_days": applied_ext,
        "effective_sla_days": effective_sla_days,
        "rule_match_type": match_meta.get("match_type"),
        "rule_match_note": match_meta.get("rule_match_note"),
        "day_basis": day_basis,
        "day_basis_label": basis_label,
        "region": region or "Karnataka",
        "elapsed_days": elapsed_statutory,
        "elapsed_calendar_days": elapsed_calendar,
        "remaining_days": remaining_days,
        "overdue_days": overdue_days,
        "historical_delay_days": historical_delay_days,
        "status": status,
        "status_key": {
            "Within deadline": "status.withinDeadline",
            "Approaching deadline": "status.approachingDeadline",
            "Deadline exceeded": "status.overdue",
            "Completed": "status.completed",
            "Insufficient information": "status.insufficientInfo",
        }.get(status, "status.unknown"),
        "holiday_calendar_verified": hols_verified,
        "holiday_uncertainty_note": None if hols_verified else holiday_note,
        "applied_holidays": applied_holidays_details,
        "skipped_expected_holidays_count": skipped_expected_hols,
        "compensation_assessment": comp_assessment,
        "calculation_note": f"Computed in Asia/Kolkata using {effective_sla_days} {basis_label}.{ext_note} {holiday_note}",
        "escalation_procedure": (
            f"If SLA ({effective_sla_days} statutory days) is exceeded: "
            f"(1) Approach Designated Officer ({matched['designated_officer']}); "
            f"(2) File Sakala Form-1 Appeal with First Appellate Authority ({matched['first_appellate']}); "
            f"(3) Escalate to Second Appellate Authority ({matched['second_appellate']}) or Janaspandana (ipgrs.karnataka.gov.in)."
        ),
        "official_sakala_url": "https://sakala.kar.nic.in/",
    }
