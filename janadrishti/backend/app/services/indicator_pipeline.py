"""Phase 5 Raw-Data 5-Indicator Calculation & Controlled Recalculation Pipeline (Module B)."""
from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from collections import defaultdict
from datetime import date, datetime, timezone
from statistics import median
from typing import Any, Dict, List, Optional, Set, Tuple
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.models import (
    AuditLog,
    ConsentRecord,
    Grievance,
    Office,
    RtiRequest,
    Service,
    ServiceApplication,
    ServiceTransaction,
    TransparencyCalculationRun,
    TransparencyIndicator,
    TransparencyRecommendation,
    WorkflowDefinition,
)
from app.services.indicator_normalization import (
    DEFAULT_NORMALIZATION_PROFILE,
    get_active_scoring_config,
    normalize_indicator_value,
)
from app.services.sakala_checker import add_statutory_days, load_verified_holidays

IST = ZoneInfo("Asia/Kolkata")
MIN_VARIANCE_SAMPLE = 5
MIN_RTI_SAMPLE = 2

TRANSPARENCY_RTI_CATEGORIES = {
    "FILE_STATUS",
    "PROCESSING_DELAY",
    "ADMIN_REASONS",
    "FILE_MOVEMENT",
    "PROCEDURE_INFO",
    "ADMIN_TRANSPARENCY",
}

_PERIOD_Q_RE = re.compile(r"^(\d{4})-Q([1-4])$", re.IGNORECASE)
_PERIOD_M_RE = re.compile(r"^(\d{4})-(\d{2})$")
_PERIOD_Y_RE = re.compile(r"^(\d{4})$")
_PERIOD_CUSTOM_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.\.(\d{4}-\d{2}-\d{2})$")


def parse_period_bounds(period_label: str) -> Tuple[Optional[date], Optional[date], str]:
    """Parse monthly, quarterly, annual, or custom YYYY-MM-DD..YYYY-MM-DD reporting period in Asia/Kolkata."""
    raw = (period_label or "").strip()
    m_q = _PERIOD_Q_RE.match(raw)
    if m_q:
        year = int(m_q.group(1))
        q = int(m_q.group(2))
        start_month = (q - 1) * 3 + 1
        end_month = start_month + 2
        if end_month == 12:
            end_d = date(year, 12, 31)
        else:
            from datetime import timedelta
            end_d = date(year, end_month + 1, 1) - timedelta(days=1)
        return date(year, start_month, 1), end_d, f"{year}-Q{q}"

    m_m = _PERIOD_M_RE.match(raw)
    if m_m:
        year = int(m_m.group(1))
        month = int(m_m.group(2))
        if not (1 <= month <= 12):
            raise ValueError(f"Invalid month in reporting period '{period_label}'.")
        from datetime import timedelta
        end_d = date(year + (1 if month == 12 else 0), 1 if month == 12 else month + 1, 1) - timedelta(days=1)
        return date(year, month, 1), end_d, f"{year}-{month:02d}"

    m_y = _PERIOD_Y_RE.match(raw)
    if m_y:
        year = int(m_y.group(1))
        return date(year, 1, 1), date(year, 12, 31), str(year)

    m_c = _PERIOD_CUSTOM_RE.match(raw)
    if m_c:
        d1 = date.fromisoformat(m_c.group(1))
        d2 = date.fromisoformat(m_c.group(2))
        if d2 < d1:
            raise ValueError("Custom reporting period end date cannot precede start date.")
        return d1, d2, f"{d1.isoformat()}..{d2.isoformat()}"

    raise ValueError(
        f"Unsupported period format '{period_label}'. Use YYYY-QN, YYYY-MM, YYYY, or YYYY-MM-DD..YYYY-MM-DD."
    )


def _to_ist_date(val: Any) -> Optional[date]:
    if not val:
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    if isinstance(val, datetime):
        dt = val if val.tzinfo else val.replace(tzinfo=timezone.utc)
        return dt.astimezone(IST).date()
    s = str(val).strip()
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def classify_rti_transparency_intent(
    subject: Optional[str],
    body: Optional[str],
    existing_category: Optional[str] = None,
) -> Tuple[str, str]:
    """Rule-based transparent baseline classifier for Phase 5 RTI patterns (interface ready for Phase 6 ML)."""
    if existing_category and existing_category.strip().upper() in (TRANSPARENCY_RTI_CATEGORIES | {"GENERAL_INFO"}):
        return existing_category.strip().upper(), "EXISTING_STRUCTURED_CATEGORY"

    text = f"{subject or ''} {body or ''}".lower()
    if any(k in text for k in ("file movement", "log", "register", "audit trail", "holding desk", "movement")):
        return "FILE_MOVEMENT", "RULE_BASED_PHASE5"
    if any(k in text for k in ("reason", "why rejected", "rejection ground", "administrative action", "inspection note")):
        return "ADMIN_REASONS", "RULE_BASED_PHASE5"
    if any(k in text for k in ("delay", "overdue", "pending since", "exceeded", "time taken", "sla")):
        return "PROCESSING_DELAY", "RULE_BASED_PHASE5"
    if any(k in text for k in ("file status", "pendency", "status", "progress", "current stage")):
        return "FILE_STATUS", "RULE_BASED_PHASE5"
    if any(k in text for k in ("procedure", "sop", "fee", "guideline", "citizen charter", "circular")):
        return "PROCEDURE_INFO", "RULE_BASED_PHASE5"
    if any(k in text for k in ("transparency", "accountability", "proactive disclosure", "sec 4", "section 4")):
        return "ADMIN_TRANSPARENCY", "RULE_BASED_PHASE5"
    return "GENERAL_INFO", "RULE_BASED_PHASE5"


def _compute_quantile(sorted_vals: List[float], q: float) -> float:
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    if n == 1:
        return float(sorted_vals[0])
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(sorted_vals[lo])
    frac = pos - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


def _resolve_rule_sla(service_name: str, service_code: Optional[str], service_obj: Optional[Service]) -> Tuple[Optional[int], str, bool]:
    """Resolve verified statutory deadline without ever inventing an unverified 15-day default."""
    if service_obj and service_obj.sakala_deadline_days is not None:
        return int(service_obj.sakala_deadline_days), "working_days_mon_sat", False
    rule = janadrishti_ai.search_rules(f"{service_code or ''} {service_name or ''}".strip(), allow_default=False)
    if rule and rule.get("sla_days") is not None:
        return (
            int(rule["sla_days"]),
            rule.get("day_basis", "working_days_mon_sat"),
            bool(rule.get("exclude_second_fourth_saturday", False)),
        )
    return None, "working_days_mon_sat", False


def compute_indicators_for_bucket(
    db: Session,
    *,
    office: Office,
    service_name: str,
    service_code: Optional[str],
    service_obj: Optional[Service],
    transactions: List[ServiceTransaction],
    grievances: List[Grievance],
    rtis: List[RtiRequest],
    workflow_def: Optional[WorkflowDefinition],
    period_label: str,
    period_end: date,
    source_classification: str,
    config: Dict[str, Any],
    verified_hol_dates: Set[str],
    hols_verified: bool,
    dataset_ids: List[int],
) -> Dict[str, Any]:
    """Compute all 5 transparency indicators deterministically from raw records for one Office x Service x Period x Source."""
    norm_profile = config.get("normalization_profile") or DEFAULT_NORMALIZATION_PROFILE
    cfg_ver = config.get("config_version", "v1.0-default")
    partial_weight = float(config.get("partial_digital_weight", 0.5))

    # --- Indicator 1: Deadline-Breach Rate ---
    seen_refs: Set[str] = set()
    breach_num = 0
    breach_den = 0
    breach_excluded = 0
    completed_durations: List[float] = []
    invalid_durations = 0
    unverified_rule_count = 0

    rule_sla, day_basis, excl_24_sat = _resolve_rule_sla(service_name, service_code, service_obj)

    for tx in transactions:
        ref_key = (tx.application_ref_pseudo or "").strip().lower()
        if ref_key in seen_refs:
            breach_excluded += 1
            continue
        seen_refs.add(ref_key)

        app_dt = _to_ist_date(tx.application_date)
        comp_dt = _to_ist_date(tx.completion_date)
        status_up = (tx.application_status or "").strip().upper()
        is_completed = status_up in {"COMPLETED", "APPROVED", "REJECTED", "DISPOSED"} or comp_dt is not None

        if not app_dt or (comp_dt and comp_dt < app_dt):
            breach_excluded += 1
            invalid_durations += 1
            continue

        # Validate duration for Indicator 5 (completed applications only; do not drop legitimate extreme delays)
        if is_completed:
            dur = tx.processing_duration_days
            if dur is None and comp_dt is not None:
                dur = (comp_dt - app_dt).days
            if dur is not None:
                if dur < 0:
                    invalid_durations += 1
                    breach_excluded += 1
                    continue
                completed_durations.append(float(dur))

        # Check deadline verification (never invent 15-day rule)
        eff_sla: Optional[int] = None
        if tx.applicable_deadline_days is not None and int(tx.applicable_deadline_days) > 0:
            if tx.verified_rule_ref or rule_sla is not None:
                eff_sla = int(tx.applicable_deadline_days)
        elif rule_sla is not None:
            eff_sla = rule_sla

        if eff_sla is None:
            unverified_rule_count += 1
            breach_excluded += 1
            continue

        exp_dt = _to_ist_date(tx.expected_completion_date)
        if not exp_dt:
            exp_dt, _ = add_statutory_days(
                app_dt,
                eff_sla,
                day_basis=day_basis,
                verified_holiday_dates=verified_hol_dates if hols_verified else set(),
                exclude_second_fourth_saturday=excl_24_sat,
            )

        if is_completed:
            breach_den += 1
            if tx.sla_breached is not None:
                if bool(tx.sla_breached):
                    breach_num += 1
            elif comp_dt is not None and comp_dt > exp_dt:
                breach_num += 1
        else:
            # Pending application counts ONLY if verified statutory deadline has already elapsed
            if period_end > exp_dt:
                breach_den += 1
                breach_num += 1
            # Pending applications still within deadline are NOT counted as succeeded or breached

    if breach_den > 0:
        breach_raw = round((breach_num / breach_den) * 100.0, 2)
        breach_norm = normalize_indicator_value(
            "breach_rate", breach_raw, normalization_profile=norm_profile, config_version=cfg_ver
        )["normalized_score"]
        breach_status = "AVAILABLE"
    elif unverified_rule_count > 0:
        breach_raw = None
        breach_norm = None
        breach_status = "UNVERIFIED_RULE"
    elif invalid_durations > 0 and not transactions:
        breach_raw = None
        breach_norm = None
        breach_status = "INVALID_DATA"
    else:
        breach_raw = None
        breach_norm = None
        breach_status = "MISSING_DENOMINATOR"

    # --- Indicator 2: Complaint Density (/1,000 eligible service transactions) ---
    # Enforce DPDP consent & privacy filtering for citizen data + deduplication for imported records
    active_consent_ids: Set[int] = {
        c.consent_id
        for c in db.query(ConsentRecord)
        .filter(
            ConsentRecord.granted.is_(True),
            ConsentRecord.purpose.in_(["MODULE_B_ANONYMIZED_ANALYTICS", "ALL_GOVERNANCE_ANALYTICS"]),
        )
        .all()
    }
    eligible_complaints = 0
    excluded_by_consent = 0
    seen_complaint_keys: Set[str] = set()

    for g in grievances:
        g_src = (g.source_classification or "CONSENTED_CITIZEN_DATA").upper()
        if g_src == "CONSENTED_CITIZEN_DATA":
            if (g.status or "").strip().lower() == "draft" or not g.is_anonymized_consented:
                excluded_by_consent += 1
                continue
            if not g.consent_id or g.consent_id not in active_consent_ids:
                excluded_by_consent += 1
                continue

        dedup_k = (
            (g.acknowledgment_number or "").strip().lower()
            or f"{g.import_id or 'live'}:{(g.subject or '')[:40].lower()}:{hashlib.sha256((g.grievance_text or '').encode('utf-8')).hexdigest()[:12]}"
        )
        if dedup_k in seen_complaint_keys:
            continue
        seen_complaint_keys.add(dedup_k)
        eligible_complaints += 1

    if breach_den > 0:
        cd_raw = round((eligible_complaints / breach_den) * 1000.0, 2)
        cd_norm = normalize_indicator_value(
            "complaint_density", cd_raw, normalization_profile=norm_profile, config_version=cfg_ver
        )["normalized_score"]
        cd_status = "AVAILABLE"
    elif excluded_by_consent > 0 and len(transactions) == 0:
        cd_raw = None
        cd_norm = None
        cd_status = "EXCLUDED_BY_CONSENT"
    else:
        cd_raw = None
        cd_norm = None
        cd_status = "MISSING_DENOMINATOR"

    # --- Indicator 3: RTI Transparency Patterns (%) ---
    eligible_rtis = 0
    transparency_rtis = 0
    seen_rti_keys: Set[str] = set()
    for r in rtis:
        r_src = (r.source_classification or "CONSENTED_CITIZEN_DATA").upper()
        if (r.status or "").strip().lower() == "draft" and r_src == "CONSENTED_CITIZEN_DATA":
            continue
        r_dedup = (
            (r.acknowledgment_number or "").strip().lower()
            or f"{r.import_id or 'live'}:{(r.subject or '')[:40].lower()}:{hashlib.sha256((r.generated_rti or '').encode('utf-8')).hexdigest()[:12]}"
        )
        if r_dedup in seen_rti_keys:
            continue
        seen_rti_keys.add(r_dedup)
        eligible_rtis += 1
        cat, prov = classify_rti_transparency_intent(r.subject, r.generated_rti, r.rti_category)
        if r.rti_category != cat:
            r.rti_category = cat
            r.classification_provenance = prov
        if cat in TRANSPARENCY_RTI_CATEGORIES:
            transparency_rtis += 1

    if eligible_rtis >= MIN_RTI_SAMPLE:
        rti_raw = round((transparency_rtis / eligible_rtis) * 100.0, 2)
        rti_norm = normalize_indicator_value(
            "rti_pattern", rti_raw, normalization_profile=norm_profile, config_version=cfg_ver
        )["normalized_score"]
        rti_status = "AVAILABLE"
    elif eligible_rtis > 0:
        rti_raw = None
        rti_norm = None
        rti_status = "INSUFFICIENT_SAMPLE"
    else:
        rti_raw = None
        rti_norm = None
        rti_status = "MISSING_SOURCE"

    # --- Indicator 4: Digitization Gap (%) ---
    dig_manual_weighted = 0.0
    dig_partial_count = 0
    dig_total_applicable = 0
    dig_status = "MISSING_SOURCE"
    dig_raw: Optional[float] = None
    dig_norm: Optional[float] = None

    if workflow_def:
        try:
            stage_map = json.loads(workflow_def.stage_digitization_json or "{}")
        except Exception:
            stage_map = {}
        if stage_map:
            for st_name, st_mode in stage_map.items():
                mode_up = str(st_mode or "UNKNOWN").strip().upper()
                if mode_up in {"NOT_APPLICABLE", "UNKNOWN", ""}:
                    continue  # Never assume missing status is manual
                dig_total_applicable += 1
                if mode_up == "MANUAL":
                    dig_manual_weighted += 1.0
                elif mode_up == "PARTIAL":
                    dig_manual_weighted += partial_weight
                    dig_partial_count += 1
            if dig_total_applicable > 0:
                dig_raw = round((dig_manual_weighted / dig_total_applicable) * 100.0, 2)
                dig_norm = normalize_indicator_value(
                    "digitization_gap", dig_raw, normalization_profile=norm_profile, config_version=cfg_ver
                )["normalized_score"]
                dig_status = "AVAILABLE"
            else:
                dig_status = "NOT_APPLICABLE"

    # --- Indicator 5: Processing-Time Variance (CV = StdDev / Mean * 100, + IQR & outliers) ---
    var_cv: Optional[float] = None
    var_mean: Optional[float] = None
    var_std: Optional[float] = None
    var_iqr: Optional[float] = None
    var_outliers = 0
    var_norm: Optional[float] = None

    n_comp = len(completed_durations)
    if n_comp >= MIN_VARIANCE_SAMPLE:
        var_mean = round(sum(completed_durations) / n_comp, 3)
        sq = sum((x - var_mean) ** 2 for x in completed_durations)
        var_std = round(math.sqrt(sq / (n_comp - 1)), 3)
        sorted_d = sorted(completed_durations)
        q1 = _compute_quantile(sorted_d, 0.25)
        q3 = _compute_quantile(sorted_d, 0.75)
        var_iqr = round(q3 - q1, 3)
        upper_fence = q3 + 1.5 * var_iqr
        var_outliers = sum(1 for x in sorted_d if x > upper_fence)
        var_cv = 0.0 if var_mean <= 0 else round((var_std / var_mean) * 100.0, 2)
        var_norm = normalize_indicator_value(
            "processing_variance", var_cv, normalization_profile=norm_profile, config_version=cfg_ver
        )["normalized_score"]
        var_status = "AVAILABLE"
    elif n_comp > 0:
        var_status = "INSUFFICIENT_SAMPLE"
    else:
        var_status = "MISSING_SOURCE"

    weights = config.get("weights", {})
    present_weight = 0.0
    for k, score_val in [
        ("breach_rate", breach_norm),
        ("complaint_density", cd_norm),
        ("rti_pattern", rti_norm),
        ("digitization_gap", dig_norm),
        ("processing_variance", var_norm),
    ]:
        if score_val is not None:
            present_weight += float(weights.get(k, 0.0))

    return {
        "department": office.department_name,
        "district": office.district,
        "office_name": office.office_name,
        "office_code": office.office_code,
        "office_id": office.office_id,
        "service_name": service_name,
        "service_code": service_code,
        "period_label": period_label,
        "sample_size": breach_den if breach_den > 0 else len(transactions),
        "is_demo_data": source_classification == "SYNTHETIC_DEMONSTRATION",
        "source_classification": source_classification,
        "source_dataset_ids_json": json.dumps(sorted(set(dataset_ids))),
        "config_version": cfg_ver,
        "breach_rate_score": breach_norm,
        "breach_numerator": breach_num if breach_den > 0 else None,
        "breach_denominator": breach_den if breach_den > 0 else None,
        "breach_excluded_count": breach_excluded,
        "breach_raw_rate": breach_raw,
        "breach_status": breach_status,
        "complaint_density_score": cd_norm,
        "complaint_numerator": eligible_complaints if breach_den > 0 else None,
        "complaint_denominator": breach_den if breach_den > 0 else None,
        "complaint_raw_density": cd_raw,
        "complaint_status": cd_status,
        "rti_pattern_score": rti_norm,
        "rti_numerator": transparency_rtis if eligible_rtis >= MIN_RTI_SAMPLE else None,
        "rti_denominator": eligible_rtis if eligible_rtis > 0 else None,
        "rti_raw_share": rti_raw,
        "rti_status": rti_status,
        "digitization_gap_score": dig_norm,
        "digitization_manual_count": round(dig_manual_weighted, 2) if dig_total_applicable > 0 else None,
        "digitization_partial_count": dig_partial_count if dig_total_applicable > 0 else None,
        "digitization_total_stages": dig_total_applicable if dig_total_applicable > 0 else None,
        "digitization_raw_gap": dig_raw,
        "digitization_status": dig_status,
        "processing_variance_score": var_norm,
        "variance_raw_cv": var_cv,
        "variance_mean_days": var_mean,
        "variance_std_days": var_std,
        "variance_iqr_days": var_iqr,
        "variance_sample_size": n_comp,
        "variance_outlier_count": var_outliers,
        "variance_status": var_status,
        "evidence_coverage_pct": round(present_weight * 100.0, 1),
        "holiday_calendar_verified": hols_verified,
        "excluded_by_consent": excluded_by_consent,
        "invalid_durations_count": invalid_durations,
        "median_days": round(median(completed_durations), 2) if completed_durations else None,
    }


def _compute_input_signature(
    db: Session,
    period_label: str,
    source_classification: str,
    config_version: str,
) -> str:
    """Compute content-aware SHA-256 signature detecting field edits even when row counts stay identical."""
    h = hashlib.sha256()
    h.update(f"{period_label}|{source_classification}|{config_version}|".encode("utf-8"))

    # 1. Transactions content digest (completion dates, SLA, durations, breach flags, statuses)
    tx_rows = (
        db.query(
            ServiceTransaction.transaction_id,
            ServiceTransaction.applicable_deadline_days,
            ServiceTransaction.completion_date,
            ServiceTransaction.processing_duration_days,
            ServiceTransaction.sla_breached,
            ServiceTransaction.application_status,
            ServiceTransaction.import_id,
        )
        .filter(ServiceTransaction.source_classification == source_classification)
        .order_by(ServiceTransaction.transaction_id.asc())
        .all()
    )
    h.update(f"tx={len(tx_rows)}:".encode("utf-8"))
    for row in tx_rows:
        h.update(f"{row[0]}:{row[1]}:{row[2]}:{row[3]}:{row[4]}:{row[5]}:{row[6]};".encode("utf-8"))

    # 2. Grievances content digest (categories, consent flags, consent links, statuses)
    grv_rows = (
        db.query(
            Grievance.grievance_id,
            Grievance.complaint_category,
            Grievance.status,
            Grievance.is_anonymized_consented,
            Grievance.consent_id,
            Grievance.subject,
        )
        .filter(Grievance.source_classification == source_classification)
        .order_by(Grievance.grievance_id.asc())
        .all()
    )
    h.update(f"|grv={len(grv_rows)}:".encode("utf-8"))
    for row in grv_rows:
        h.update(f"{row[0]}:{row[1]}:{row[2]}:{row[3]}:{row[4]}:{row[5]};".encode("utf-8"))

    # 3. RTI requests content digest (classifications, subjects, statuses)
    rti_rows = (
        db.query(
            RtiRequest.rti_id,
            RtiRequest.rti_category,
            RtiRequest.classification_provenance,
            RtiRequest.status,
            RtiRequest.subject,
        )
        .filter(RtiRequest.source_classification == source_classification)
        .order_by(RtiRequest.rti_id.asc())
        .all()
    )
    h.update(f"|rti={len(rti_rows)}:".encode("utf-8"))
    for row in rti_rows:
        h.update(f"{row[0]}:{row[1]}:{row[2]}:{row[3]}:{row[4]};".encode("utf-8"))

    # 4. Workflows, verified holidays, SLA services, dataset versions & active consents
    wf_rows = (
        db.query(
            WorkflowDefinition.workflow_id,
            WorkflowDefinition.workflow_version,
            WorkflowDefinition.stage_digitization_json,
        )
        .filter(WorkflowDefinition.source_classification == source_classification)
        .order_by(WorkflowDefinition.workflow_id.asc())
        .all()
    )
    for row in wf_rows:
        h.update(f"|wf:{row[0]}:{row[1]}:{row[2]}".encode("utf-8"))

    svc_rows = db.query(Service.service_id, Service.sakala_deadline_days).order_by(Service.service_id.asc()).all()
    for row in svc_rows:
        h.update(f"|svc:{row[0]}:{row[1]}".encode("utf-8"))

    from app.models import DatasetImport, HolidayCalendar
    hol_rows = (
        db.query(HolidayCalendar.holiday_id, HolidayCalendar.holiday_date, HolidayCalendar.verification_status)
        .filter(HolidayCalendar.verification_status == "VERIFIED")
        .order_by(HolidayCalendar.holiday_id.asc())
        .all()
    )
    for row in hol_rows:
        h.update(f"|hol:{row[0]}:{row[1]}:{row[2]}".encode("utf-8"))

    con_rows = (
        db.query(ConsentRecord.consent_id, ConsentRecord.granted, ConsentRecord.withdrawn_at)
        .order_by(ConsentRecord.consent_id.asc())
        .all()
    )
    for row in con_rows:
        h.update(f"|con:{row[0]}:{row[1]}:{row[2]}".encode("utf-8"))

    imp_rows = (
        db.query(DatasetImport.import_id, DatasetImport.dataset_version, DatasetImport.import_status)
        .filter(DatasetImport.source_classification == source_classification)
        .order_by(DatasetImport.import_id.asc())
        .all()
    )
    for row in imp_rows:
        h.update(f"|imp:{row[0]}:{row[1]}:{row[2]}".encode("utf-8"))

    return h.hexdigest()


def recalculate_transparency_indicators(
    db: Session,
    *,
    period_label: str = "2026-Q4",
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
    trigger_source: str = "MANUAL_RECALCULATE",
    triggered_by: Optional[int] = None,
    force: bool = False,
) -> Dict[str, Any]:
    """Derive Office x Service TransparencyIndicator rows idempotently from raw datasets."""
    p_start, p_end, norm_period = parse_period_bounds(period_label)
    config = get_active_scoring_config(db)
    cfg_ver = config["config_version"]

    sig = _compute_input_signature(db, norm_period, source_classification, cfg_ver)
    if not force:
        prev_run = (
            db.query(TransparencyCalculationRun)
            .filter(
                TransparencyCalculationRun.input_signature == sig,
                TransparencyCalculationRun.period_label == norm_period,
                TransparencyCalculationRun.source_classification == source_classification,
                TransparencyCalculationRun.status == "COMPLETED",
            )
            .order_by(TransparencyCalculationRun.run_id.desc())
            .first()
        )
        if prev_run:
            return {
                "status": "SKIPPED_IDEMPOTENT",
                "run_uuid": prev_run.run_uuid,
                "period_label": norm_period,
                "source_classification": source_classification,
                "config_version": cfg_ver,
                "groups_computed": prev_run.groups_computed,
                "records_evaluated": prev_run.records_evaluated,
                "message": "Underlying data and scoring configuration unchanged since last completed run.",
            }

    run_uuid = f"RUN-{uuid.uuid4().hex[:12].upper()}"
    run_row = TransparencyCalculationRun(
        run_uuid=run_uuid,
        input_signature=sig,
        trigger_source=trigger_source,
        period_label=norm_period,
        source_classification=source_classification,
        config_version=cfg_ver,
        status="RUNNING",
        triggered_by=triggered_by,
        started_at=datetime.now(timezone.utc),
    )
    db.add(run_row)
    db.flush()

    try:
        offices = db.query(Office).filter(Office.source_classification == source_classification).all()
        if not offices and source_classification == "CONSENTED_CITIZEN_DATA":
            offices = db.query(Office).all()
        office_by_id = {o.office_id: o for o in offices}
        office_by_code = {o.office_code: o for o in offices if o.office_code}

        services = db.query(Service).all()
        svc_by_id = {s.service_id: s for s in services}

        # Filter transactions cleanly by source_classification and reporting period
        all_txns = (
            db.query(ServiceTransaction)
            .filter(ServiceTransaction.source_classification == source_classification)
            .all()
        )
        period_txns: List[ServiceTransaction] = []
        for tx in all_txns:
            d = _to_ist_date(tx.application_date)
            if d and p_start <= d <= p_end:
                period_txns.append(tx)

        # Match grievances & RTIs strictly within source_classification & period
        all_grvs = (
            db.query(Grievance)
            .filter(Grievance.source_classification == source_classification)
            .all()
        )
        period_grvs: List[Grievance] = []
        for g in all_grvs:
            d = _to_ist_date(g.submitted_at) or _to_ist_date(g.created_at)
            if d and p_start <= d <= p_end:
                period_grvs.append(g)

        all_rtis = (
            db.query(RtiRequest)
            .filter(RtiRequest.source_classification == source_classification)
            .all()
        )
        period_rtis: List[RtiRequest] = []
        for r in all_rtis:
            d = _to_ist_date(r.submitted_at) or _to_ist_date(r.created_at)
            if d and p_start <= d <= p_end:
                period_rtis.append(r)

        workflows = (
            db.query(WorkflowDefinition)
            .filter(WorkflowDefinition.source_classification == source_classification)
            .all()
        )
        wf_by_service: Dict[str, WorkflowDefinition] = {}
        for w in workflows:
            wf_by_service[w.service_name.lower()] = w
            if w.service_id and w.service_id in svc_by_id:
                wf_by_service[svc_by_id[w.service_id].service_name.lower()] = w

        # Preserve any manually imported digitization_coverage baseline rows (with import_id)
        existing_dig_rows = (
            db.query(TransparencyIndicator)
            .filter(
                TransparencyIndicator.period_label == norm_period,
                TransparencyIndicator.source_classification == source_classification,
                TransparencyIndicator.import_id.isnot(None),
                TransparencyIndicator.digitization_gap_score.isnot(None),
            )
            .all()
        )
        dig_import_map: Dict[Tuple[str, str], float] = {
            (r.office_name.lower(), r.service_name.lower()): float(r.digitization_gap_score)
            for r in existing_dig_rows
        }

        years = set(range(p_start.year, p_end.year + 1))
        hols_map, hols_verified = load_verified_holidays(db, years, region="Karnataka")
        hol_dates = set(hols_map.keys()) if hols_verified else set()

        # Group by Office x Service
        grouped_txns: Dict[Tuple[int, str], List[ServiceTransaction]] = defaultdict(list)
        service_code_lookup: Dict[Tuple[int, str], Optional[str]] = {}
        service_obj_lookup: Dict[Tuple[int, str], Optional[Service]] = {}

        for tx in period_txns:
            off = office_by_id.get(tx.office_id) or office_by_code.get(tx.office_code or "")
            if not off:
                continue
            svc_obj = svc_by_id.get(tx.service_id) if tx.service_id else None
            svc_label = (
                svc_obj.service_name.split(" (")[0].strip()
                if svc_obj
                else (tx.service_code or "General Service")
            )
            key = (off.office_id, svc_label)
            grouped_txns[key].append(tx)
            service_code_lookup[key] = tx.service_code
            service_obj_lookup[key] = svc_obj

        grouped_grvs: Dict[Tuple[int, str], List[Grievance]] = defaultdict(list)
        for g in period_grvs:
            off = office_by_id.get(g.office_id) or office_by_code.get(g.office_code or "")
            if not off:
                continue
            svc_obj = svc_by_id.get(g.service_id) if g.service_id else None
            svc_label = svc_obj.service_name.split(" (")[0].strip() if svc_obj else (g.subject or "General Service")
            # Match to closest existing service bucket for that office or keep explicit
            matched_key = next((k for k in grouped_txns if k[0] == off.office_id and (k[1].lower() in svc_label.lower() or svc_label.lower() in k[1].lower())), (off.office_id, svc_label))
            grouped_grvs[matched_key].append(g)

        grouped_rtis: Dict[Tuple[int, str], List[RtiRequest]] = defaultdict(list)
        for r in period_rtis:
            off = office_by_id.get(r.office_id) or office_by_code.get(r.office_code or "")
            if not off:
                continue
            subj_l = (r.subject or "").lower()
            matched_key = next((k for k in grouped_txns if k[0] == off.office_id and k[1].lower() in subj_l), None)
            if not matched_key:
                # Attach to office's primary service or general bucket
                office_keys = [k for k in grouped_txns if k[0] == off.office_id]
                matched_key = office_keys[0] if office_keys else (off.office_id, r.department or "General Service")
            grouped_rtis[matched_key].append(r)

        all_keys = sorted(set(grouped_txns.keys()) | set(grouped_grvs.keys()) | set(grouped_rtis.keys()))

        if all_keys:
            # Remove prior raw-computed (import_id IS NULL) rows ONLY for this exact (period_label, source_classification)
            (
                db.query(TransparencyIndicator)
                .filter(
                    TransparencyIndicator.period_label == norm_period,
                    TransparencyIndicator.source_classification == source_classification,
                    TransparencyIndicator.import_id.is_(None),
                )
                .delete(synchronize_session=False)
            )
            (
                db.query(TransparencyRecommendation)
                .filter(
                    TransparencyRecommendation.period_label == norm_period,
                    TransparencyRecommendation.source_classification == source_classification,
                )
                .delete(synchronize_session=False)
            )

        created_indicators = 0
        for key in all_keys:
            off_id, svc_label = key
            off = office_by_id.get(off_id)
            if not off:
                continue
            txs = grouped_txns.get(key, [])
            grvs = grouped_grvs.get(key, [])
            rtis_list = grouped_rtis.get(key, [])
            ds_ids = [t.import_id for t in txs if t.import_id] + [g.import_id for g in grvs if g.import_id] + [r.import_id for r in rtis_list if r.import_id]

            wf = wf_by_service.get(svc_label.lower())
            if not wf and service_code_lookup.get(key):
                wf = next((w for w in workflows if service_code_lookup[key] in (w.workflow_code or "")), None)

            metrics = compute_indicators_for_bucket(
                db,
                office=off,
                service_name=svc_label,
                service_code=service_code_lookup.get(key),
                service_obj=service_obj_lookup.get(key),
                transactions=txs,
                grievances=grvs,
                rtis=rtis_list,
                workflow_def=wf,
                period_label=norm_period,
                period_end=p_end,
                source_classification=source_classification,
                config=config,
                verified_hol_dates=hol_dates,
                hols_verified=hols_verified,
                dataset_ids=ds_ids,
            )

            # Fallback to imported digitization_coverage table if workflow_def lacked stage map
            if metrics["digitization_gap_score"] is None:
                imp_dig = dig_import_map.get((off.office_name.lower(), svc_label.lower()))
                if imp_dig is not None:
                    metrics["digitization_gap_score"] = round(max(0.0, min(100.0, imp_dig)), 2)
                    metrics["digitization_raw_gap"] = metrics["digitization_gap_score"]
                    metrics["digitization_status"] = "AVAILABLE"

            ind_row = TransparencyIndicator(
                department=metrics["department"],
                district=metrics["district"],
                office_name=metrics["office_name"],
                office_code=metrics["office_code"],
                office_id=metrics["office_id"],
                service_name=metrics["service_name"],
                service_code=metrics["service_code"],
                period_label=norm_period,
                breach_rate_score=metrics["breach_rate_score"],
                complaint_density_score=metrics["complaint_density_score"],
                rti_pattern_score=metrics["rti_pattern_score"],
                digitization_gap_score=metrics["digitization_gap_score"],
                processing_variance_score=metrics["processing_variance_score"],
                sample_size=metrics["sample_size"],
                is_demo_data=metrics["is_demo_data"],
                source_classification=source_classification,
                import_id=None,
                source_dataset_ids_json=metrics["source_dataset_ids_json"],
                config_version=cfg_ver,
                breach_numerator=metrics["breach_numerator"],
                breach_denominator=metrics["breach_denominator"],
                breach_excluded_count=metrics["breach_excluded_count"],
                breach_raw_rate=metrics["breach_raw_rate"],
                breach_status=metrics["breach_status"],
                complaint_numerator=metrics["complaint_numerator"],
                complaint_denominator=metrics["complaint_denominator"],
                complaint_raw_density=metrics["complaint_raw_density"],
                complaint_status=metrics["complaint_status"],
                rti_numerator=metrics["rti_numerator"],
                rti_denominator=metrics["rti_denominator"],
                rti_raw_share=metrics["rti_raw_share"],
                rti_status=metrics["rti_status"],
                digitization_manual_count=metrics["digitization_manual_count"],
                digitization_partial_count=metrics["digitization_partial_count"],
                digitization_total_stages=metrics["digitization_total_stages"],
                digitization_raw_gap=metrics["digitization_raw_gap"],
                digitization_status=metrics["digitization_status"],
                variance_raw_cv=metrics["variance_raw_cv"],
                variance_mean_days=metrics["variance_mean_days"],
                variance_std_days=metrics["variance_std_days"],
                variance_iqr_days=metrics["variance_iqr_days"],
                variance_sample_size=metrics["variance_sample_size"],
                variance_outlier_count=metrics["variance_outlier_count"],
                variance_status=metrics["variance_status"],
                evidence_coverage_pct=metrics["evidence_coverage_pct"],
                calculated_at=datetime.now(timezone.utc),
            )
            db.add(ind_row)
            created_indicators += 1

            # Store evidence-based recommendations when indicator exceeds threshold
            if metrics["breach_rate_score"] is not None and metrics["breach_rate_score"] >= 45.0:
                db.add(TransparencyRecommendation(
                    run_id=run_row.run_id,
                    office_name=off.office_name,
                    service_name=svc_label,
                    department=off.department_name,
                    district=off.district,
                    period_label=norm_period,
                    source_classification=source_classification,
                    title=f"Review excessive processing delays in {svc_label}",
                    supporting_indicator="breach_rate",
                    supporting_evidence=f"Breach rate {metrics['breach_raw_rate']}% ({metrics['breach_numerator']}/{metrics['breach_denominator']} eligible transactions, normalized {metrics['breach_rate_score']}/100).",
                    priority="High" if metrics["breach_rate_score"] >= 65 else "Moderate",
                    expected_objective="Reduce Sakala statutory SLA exceedances through queue triage and deadline alerts.",
                    data_limitations=f"Derived from {source_classification}; excludes {metrics['breach_excluded_count']} unverified/invalid/duplicate rows.",
                    cost_comparison_note="Qualitative prioritization only (verified implementation cost data unavailable).",
                ))
            if metrics["digitization_gap_score"] is not None and metrics["digitization_gap_score"] >= 40.0:
                db.add(TransparencyRecommendation(
                    run_id=run_row.run_id,
                    office_name=off.office_name,
                    service_name=svc_label,
                    department=off.department_name,
                    district=off.district,
                    period_label=norm_period,
                    source_classification=source_classification,
                    title=f"Digitize manual verification stages for {svc_label}",
                    supporting_indicator="digitization_gap",
                    supporting_evidence=f"Manual stage gap {metrics['digitization_raw_gap']}% across {metrics['digitization_total_stages']} applicable workflow stages.",
                    priority="High" if metrics["digitization_gap_score"] >= 60 else "Moderate",
                    expected_objective="Improve end-to-end digital tracking and reduce manual paper handoffs.",
                    data_limitations="Based on approved workflow stage definitions; does not assert live Seva Sindhu integration.",
                    cost_comparison_note="Qualitative prioritization only (verified implementation cost data unavailable).",
                ))
            if metrics["rti_pattern_score"] is not None and metrics["rti_pattern_score"] >= 50.0:
                db.add(TransparencyRecommendation(
                    run_id=run_row.run_id,
                    office_name=off.office_name,
                    service_name=svc_label,
                    department=off.department_name,
                    district=off.district,
                    period_label=norm_period,
                    source_classification=source_classification,
                    title=f"Improve proactive application-status visibility & citizen communication",
                    supporting_indicator="rti_pattern",
                    supporting_evidence=f"{metrics['rti_numerator']}/{metrics['rti_denominator']} ({metrics['rti_raw_share']}%) RTIs requested file status, delay reasons, or procedural clarity.",
                    priority="Moderate",
                    expected_objective="Publish clearer stage status and procedural documentation to reduce status-seeking information demand.",
                    data_limitations="Measures citizen information-access demand, not administrative wrongdoing.",
                    cost_comparison_note="Qualitative prioritization only.",
                ))

        db.flush()
        run_row.input_signature = _compute_input_signature(db, norm_period, source_classification, cfg_ver)
        run_row.status = "COMPLETED"
        run_row.records_evaluated = len(period_txns) + len(period_grvs) + len(period_rtis)
        run_row.groups_computed = created_indicators
        run_row.completed_at = datetime.now(timezone.utc)
        db.add(AuditLog(user_id=triggered_by, action=f"TRANSPARENCY_RECALC:{norm_period}:{source_classification}:{created_indicators}"))
        db.commit()

        return {
            "status": "COMPLETED",
            "run_uuid": run_uuid,
            "period_label": norm_period,
            "source_classification": source_classification,
            "config_version": cfg_ver,
            "records_evaluated": run_row.records_evaluated,
            "groups_computed": created_indicators,
            "holiday_calendar_verified": hols_verified,
        }
    except Exception as exc:
        db.rollback()
        run_row.status = "FAILED"
        run_row.error_message = str(exc)[:400]
        run_row.completed_at = datetime.now(timezone.utc)
        db.add(run_row)
        db.commit()
        raise


def trigger_safe_recalculation(
    db: Session,
    *,
    trigger_source: str,
    period_label: str = "2026-Q4",
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
    triggered_by: Optional[int] = None,
    force: bool = False,
) -> Optional[Dict[str, Any]]:
    """Non-blocking wrapper for controlled indicator recalculation hooks."""
    try:
        res = recalculate_transparency_indicators(
            db,
            period_label=period_label,
            source_classification=source_classification,
            trigger_source=trigger_source,
            triggered_by=triggered_by,
            force=force,
        )
        from app.governance.assessment import invalidate_cross_module_cache
        invalidate_cross_module_cache(db, reason=f"Indicator recalculation: {trigger_source}", actor_id=triggered_by)
        return res
    except Exception:
        return None
