"""Canonical governance data dimensions and strict cross-module compatibility checks."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models import Department, Office, Service

CANONICAL_PERIOD_RE = re.compile(r"^(\d{4})-(Q[1-4]|0?[1-9]|1[0-2]|ANNUAL)$", re.IGNORECASE)

ALLOWED_SOURCE_CLASSIFICATIONS = {
    "VERIFIED_PUBLIC_GOVERNMENT",
    "AUTHORIZED_INTERNAL_GOVERNMENT",
    "CONSENTED_CITIZEN_DATA",
    "SYNTHETIC_DEMONSTRATION",
}

_OFFICE_ALIASES: Dict[str, str] = {
    "bengaluru south": "Bengaluru South",
    "bangalore south": "Bengaluru South",
    "blr south": "Bengaluru South",
    "bbmp east": "BBMP East Zone",
    "bbmp east zone": "BBMP East Zone",
    "mysuru city": "Mysuru City",
    "mysore city": "Mysuru City",
    "hubballi dharwad": "Hubballi-Dharwad",
    "hubli dharwad": "Hubballi-Dharwad",
    "mangaluru": "Mangaluru",
    "mangalore": "Mangaluru",
    "belagavi": "Belagavi",
    "belgaum": "Belagavi",
    "kalaburagi": "Kalaburagi",
    "gulbarga": "Kalaburagi",
    "shivamogga": "Shivamogga",
    "shimoga": "Shivamogga",
}

_SERVICE_ALIASES: Dict[str, str] = {
    "khata": "Khata Transfer",
    "khata transfer": "Khata Transfer",
    "e-khata": "Khata Transfer",
    "income": "Income Certificate",
    "income certificate": "Income Certificate",
    "caste": "Caste Certificate",
    "caste certificate": "Caste Certificate",
    "land conversion": "Land Conversion (Bhoomi)",
    "bhoomi": "Land Conversion (Bhoomi)",
    "ec": "Encumbrance Certificate (EC)",
    "encumbrance certificate": "Encumbrance Certificate (EC)",
    "building plan": "Building Plan Approval",
    "building plan approval": "Building Plan Approval",
    "driving license": "Driving License Renewal",
    "ration card": "Ration Card Modification",
    "water connection": "New Water Connection",
    "birth certificate": "Birth Certificate",
    "residence certificate": "Residence Certificate",
}

_DEPT_ALIASES: Dict[str, str] = {
    "revenue": "Revenue Department",
    "revenue department": "Revenue Department",
    "bbmp": "BBMP / Municipal Administration",
    "municipal": "BBMP / Municipal Administration",
    "stamps": "Stamps & Registration",
    "stamps & registration": "Stamps & Registration",
    "transport": "Transport Department",
    "food": "Food & Civil Supplies",
    "bwssb": "Water Supply & Sewerage Board",
    "health": "Health & Family Welfare",
}


def normalize_office_name(raw: Optional[str]) -> Optional[str]:
    if not raw or not str(raw).strip():
        return None
    cleaned = re.sub(r"\s+", " ", str(raw).strip())
    low = cleaned.lower()
    for alias, canon in _OFFICE_ALIASES.items():
        if low == alias or alias in low:
            # Preserve suffix details (like "Taluk Office" or "RTO") when already well-formed,
            # while providing a canonical match token.
            if low == alias:
                return canon
    return cleaned


def canonical_office_key(raw: Optional[str]) -> str:
    if not raw:
        return ""
    low = re.sub(r"[^a-z0-9]+", " ", str(raw).lower()).strip()
    for alias, canon in _OFFICE_ALIASES.items():
        if alias in low:
            return canon.lower()
    for stop in ("taluk office", "tahsildar", "office", "sub registrar", "zone", "corporation"):
        low = re.sub(rf"\b{re.escape(stop)}\b", "", low).strip()
    return re.sub(r"\s+", " ", low).strip() or re.sub(r"\s+", " ", str(raw).lower()).strip()


def normalize_service_name(raw: Optional[str]) -> Optional[str]:
    if not raw or not str(raw).strip():
        return None
    cleaned = re.sub(r"\s+", " ", str(raw).strip())
    low = cleaned.lower()
    for alias, canon in _SERVICE_ALIASES.items():
        if low == alias:
            return canon
    return cleaned


def canonical_service_key(raw: Optional[str]) -> str:
    if not raw:
        return ""
    low = re.sub(r"\s+", " ", str(raw).strip().lower())
    for alias, canon in sorted(_SERVICE_ALIASES.items(), key=lambda x: len(x[0]), reverse=True):
        if alias in low:
            return canon.lower()
    return low


def normalize_department(raw: Optional[str]) -> Optional[str]:
    if not raw or not str(raw).strip():
        return None
    cleaned = re.sub(r"\s+", " ", str(raw).strip())
    low = cleaned.lower()
    for alias, canon in _DEPT_ALIASES.items():
        if low == alias or alias in low:
            return canon
    return cleaned


def normalize_period(raw: Optional[str]) -> Optional[str]:
    if not raw or not str(raw).strip():
        return None
    cleaned = str(raw).strip().upper()
    m = CANONICAL_PERIOD_RE.match(cleaned)
    if m:
        year, unit = m.group(1), m.group(2)
        if unit.isdigit():
            month = int(unit)
            q = ((month - 1) // 3) + 1
            return f"{year}-Q{q}"
        return f"{year}-{unit}"
    return cleaned


def normalize_source_classification(raw: Optional[str]) -> Optional[str]:
    if not raw or not str(raw).strip():
        return None
    cleaned = str(raw).strip().upper()
    return cleaned if cleaned in ALLOWED_SOURCE_CLASSIFICATIONS else cleaned


def normalize_workflow_version(raw: Optional[str]) -> Optional[str]:
    if not raw or not str(raw).strip():
        return None
    cleaned = str(raw).strip()
    if not cleaned.lower().startswith("v"):
        return f"v{cleaned}"
    return cleaned


def resolve_office_record(db: Session, office_hint: Optional[str]) -> Optional[Office]:
    if not office_hint:
        return None
    canon = canonical_office_key(office_hint)
    for off in db.query(Office).all():
        if off.office_code and off.office_code.lower() == office_hint.strip().lower():
            return off
        if off.office_name and (
            off.office_name.lower() == office_hint.strip().lower()
            or canonical_office_key(off.office_name) == canon
            or office_hint.strip().lower() in off.office_name.lower()
        ):
            return off
    return None


def resolve_service_record(db: Session, service_hint: Optional[str]) -> Optional[Service]:
    if not service_hint:
        return None
    canon = canonical_service_key(service_hint)
    for svc in db.query(Service).all():
        if svc.service_name and (
            svc.service_name.lower() == service_hint.strip().lower()
            or canonical_service_key(svc.service_name) == canon
            or service_hint.strip().lower() in svc.service_name.lower()
        ):
            return svc
    return None


def resolve_department_record(db: Session, dept_hint: Optional[str]) -> Optional[Department]:
    if not dept_hint:
        return None
    norm = (normalize_department(dept_hint) or dept_hint).lower()
    for dept in db.query(Department).all():
        if dept.name and (dept.name.lower() == norm or dept_hint.strip().lower() in dept.name.lower()):
            return dept
    return None


def assert_strict_compatibility(
    left_unit: Dict[str, Any],
    right_unit: Dict[str, Any],
) -> Tuple[bool, List[str]]:
    """
    Validate strict join compatibility across modules.
    Never join incompatible offices, services, reporting periods, source classifications,
    or workflow versions silently.
    """
    reasons: List[str] = []

    l_src = normalize_source_classification(left_unit.get("source_classification"))
    r_src = normalize_source_classification(right_unit.get("source_classification"))
    if l_src and r_src and l_src != r_src:
        reasons.append(f"Source mismatch: {l_src} != {r_src}")

    l_per = normalize_period(left_unit.get("period_label"))
    r_per = normalize_period(right_unit.get("period_label"))
    if l_per and r_per and l_per != r_per:
        reasons.append(f"Reporting period mismatch: {l_per} != {r_per}")

    l_off = canonical_office_key(left_unit.get("office_name") or left_unit.get("office_code"))
    r_off = canonical_office_key(right_unit.get("office_name") or right_unit.get("office_code"))
    if l_off and r_off and l_off != r_off:
        reasons.append(f"Office mismatch: {left_unit.get('office_name')} != {right_unit.get('office_name')}")

    l_svc = canonical_service_key(left_unit.get("service_name"))
    r_svc = canonical_service_key(right_unit.get("service_name"))
    if l_svc and r_svc and l_svc != r_svc:
        reasons.append(f"Service mismatch: {left_unit.get('service_name')} != {right_unit.get('service_name')}")

    l_wf = normalize_workflow_version(left_unit.get("workflow_version"))
    r_wf = normalize_workflow_version(right_unit.get("workflow_version"))
    if l_wf and r_wf and l_wf != r_wf:
        reasons.append(f"Workflow version mismatch: {l_wf} != {r_wf}")

    return len(reasons) == 0, reasons
