"""Phase 7 File Journey Reconstruction, Dwell-Time Engine, Queue/FIFO & Conformance Checking."""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, time, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import HolidayCalendar, WorkflowDefinition, WorkflowEvent

logger = logging.getLogger(__name__)
IST = ZoneInfo("Asia/Kolkata")


def _jload(raw: Optional[str], default: Any) -> Any:
    if raw is None:
        return default
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return default


def parse_ist_datetime(ts_str: Optional[str]) -> Optional[datetime]:
    """Parse ISO-8601 date or datetime string into timezone-aware Asia/Kolkata datetime."""
    if not ts_str:
        return None
    s = str(ts_str).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        if len(s) == 10 and s[4] == "-" and s[7] == "-":
            d = date.fromisoformat(s)
            return datetime.combine(d, time(9, 0, 0), tzinfo=IST)
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=IST)
        return dt.astimezone(IST)
    except Exception:
        return None


def quarter_from_dt(dt: Optional[datetime]) -> str:
    if not dt:
        return "2026-Q4"
    q = ((dt.month - 1) // 3) + 1
    return f"{dt.year}-Q{q}"


def count_working_days_between(
    start_dt: datetime,
    end_dt: datetime,
    verified_holidays: Set[date],
    *,
    working_day_rule: str = "CALENDAR_DAYS",
) -> Tuple[float, str]:
    """
    Calculate fractional calendar days or verified Karnataka working days between two IST datetimes.
    Does not fabricate public holidays if unverified.
    """
    total_seconds = max(0.0, (end_dt - start_dt).total_seconds())
    cal_days = round(total_seconds / 86400.0, 4)
    if working_day_rule != "KARNATAKA_GOVT_WORKING_DAYS":
        return cal_days, "CALENDAR_DAYS"

    if end_dt <= start_dt:
        return 0.0, "KARNATAKA_GOVT_WORKING_DAYS"

    start_d = start_dt.date()
    end_d = end_dt.date()
    if start_d == end_d:
        if start_d.weekday() == 6 or start_d in verified_holidays:
            return 0.0, "KARNATAKA_GOVT_WORKING_DAYS"
        return cal_days, "KARNATAKA_GOVT_WORKING_DAYS"

    full_days = 0
    cur = start_d + timedelta(days=1)
    while cur <= end_d:
        # Sunday is weekly non-working; 2nd & 4th Saturdays are non-working in Karnataka govt
        is_sun = cur.weekday() == 6
        is_2_4_sat = cur.weekday() == 5 and (((cur.day - 1) // 7) + 1 in (2, 4))
        if not is_sun and not is_2_4_sat and cur not in verified_holidays:
            full_days += 1
        cur += timedelta(days=1)
    return float(full_days), "KARNATAKA_GOVT_WORKING_DAYS"


def load_verified_holiday_dates(db: Session) -> Tuple[Set[date], bool]:
    rows = (
        db.query(HolidayCalendar.holiday_date)
        .filter(HolidayCalendar.verification_status == "VERIFIED")
        .all()
    )
    dates: Set[date] = set()
    for (ds,) in rows:
        try:
            dates.add(date.fromisoformat(str(ds)[:10]))
        except Exception:
            continue
    return dates, len(dates) > 0


def select_applicable_workflow(
    definitions: List[WorkflowDefinition],
    workflow_code: str,
    workflow_version: Optional[str],
    file_start_date: Optional[str],
) -> Optional[WorkflowDefinition]:
    """Match the exact workflow version active for the file (never retroactively applying newer rules)."""
    candidates = [d for d in definitions if d.workflow_code.strip().upper() == workflow_code.strip().upper()]
    if not candidates:
        return None
    if workflow_version:
        ver_matches = [d for d in candidates if (d.workflow_version or "1.0").strip() == workflow_version.strip()]
        if ver_matches:
            return ver_matches[0]
    if file_start_date:
        valid_hist = [
            d for d in candidates
            if (d.effective_date or "") <= file_start_date
            and (not d.superseded_date or file_start_date < d.superseded_date)
        ]
        if valid_hist:
            valid_hist.sort(key=lambda x: x.effective_date or "", reverse=True)
            return valid_hist[0]
    candidates.sort(key=lambda x: x.effective_date or "", reverse=True)
    return candidates[0]


def validate_and_filter_raw_events(
    events: List[WorkflowEvent],
) -> Tuple[List[WorkflowEvent], List[Dict[str, Any]]]:
    """
    Separate genuinely invalid/duplicate raw events from valid procedural deviations.
    Valid skipped/reordered observations are strictly preserved!
    """
    valid: List[WorkflowEvent] = []
    excluded: List[Dict[str, Any]] = []
    seen_uids: Set[str] = set()
    seen_keys: Set[Tuple[str, str, str, str]] = set()

    ordered = sorted(
        events,
        key=lambda e: (e.file_ref_pseudo or "", e.entry_timestamp or "", e.event_id or 0),
    )
    for ev in ordered:
        reason: Optional[str] = None
        en_dt = parse_ist_datetime(ev.entry_timestamp)
        ex_dt = parse_ist_datetime(ev.exit_timestamp) if ev.exit_timestamp else None
        ev_dt = parse_ist_datetime(ev.event_timestamp)

        if not (ev.file_ref_pseudo or "").strip():
            reason = "MISSING_FILE_ID"
        elif not en_dt or not ev_dt:
            reason = "INVALID_TIMESTAMP"
        elif ev.exit_timestamp and not ex_dt:
            reason = "INVALID_EXIT_TIMESTAMP"
        elif en_dt and ex_dt and ex_dt < en_dt:
            reason = "NEGATIVE_DURATION_EXIT_BEFORE_ENTRY"
        elif ev.event_uid and ev.event_uid in seen_uids:
            reason = "DUPLICATE_EVENT_UID"
        else:
            key = (
                ev.file_ref_pseudo.strip(),
                (ev.workflow_code or "").strip().upper(),
                (ev.stage_id or "").strip(),
                str(ev.entry_timestamp or "").strip(),
            )
            if key in seen_keys:
                reason = "DUPLICATE_EVENT_RECORD"
            else:
                seen_keys.add(key)

        if reason:
            excluded.append({
                "event_id": ev.event_id,
                "event_uid": ev.event_uid,
                "file_ref_pseudo": ev.file_ref_pseudo,
                "stage_id": ev.stage_id,
                "reason": reason,
            })
            continue

        if ev.event_uid:
            seen_uids.add(ev.event_uid)
        valid.append(ev)

    return valid, excluded


def _path_satisfies_mandatory(
    mandatory: List[str],
    observed_set: Set[str],
    alternative_paths: List[List[str]],
    conditional_stages: Dict[str, Any],
    priority_category: str,
) -> Tuple[bool, Set[str]]:
    """Evaluate mandatory coverage accounting for alternative paths & conditional stages."""
    applicable_mandatory: Set[str] = set()
    for st in mandatory:
        cond = conditional_stages.get(st)
        if isinstance(cond, dict):
            req_pri = cond.get("only_for_priorities")
            if req_pri and priority_category not in req_pri:
                continue
        applicable_mandatory.add(st)

    missing = applicable_mandatory - observed_set
    if not missing:
        return True, set()

    for alt in alternative_paths:
        alt_set = set(alt)
        if alt_set and alt_set.issubset(observed_set):
            # Approved alternative path completed cleanly
            return True, set()

    return False, missing


def reconstruct_file_journey(
    file_ref: str,
    file_events: List[WorkflowEvent],
    definitions: List[WorkflowDefinition],
    offices_map: Dict[str, Any],
    verified_holidays: Set[date],
    holidays_verified: bool,
    *,
    reporting_now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Reconstruct chronological journey, dwell breakdown, rework, transfers, parallel stages & conformance."""
    now_dt = reporting_now or datetime.now(IST)
    sorted_evs = sorted(
        file_events,
        key=lambda e: (
            parse_ist_datetime(e.entry_timestamp) or now_dt,
            e.stage_order if e.stage_order is not None else 9999,
            e.event_id or 0,
        ),
    )

    first_ev = sorted_evs[0]
    first_dt = parse_ist_datetime(first_ev.entry_timestamp) or now_dt
    wf_def = select_applicable_workflow(
        definitions,
        first_ev.workflow_code,
        first_ev.workflow_version,
        first_dt.date().isoformat(),
    )

    off_code = first_ev.office_code or ""
    off_obj = offices_map.get(off_code) or offices_map.get(first_ev.office_id)
    office_name = off_obj.office_name if off_obj else (f"Office {off_code}" if off_code else "Unspecified Office")
    office_type = off_obj.office_type if off_obj and off_obj.office_type else "Standard Office"
    department = first_ev.department or (off_obj.department_name if off_obj else "General Department")
    district = off_obj.district if off_obj else "Karnataka"
    service_name = (
        wf_def.service_name.split(" (")[0].strip()
        if wf_def
        else (first_ev.service_name or "General Service")
    )
    priority_category = (first_ev.priority_category or "NORMAL").upper()
    source_class = first_ev.source_classification or "SYNTHETIC_DEMONSTRATION"
    period_label = quarter_from_dt(first_dt)

    mandatory = _jload(wf_def.mandatory_stages_json, []) if wf_def else []
    optional = set(_jload(wf_def.optional_stages_json, [])) if wf_def else set()
    conditional_stages = _jload(wf_def.conditional_stages_json, {}) if wf_def else {}
    parallel_groups = _jload(wf_def.parallel_stages_json, []) if wf_def else []
    alternative_paths = _jload(wf_def.alternative_paths_json, []) if wf_def else []
    permitted = _jload(wf_def.permitted_transitions_json, {}) if wf_def else {}
    rework_loops = [tuple(x) for x in _jload(wf_def.rework_loops_json, []) if isinstance(x, list) and len(x) == 2] if wf_def else []
    approval_deps = _jload(wf_def.approval_dependencies_json, {}) if wf_def else {}
    discretionary_set = set(_jload(wf_def.discretionary_stages_json, [])) if wf_def else set()
    expected_durations = _jload(wf_def.expected_durations_json, {}) if wf_def else {}
    authorized_exceptions = set(_jload(wf_def.authorized_exceptions_json, [])) if wf_def else set()
    working_rule = (wf_def.working_day_rule or "CALENDAR_DAYS") if wf_def else "CALENDAR_DAYS"

    stage_visit_counts: Dict[str, int] = {}
    occurrences: List[Dict[str, Any]] = []
    total_active_days = 0.0
    has_active_ts = False
    total_assign_wait = 0.0
    total_queue_wait = 0.0
    has_queue_ts = False
    total_hold_days = 0.0
    citizen_hold_days = 0.0
    transfer_count = 0
    rework_count = 0
    pending_stages: List[str] = []
    timestamp_ambiguities: List[str] = []
    approved_exceptions_used: List[str] = []
    parallel_detected = False

    prev_occ: Optional[Dict[str, Any]] = None
    prev_ex_dt: Optional[datetime] = None

    for ev in sorted_evs:
        st_id = ev.stage_id.strip()
        visit_num = stage_visit_counts.get(st_id, 0) + 1
        stage_visit_counts[st_id] = visit_num

        en_dt = parse_ist_datetime(ev.entry_timestamp) or now_dt
        ex_dt = parse_ist_datetime(ev.exit_timestamp) if ev.exit_timestamp else None
        assign_dt = parse_ist_datetime(ev.assignment_timestamp) if ev.assignment_timestamp else None
        work_dt = parse_ist_datetime(ev.work_start_timestamp) if ev.work_start_timestamp else None
        comp_dt = parse_ist_datetime(ev.completion_timestamp) if ev.completion_timestamp else None

        is_pending = ex_dt is None
        eff_end = ex_dt if ex_dt is not None else now_dt
        dwell_days, day_mode = count_working_days_between(
            en_dt, eff_end, verified_holidays, working_day_rule=working_rule
        )

        # Wait & active breakdown ONLY when supporting timestamps genuinely exist
        assign_wait: Optional[float] = None
        if assign_dt and assign_dt >= en_dt:
            assign_wait = round((assign_dt - en_dt).total_seconds() / 86400.0, 4)
            total_assign_wait += assign_wait

        queue_wait: Optional[float] = None
        if work_dt:
            ref_q = assign_dt if (assign_dt and work_dt >= assign_dt) else en_dt
            if work_dt >= ref_q:
                queue_wait = round((work_dt - ref_q).total_seconds() / 86400.0, 4)
                total_queue_wait += queue_wait
                has_queue_ts = True

        active_proc: Optional[float] = None
        proc_end = comp_dt or ex_dt
        if work_dt and proc_end and proc_end >= work_dt:
            active_proc = round((proc_end - work_dt).total_seconds() / 86400.0, 4)
            total_active_days += active_proc
            has_active_ts = True

        is_hold = (ev.event_type == "STAGE_HOLD") or bool(ev.hold_reason) or bool(ev.hold_type)
        hold_d = dwell_days if is_hold else 0.0
        total_hold_days += hold_d
        if is_hold and (ev.hold_type or "").upper() == "CITIZEN_DEPENDENT":
            citizen_hold_days += hold_d

        if ev.transfer_to_desk or ev.event_type == "STAGE_TRANSFER":
            transfer_count += 1

        is_rework_step = visit_num > 1 or ev.event_type == "STAGE_REWORK" or bool(ev.rework_reason)
        rework_classification = None
        if is_rework_step:
            rework_count += 1
            prev_s_id = occurrences[-1]["stage_id"] if occurrences else st_id
            if (prev_s_id, st_id) in rework_loops:
                rework_classification = "LEGITIMATE_AUTHORIZED_REWORK"
            elif ev.exception_ref and (ev.exception_ref in authorized_exceptions or "APPROVED" in ev.exception_ref.upper()):
                rework_classification = "APPROVED_REVISIT"
            else:
                rework_classification = "UNUSUAL_REPEATED_PROCESSING" if visit_num >= 3 else "UNSCHEDULED_REVISIT"

        if ev.exception_ref:
            approved_exceptions_used.append(ev.exception_ref)

        # Detect true parallel overlap OR identical timestamps
        if prev_ex_dt and en_dt < prev_ex_dt:
            parallel_detected = True
        if prev_occ and prev_occ["entry_timestamp"] == ev.entry_timestamp:
            timestamp_ambiguities.append(f"{prev_occ['stage_id']}/{st_id}")

        if is_pending:
            pending_stages.append(st_id)

        exp_d = expected_durations.get(st_id)
        occ_obj = {
            "event_id": ev.event_id,
            "stage_id": st_id,
            "stage_name": ev.stage_name or st_id.replace("_", " ").title(),
            "occurrence_number": visit_num,
            "event_type": ev.event_type or "STAGE_TRANSITION",
            "entry_timestamp": ev.entry_timestamp,
            "exit_timestamp": ev.exit_timestamp,
            "assignment_timestamp": ev.assignment_timestamp,
            "work_start_timestamp": ev.work_start_timestamp,
            "is_pending": is_pending,
            "dwell_days": dwell_days,
            "day_counting_mode": day_mode,
            "assignment_wait_days": assign_wait,
            "queue_wait_days": queue_wait,
            "active_processing_days": active_proc,
            "is_hold": is_hold,
            "hold_type": ev.hold_type,
            "hold_reason": ev.hold_reason,
            "is_rework": is_rework_step,
            "rework_classification": rework_classification,
            "rework_reason": ev.rework_reason,
            "officer_role": ev.officer_role or "Desk Role Unspecified",
            "transfer_to_desk": ev.transfer_to_desk,
            "exception_ref": ev.exception_ref,
            "is_discretionary": st_id in discretionary_set,
            "expected_days": float(exp_d) if exp_d is not None else None,
        }
        occurrences.append(occ_obj)
        prev_occ = occ_obj
        if ex_dt and (prev_ex_dt is None or ex_dt > prev_ex_dt):
            prev_ex_dt = ex_dt

    # Journey span end: max exit timestamp if no pending stages, else reporting boundary
    ex_dts = [parse_ist_datetime(o["exit_timestamp"]) for o in occurrences if o["exit_timestamp"]]
    journey_end = now_dt if pending_stages or not ex_dts else max(ex_dts)
    total_elapsed, _ = count_working_days_between(
        first_dt, journey_end, verified_holidays, working_day_rule=working_rule
    )

    if pending_stages:
        completion_status = "PENDING_IN_STAGE"
    elif not occurrences:
        completion_status = "INCOMPLETE_LOG"
    else:
        completion_status = "COMPLETED"

    # Deterministic Conformance Checking against approved WorkflowDefinition
    observed_seq = [o["stage_id"] for o in occurrences]
    observed_set = set(observed_seq)

    conformance_findings: Dict[str, Any] = {
        "expected_mandatory_stages": mandatory,
        "observed_stages": observed_seq,
        "missing_mandatory_stages": [],
        "unexpected_stages": [],
        "disallowed_transitions": [],
        "reordered_stages": [],
        "unapproved_rework_loops": [],
        "approval_dependency_violations": [],
        "parallel_stages_used": parallel_detected,
        "approved_exceptions": sorted(set(approved_exceptions_used)),
        "timestamp_ambiguities": timestamp_ambiguities,
    }

    if not wf_def:
        conformance_status = "INSUFFICIENT_INFORMATION"
        dq_notes = "No matching WorkflowDefinition version found for workflow_code."
    else:
        known_stages = set(mandatory) | optional | set(conditional_stages.keys())
        for alt in alternative_paths:
            known_stages.update(alt)
        unexpected = sorted(s for s in observed_set if s not in known_stages)
        conformance_findings["unexpected_stages"] = unexpected

        # Transition & rework checks
        disallowed_trans: List[Dict[str, Any]] = []
        unapproved_rework: List[Dict[str, Any]] = []
        reordered_list: List[Dict[str, Any]] = []
        parallel_pairs: Set[Tuple[str, str]] = set()
        for grp in parallel_groups:
            if isinstance(grp, list) and len(grp) >= 2:
                for i in range(len(grp)):
                    for j in range(len(grp)):
                        if i != j:
                            parallel_pairs.add((grp[i], grp[j]))

        for idx in range(1, len(occurrences)):
            prev_s = occurrences[idx - 1]["stage_id"]
            curr_s = occurrences[idx]["stage_id"]
            exc = occurrences[idx]["exception_ref"]
            is_valid_exc = bool(exc and (exc in authorized_exceptions or "APPROVED" in exc.upper()))
            if curr_s == prev_s:
                if (prev_s, curr_s) not in rework_loops and not is_valid_exc:
                    # repeated stage within same step could be rework
                    pass
                continue
            if (prev_s, curr_s) in parallel_pairs:
                continue
            allowed_next = permitted.get(prev_s)
            if allowed_next is not None and curr_s not in allowed_next:
                if (prev_s, curr_s) in rework_loops:
                    continue
                if is_valid_exc:
                    continue
                # Check if mandatory order was reversed
                if prev_s in mandatory and curr_s in mandatory:
                    if mandatory.index(curr_s) < mandatory.index(prev_s):
                        if occurrences[idx]["is_rework"]:
                            unapproved_rework.append({"from": prev_s, "to": curr_s})
                        else:
                            reordered_list.append({
                                "expected_before": curr_s,
                                "observed_after": prev_s,
                                "reason": "Mandatory sequence order reversed without parallel/alternative/exception rule",
                            })
                        continue
                disallowed_trans.append({"from": prev_s, "to": curr_s})

        # Approval dependencies check
        dep_violations: List[Dict[str, Any]] = []
        seen_so_far: Set[str] = set()
        for o in occurrences:
            st = o["stage_id"]
            req_before = approval_deps.get(st, [])
            if req_before:
                missing_prereq = [p for p in req_before if p not in seen_so_far]
                is_valid_exc = bool(o["exception_ref"] and (o["exception_ref"] in authorized_exceptions or "APPROVED" in o["exception_ref"].upper()))
                if missing_prereq and not is_valid_exc:
                    dep_violations.append({"stage": st, "missing_prerequisites": missing_prereq})
            seen_so_far.add(st)

        # Mandatory stage omission check ONLY if log appears complete (not pending mid-flow, and >= 2 events or single non-start completion)
        is_log_potentially_incomplete = (completion_status == "PENDING_IN_STAGE") or (
            len(mandatory) >= 3 and len(occurrences) == 1 and occurrences[0]["stage_id"] == mandatory[0]
        )
        ok_mand, missing_mand = _path_satisfies_mandatory(
            mandatory, observed_set, alternative_paths, conditional_stages, priority_category
        )
        if not ok_mand and not is_log_potentially_incomplete:
            # Check whether an approved exception covers skipped mandatory step
            has_skip_exc = any(
                ex in authorized_exceptions or "SKIP" in ex.upper() or "APPROVED" in ex.upper()
                for ex in approved_exceptions_used
            )
            if not has_skip_exc:
                conformance_findings["missing_mandatory_stages"] = sorted(missing_mand)

        conformance_findings["disallowed_transitions"] = disallowed_trans
        conformance_findings["reordered_stages"] = reordered_list
        conformance_findings["unapproved_rework_loops"] = unapproved_rework
        conformance_findings["approval_dependency_violations"] = dep_violations

        has_deviation = bool(
            conformance_findings["missing_mandatory_stages"]
            or unexpected
            or disallowed_trans
            or reordered_list
            or unapproved_rework
            or dep_violations
        )
        if is_log_potentially_incomplete and not has_deviation:
            conformance_status = (
                "INCOMPLETE_EVENT_LOG"
                if (len(mandatory) >= 3 and len(occurrences) == 1 and completion_status != "PENDING_IN_STAGE")
                else "CONFORMANT"
            )
        elif has_deviation:
            conformance_status = "POTENTIAL_DEVIATION"
        elif approved_exceptions_used:
            conformance_status = "APPROVED_EXCEPTION"
        else:
            conformance_status = "CONFORMANT"

        dq_notes_parts: List[str] = []
        if working_rule == "KARNATAKA_GOVT_WORKING_DAYS" and not holidays_verified:
            dq_notes_parts.append("Verified Karnataka holiday calendar empty; working-day count excludes weekends only.")
        if not has_active_ts:
            dq_notes_parts.append("work_start_timestamp unavailable; active processing time separated as unavailable.")
        if timestamp_ambiguities:
            dq_notes_parts.append(f"Coincident timestamps detected at {', '.join(timestamp_ambiguities)}.")
        if is_log_potentially_incomplete and completion_status != "PENDING_IN_STAGE":
            dq_notes_parts.append("Event log terminates early before expected completion stage.")
        dq_notes = " ".join(dq_notes_parts) or None

    return {
        "file_ref_pseudo": file_ref,
        "workflow_code": first_ev.workflow_code,
        "workflow_version": (wf_def.workflow_version if wf_def else first_ev.workflow_version) or "1.0",
        "service_name": service_name,
        "office_code": off_code or None,
        "office_name": office_name,
        "office_type": office_type,
        "department": department,
        "district": district,
        "period_label": period_label,
        "source_classification": source_class,
        "priority_category": priority_category,
        "completion_status": completion_status,
        "conformance_status": conformance_status,
        "total_elapsed_days": round(total_elapsed, 4),
        "active_processing_days": round(total_active_days, 4) if has_active_ts else None,
        "queue_wait_days": round(total_queue_wait, 4) if has_queue_ts else None,
        "hold_days": round(total_hold_days, 4),
        "citizen_hold_days": round(citizen_hold_days, 4),
        "rework_count": rework_count,
        "transfer_count": transfer_count,
        "stage_occurrences": occurrences,
        "conformance_findings": conformance_findings,
        "data_quality_notes": dq_notes,
    }


def analyze_fifo_queues(
    journeys: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Compare arrival order vs processing-start order strictly within comparable queues
    (same service_name, workflow_code, workflow_version, office_name, stage_id, priority_category),
    excluding citizen-dependent holds & insufficient timestamps. Never mixes unrelated services.
    """
    queues: Dict[Tuple[str, str, str, str, str, str], List[Dict[str, Any]]] = {}
    missing_ts_items = 0
    excluded_priority_or_hold = 0

    for j in journeys:
        pri = (j.get("priority_category") or "NORMAL").upper()
        for occ in j["stage_occurrences"]:
            if occ.get("hold_type") == "CITIZEN_DEPENDENT" or occ.get("is_hold"):
                excluded_priority_or_hold += 1
                continue
            if pri in {"PRIORITY", "EMERGENCY", "STATUTORY_EXEMPT"}:
                excluded_priority_or_hold += 1
                continue
            if not occ.get("work_start_timestamp") or not occ.get("entry_timestamp"):
                missing_ts_items += 1
                continue
            en_dt = parse_ist_datetime(occ.get("assignment_timestamp") or occ.get("entry_timestamp"))
            wk_dt = parse_ist_datetime(occ.get("work_start_timestamp"))
            if not en_dt or not wk_dt:
                missing_ts_items += 1
                continue
            q_key = (
                j.get("service_name") or "General",
                j.get("workflow_code") or "WF",
                j.get("workflow_version") or "1.0",
                j["office_name"],
                occ["stage_id"],
                pri,
            )
            queues.setdefault(q_key, []).append({
                "file_ref_pseudo": j["file_ref_pseudo"],
                "arrival_ts": en_dt,
                "work_start_ts": wk_dt,
            })

    if not queues:
        return {
            "status": "INSUFFICIENT_INFORMATION",
            "queues_analyzed": 0,
            "potential_fifo_deviations": 0,
            "missing_queue_timestamps_count": missing_ts_items,
            "excluded_authorized_priority_or_holds": excluded_priority_or_hold,
            "findings": [],
            "limitation": "Reliable assignment/entry and work_start timestamps are required to check queue-order FIFO.",
        }

    findings: List[Dict[str, Any]] = []
    total_deviations = 0
    for (svc_name, wcode, wver, off_name, st_id, pri), items in sorted(queues.items()):
        if len(items) < 3:
            continue
        by_arrival = sorted(items, key=lambda x: x["arrival_ts"])
        by_work = sorted(items, key=lambda x: x["work_start_ts"])
        arrival_rank = {x["file_ref_pseudo"]: idx for idx, x in enumerate(by_arrival)}

        # Detect items started significantly out of arrival order (skipping >= 2 earlier NORMAL queued files)
        inversions = 0
        flagged_examples: List[str] = []
        for wk_idx, item in enumerate(by_work):
            arr_idx = arrival_rank[item["file_ref_pseudo"]]
            if arr_idx - wk_idx >= 2:
                inversions += 1
                if len(flagged_examples) < 4:
                    flagged_examples.append(item["file_ref_pseudo"])
        if inversions > 0:
            total_deviations += inversions
            findings.append({
                "service_name": svc_name,
                "workflow_code": wcode,
                "workflow_version": wver,
                "office_name": off_name,
                "stage_id": st_id,
                "priority_category": pri,
                "queue_sample_size": len(items),
                "out_of_order_starts": inversions,
                "deviation_rate_pct": round((inversions / len(items)) * 100.0, 2),
                "sample_file_refs": flagged_examples,
                "interpretation": "Potential FIFO queue-order deviation among peer NORMAL-priority items; verify manual reassignment or incomplete-document holds.",
            })

    return {
        "status": "COMPLETED",
        "queues_analyzed": len(queues),
        "potential_fifo_deviations": total_deviations,
        "missing_queue_timestamps_count": missing_ts_items,
        "excluded_authorized_priority_or_holds": excluded_priority_or_hold,
        "findings": sorted(findings, key=lambda x: x["out_of_order_starts"], reverse=True),
        "limitation": "Authorized EMERGENCY/PRIORITY/STATUTORY_EXEMPT queues and CITIZEN_DEPENDENT holds are excluded cleanly.",
    }
