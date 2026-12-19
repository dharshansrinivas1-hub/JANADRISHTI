"""Phase 7 Reproducible 20-Scenario Synthetic Workflow Dataset Generator (Raw Events Only)."""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import Department, Office, Service, WorkflowDefinition, WorkflowEvent

IST = ZoneInfo("Asia/Kolkata")


def seed_synthetic_workflow_bundle(
    db: Session,
    *,
    seed: int = 20261209,
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
) -> Dict[str, Any]:
    """
    Seed reproducible synthetic WorkflowDefinitions (v1.0 & v2.0 across 6 services) and ~560 synthetic
    files (~3,500+ raw WorkflowEvents) across 12 fictional offices cleanly separating known ground-truth
    evaluation labels from raw WorkflowEvent database columns.
    """
    existing = (
        db.query(WorkflowEvent)
        .filter(WorkflowEvent.source_classification == source_classification)
        .count()
    )
    if existing >= 3000:
        return {"already_seeded": True, "existing_events": existing}

    # Clear partial Phase 7 workflow demonstration fixtures cleanly if re-seeding
    db.query(WorkflowEvent).filter(WorkflowEvent.source_classification == source_classification).delete(synchronize_session=False)
    db.query(WorkflowDefinition).filter(WorkflowDefinition.source_classification == source_classification).delete(synchronize_session=False)
    db.flush()

    offices = db.query(Office).filter(Office.source_classification == source_classification).all()
    if len(offices) < 12:
        depts = {d.name: d.dept_id for d in db.query(Department).all()}
        demo_office_specs = [
            ("SYN-OFF-01", "Demo Taluk Office Bengaluru North (Synthetic)", "Revenue Department", "Bengaluru Demo", "Taluk Office"),
            ("SYN-OFF-02", "Demo Taluk Office Bengaluru South (Synthetic)", "Revenue Department", "Bengaluru Demo", "Taluk Office"),
            ("SYN-OFF-03", "Demo Nadakacheri Yelahanka (Synthetic)", "Revenue Department", "Bengaluru Demo", "Nadakacheri"),
            ("SYN-OFF-04", "Demo BBMP East Zonal Office (Synthetic)", "Municipal Administration", "Bengaluru Demo", "Urban Zonal"),
            ("SYN-OFF-05", "Demo ULB Municipal Office Mysuru (Synthetic)", "Municipal Administration", "Mysuru Demo", "Municipal Office"),
            ("SYN-OFF-06", "Demo Taluk Office Mysuru Rural (Synthetic)", "Revenue Department", "Mysuru Demo", "Taluk Office"),
            ("SYN-OFF-07", "Demo RTO Central Office Belagavi (Synthetic)", "Transport Department", "Belagavi Demo", "RTO Office"),
            ("SYN-OFF-08", "Demo RTO West Hubballi (Synthetic)", "Transport Department", "Dharwad Demo", "RTO Office"),
            ("SYN-OFF-09", "Demo Food & Civil Supplies Kalaburagi (Synthetic)", "Food & Civil Supplies", "Kalaburagi Demo", "District Office"),
            ("SYN-OFF-10", "Demo Taluk Office Mangaluru (Synthetic)", "Revenue Department", "Dakshina Kannada Demo", "Taluk Office"),
            ("SYN-OFF-11", "Demo Sub-Registrar Office Shivamogga (Synthetic)", "Stamps & Registration", "Shivamogga Demo", "Sub-Registrar"),
            ("SYN-OFF-12", "Demo Low-Volume Hill Office Kodagu (Synthetic)", "Revenue Department", "Kodagu Demo", "Taluk Office"),
        ]
        existing_codes = {o.office_code for o in db.query(Office).all()}
        for code, oname, dept, dist, otype in demo_office_specs:
            if code not in existing_codes:
                db.add(Office(
                    office_code=code,
                    office_name=oname,
                    department_id=depts.get(dept),
                    department_name=dept,
                    district=dist,
                    office_type=otype,
                    source_classification=source_classification,
                ))
        db.flush()
        offices = db.query(Office).filter(Office.source_classification == source_classification).all()

    services = {s.service_name.split(" (")[0].strip(): s.service_id for s in db.query(Service).all()}

    # Approved multi-version WorkflowDefinitions (historical v1.0 & active v2.0)
    wf_specs = [
        {
            "workflow_code": "WF-SYN-KHATA-V1",
            "service_name": "Khata Transfer",
            "workflow_version": "1.0",
            "effective_date": "2026-01-01",
            "superseded_date": "2026-09-30",
            "mandatory_stages": ["INTAKE", "DOC_VERIFY", "RI_INSPECTION", "TAHSILDAR_ORDER", "DISPATCH"],
            "optional_stages": ["CITIZEN_HOLD_RESPONSE", "LEGAL_OPINION"],
            "conditional_stages": {"EXTRA_SURVEY": {"only_for_priorities": ["COMPLEX"]}},
            "parallel_stages": [["DOC_VERIFY", "ONLINE_FEE_CHECK"]],
            "alternative_paths": [["INTAKE", "DOC_VERIFY", "FAST_TRACK_APPROVAL", "DISPATCH"]],
            "permitted_transitions": {
                "INTAKE": ["DOC_VERIFY", "ONLINE_FEE_CHECK"],
                "ONLINE_FEE_CHECK": ["DOC_VERIFY", "RI_INSPECTION"],
                "DOC_VERIFY": ["RI_INSPECTION", "CITIZEN_HOLD_RESPONSE", "FAST_TRACK_APPROVAL"],
                "CITIZEN_HOLD_RESPONSE": ["DOC_VERIFY", "RI_INSPECTION"],
                "RI_INSPECTION": ["TAHSILDAR_ORDER", "LEGAL_OPINION", "DOC_VERIFY"],
                "LEGAL_OPINION": ["TAHSILDAR_ORDER"],
                "FAST_TRACK_APPROVAL": ["DISPATCH"],
                "TAHSILDAR_ORDER": ["DISPATCH"],
                "DISPATCH": [],
            },
            "rework_loops": [["RI_INSPECTION", "DOC_VERIFY"]],
            "approval_dependencies": {"TAHSILDAR_ORDER": ["INTAKE", "RI_INSPECTION"], "DISPATCH": ["TAHSILDAR_ORDER"]},
            "discretionary_stages": ["RI_INSPECTION", "TAHSILDAR_ORDER"],
            "expected_durations": {"INTAKE": 1, "DOC_VERIFY": 3, "RI_INSPECTION": 7, "TAHSILDAR_ORDER": 4, "DISPATCH": 1, "CITIZEN_HOLD_RESPONSE": 5},
            "authorized_exceptions": ["AUTH_PRIORITY_FASTTRACK", "AUTH_EMERGENCY_WAIVER"],
            "stage_digitization": {"INTAKE": "DIGITAL", "DOC_VERIFY": "PARTIAL", "RI_INSPECTION": "MANUAL", "TAHSILDAR_ORDER": "PARTIAL", "DISPATCH": "DIGITAL"},
        },
        {
            "workflow_code": "WF-SYN-KHATA-V2",
            "service_name": "Khata Transfer",
            "workflow_version": "2.0",
            "effective_date": "2026-10-01",
            "superseded_date": None,
            "mandatory_stages": ["INTAKE", "EKYC_AUTO", "DOC_VERIFY", "RI_INSPECTION", "TAHSILDAR_ORDER", "DISPATCH"],
            "optional_stages": ["CITIZEN_HOLD_RESPONSE"],
            "conditional_stages": {},
            "parallel_stages": [["EKYC_AUTO", "DOC_VERIFY"]],
            "alternative_paths": [["INTAKE", "EKYC_AUTO", "FAST_TRACK_APPROVAL", "DISPATCH"]],
            "permitted_transitions": {
                "INTAKE": ["EKYC_AUTO", "DOC_VERIFY"],
                "EKYC_AUTO": ["DOC_VERIFY", "RI_INSPECTION", "FAST_TRACK_APPROVAL"],
                "DOC_VERIFY": ["RI_INSPECTION", "CITIZEN_HOLD_RESPONSE", "FAST_TRACK_APPROVAL"],
                "CITIZEN_HOLD_RESPONSE": ["DOC_VERIFY", "RI_INSPECTION"],
                "RI_INSPECTION": ["TAHSILDAR_ORDER", "DOC_VERIFY"],
                "FAST_TRACK_APPROVAL": ["DISPATCH"],
                "TAHSILDAR_ORDER": ["DISPATCH"],
                "DISPATCH": [],
            },
            "rework_loops": [["RI_INSPECTION", "DOC_VERIFY"]],
            "approval_dependencies": {"TAHSILDAR_ORDER": ["EKYC_AUTO", "RI_INSPECTION"]},
            "discretionary_stages": ["RI_INSPECTION", "TAHSILDAR_ORDER"],
            "expected_durations": {"INTAKE": 0.5, "EKYC_AUTO": 0, "DOC_VERIFY": 2, "RI_INSPECTION": 6, "TAHSILDAR_ORDER": 3, "DISPATCH": 1, "CITIZEN_HOLD_RESPONSE": 4},
            "authorized_exceptions": ["AUTH_PRIORITY_FASTTRACK"],
            "stage_digitization": {"INTAKE": "DIGITAL", "EKYC_AUTO": "DIGITAL", "DOC_VERIFY": "DIGITAL", "RI_INSPECTION": "MANUAL", "TAHSILDAR_ORDER": "DIGITAL", "DISPATCH": "DIGITAL"},
        },
        {
            "workflow_code": "WF-SYN-INCOME-V1",
            "service_name": "Income Certificate",
            "workflow_version": "1.0",
            "effective_date": "2026-01-01",
            "superseded_date": None,
            "mandatory_stages": ["INTAKE", "VA_VERIFY", "TAHSILDAR_SIGN", "ISSUANCE"],
            "optional_stages": ["RI_RECHECK"],
            "conditional_stages": {},
            "parallel_stages": [],
            "alternative_paths": [],
            "permitted_transitions": {
                "INTAKE": ["VA_VERIFY"],
                "VA_VERIFY": ["TAHSILDAR_SIGN", "RI_RECHECK"],
                "RI_RECHECK": ["TAHSILDAR_SIGN", "VA_VERIFY"],
                "TAHSILDAR_SIGN": ["ISSUANCE"],
                "ISSUANCE": [],
            },
            "rework_loops": [["RI_RECHECK", "VA_VERIFY"]],
            "approval_dependencies": {"TAHSILDAR_SIGN": ["INTAKE", "VA_VERIFY"]},
            "discretionary_stages": ["VA_VERIFY"],
            "expected_durations": {"INTAKE": 0.5, "VA_VERIFY": 3, "RI_RECHECK": 2, "TAHSILDAR_SIGN": 1.5, "ISSUANCE": 0.5},
            "authorized_exceptions": ["AUTH_PRIORITY_FASTTRACK"],
            "stage_digitization": {"INTAKE": "DIGITAL", "VA_VERIFY": "PARTIAL", "TAHSILDAR_SIGN": "DIGITAL", "ISSUANCE": "DIGITAL"},
        },
        {
            "workflow_code": "WF-SYN-BLDG-V1",
            "service_name": "Building Plan Sanction",
            "workflow_version": "1.0",
            "effective_date": "2026-01-01",
            "superseded_date": None,
            "mandatory_stages": ["INTAKE", "AUTODCR_CHECK", "FIELD_INSPECTION", "ENG_APPROVAL", "ISSUANCE"],
            "optional_stages": ["CITIZEN_CLARIFICATION"],
            "conditional_stages": {},
            "parallel_stages": [["AUTODCR_CHECK", "ZONING_CHECK"]],
            "alternative_paths": [],
            "permitted_transitions": {
                "INTAKE": ["AUTODCR_CHECK", "ZONING_CHECK"],
                "AUTODCR_CHECK": ["FIELD_INSPECTION", "ZONING_CHECK"],
                "ZONING_CHECK": ["FIELD_INSPECTION"],
                "FIELD_INSPECTION": ["ENG_APPROVAL", "CITIZEN_CLARIFICATION"],
                "CITIZEN_CLARIFICATION": ["FIELD_INSPECTION"],
                "ENG_APPROVAL": ["ISSUANCE"],
                "ISSUANCE": [],
            },
            "rework_loops": [["CITIZEN_CLARIFICATION", "FIELD_INSPECTION"]],
            "approval_dependencies": {"ENG_APPROVAL": ["AUTODCR_CHECK", "FIELD_INSPECTION"]},
            "discretionary_stages": ["FIELD_INSPECTION", "ENG_APPROVAL"],
            "expected_durations": {"INTAKE": 1, "AUTODCR_CHECK": 2, "FIELD_INSPECTION": 8, "ENG_APPROVAL": 5, "ISSUANCE": 1},
            "authorized_exceptions": ["AUTH_EMERGENCY_WAIVER"],
            "stage_digitization": {"INTAKE": "DIGITAL", "AUTODCR_CHECK": "DIGITAL", "FIELD_INSPECTION": "MANUAL", "ENG_APPROVAL": "PARTIAL", "ISSUANCE": "DIGITAL"},
        },
        {
            "workflow_code": "WF-SYN-CASTE-V1",
            "service_name": "Caste Certificate",
            "workflow_version": "1.0",
            "effective_date": "2026-01-01",
            "superseded_date": None,
            "mandatory_stages": ["INTAKE", "SCHOOL_CHECK", "VA_VERIFY", "TAHSILDAR_SIGN", "ISSUANCE"],
            "optional_stages": [],
            "conditional_stages": {},
            "parallel_stages": [],
            "alternative_paths": [],
            "permitted_transitions": {
                "INTAKE": ["SCHOOL_CHECK"],
                "SCHOOL_CHECK": ["VA_VERIFY"],
                "VA_VERIFY": ["TAHSILDAR_SIGN", "SCHOOL_CHECK"],
                "TAHSILDAR_SIGN": ["ISSUANCE"],
                "ISSUANCE": [],
            },
            "rework_loops": [["VA_VERIFY", "SCHOOL_CHECK"]],
            "approval_dependencies": {"TAHSILDAR_SIGN": ["SCHOOL_CHECK", "VA_VERIFY"]},
            "discretionary_stages": ["VA_VERIFY"],
            "expected_durations": {"INTAKE": 1, "SCHOOL_CHECK": 4, "VA_VERIFY": 4, "TAHSILDAR_SIGN": 2, "ISSUANCE": 1},
            "authorized_exceptions": ["AUTH_PRIORITY_FASTTRACK"],
            "stage_digitization": {"INTAKE": "DIGITAL", "SCHOOL_CHECK": "MANUAL", "VA_VERIFY": "PARTIAL", "TAHSILDAR_SIGN": "DIGITAL", "ISSUANCE": "DIGITAL"},
        },
        {
            "workflow_code": "WF-SYN-DL-V1",
            "service_name": "Driving License",
            "workflow_version": "1.0",
            "effective_date": "2026-01-01",
            "superseded_date": None,
            "mandatory_stages": ["INTAKE", "BIOMETRIC", "TRACK_TEST", "RTO_APPROVAL", "PRINT_DISPATCH"],
            "optional_stages": [],
            "conditional_stages": {},
            "parallel_stages": [],
            "alternative_paths": [],
            "permitted_transitions": {
                "INTAKE": ["BIOMETRIC"],
                "BIOMETRIC": ["TRACK_TEST"],
                "TRACK_TEST": ["RTO_APPROVAL", "TRACK_TEST"],
                "RTO_APPROVAL": ["PRINT_DISPATCH"],
                "PRINT_DISPATCH": [],
            },
            "rework_loops": [["TRACK_TEST", "TRACK_TEST"]],
            "approval_dependencies": {"RTO_APPROVAL": ["BIOMETRIC", "TRACK_TEST"]},
            "discretionary_stages": ["TRACK_TEST"],
            "expected_durations": {"INTAKE": 1, "BIOMETRIC": 1, "TRACK_TEST": 3, "RTO_APPROVAL": 2, "PRINT_DISPATCH": 2},
            "authorized_exceptions": ["AUTH_PRIORITY_FASTTRACK"],
            "stage_digitization": {"INTAKE": "DIGITAL", "BIOMETRIC": "DIGITAL", "TRACK_TEST": "MANUAL", "RTO_APPROVAL": "DIGITAL", "PRINT_DISPATCH": "DIGITAL"},
        },
    ]

    wf_map: Dict[str, WorkflowDefinition] = {}
    for w in wf_specs:
        wd = WorkflowDefinition(
            workflow_code=w["workflow_code"],
            service_id=services.get(w["service_name"]),
            service_name=w["service_name"],
            workflow_version=w["workflow_version"],
            effective_date=w["effective_date"],
            superseded_date=w["superseded_date"],
            mandatory_stages_json=json.dumps(w["mandatory_stages"]),
            optional_stages_json=json.dumps(w["optional_stages"]),
            conditional_stages_json=json.dumps(w["conditional_stages"]),
            parallel_stages_json=json.dumps(w["parallel_stages"]),
            alternative_paths_json=json.dumps(w["alternative_paths"]),
            permitted_transitions_json=json.dumps(w["permitted_transitions"]),
            rework_loops_json=json.dumps(w["rework_loops"]),
            approval_dependencies_json=json.dumps(w["approval_dependencies"]),
            discretionary_stages_json=json.dumps(w["discretionary_stages"]),
            expected_durations_json=json.dumps(w["expected_durations"]),
            authorized_exceptions_json=json.dumps(w["authorized_exceptions"]),
            stage_digitization_json=json.dumps(w["stage_digitization"]),
            source_classification=source_classification,
            source_reference="Synthetic Workflow Definition Specification",
        )
        db.add(wd)
        db.flush()
        wf_map[w["workflow_code"]] = wd

    rng = random.Random(seed)
    events_batch: List[WorkflowEvent] = []
    expected_ground_truth: Dict[str, List[str]] = {
        "normal_compliant": [],
        "excessive_dwell": [],
        "persistent_bottleneck_files": [],
        "pending_no_exit": [],
        "missing_mandatory_stage": [],
        "reordered_mandatory_stage": [],
        "optional_omitted_valid": [],
        "parallel_valid": [],
        "approved_alternative_path": [],
        "authorized_rework_loop": [],
        "unusual_repeated_rework": [],
        "approved_priority_processing": [],
        "potential_fifo_deviation": [],
        "citizen_dependent_hold": [],
        "incomplete_event_log": [],
        "invalid_negative_duration_events": [],
        "duplicate_events": [],
        "historical_v1_files": [],
        "zero_duration_stage_files": [],
    }

    desk_roles = ["Desk-Counter-A", "Desk-FDA-Verif", "Desk-RI-Field", "Desk-Tahsildar-Auth", "Desk-Auto-Sign"]
    ev_seq = 0

    def _add_ev(
        fref: str,
        wdef: WorkflowDefinition,
        off: Office,
        st_id: str,
        order: int,
        en: datetime,
        ex: datetime | None,
        *,
        assign_delay_h: float = 2.0,
        work_delay_h: float | None = 4.0,
        ev_type: str = "STAGE_TRANSITION",
        hold_type: str | None = None,
        hold_reason: str | None = None,
        rework_reason: str | None = None,
        exc_ref: str | None = None,
        priority: str = "NORMAL",
        role: str | None = None,
        transfer_to: str | None = None,
        uid_override: str | None = None,
    ) -> None:
        nonlocal ev_seq
        ev_seq += 1
        assign_ts = (en + timedelta(hours=assign_delay_h)).isoformat() if assign_delay_h is not None else None
        work_ts = (en + timedelta(hours=(assign_delay_h or 0.0) + work_delay_h)).isoformat() if work_delay_h is not None else None
        comp_ts = ex.isoformat() if (ex is not None and work_delay_h is not None) else None
        events_batch.append(WorkflowEvent(
            event_uid=uid_override or f"EV-SYN-{ev_seq:06d}",
            file_ref_pseudo=fref,
            application_ref_pseudo=fref.replace("FILE-", "APP-"),
            department=off.department_name,
            service_name=wdef.service_name,
            workflow_id=wdef.workflow_id,
            workflow_code=wdef.workflow_code,
            workflow_version=wdef.workflow_version,
            stage_id=st_id,
            stage_name=st_id.replace("_", " ").title(),
            stage_order=order,
            event_type=ev_type,
            event_timestamp=en.isoformat(),
            entry_timestamp=en.isoformat(),
            assignment_timestamp=assign_ts,
            work_start_timestamp=work_ts,
            completion_timestamp=comp_ts,
            exit_timestamp=ex.isoformat() if ex is not None else None,
            officer_role=role or desk_roles[min(order - 1, len(desk_roles) - 1)],
            transfer_to_desk=transfer_to,
            rework_reason=rework_reason,
            hold_reason=hold_reason,
            hold_type=hold_type,
            exception_ref=exc_ref,
            priority_category=priority,
            office_id=off.office_id,
            office_code=off.office_code,
            source_classification=source_classification,
            event_provenance="SYNTHETIC_GENERATOR_V7",
        ))

    def _emit_chain(
        fref: str,
        wdef: WorkflowDefinition,
        off: Office,
        start_dt: datetime,
        stages: List[str],
        dwell_days_list: List[float | None],
        *,
        priority: str = "NORMAL",
        exc_refs: Dict[int, str] | None = None,
        work_delays_h: Dict[int, float | None] | None = None,
        holds: Dict[int, tuple] | None = None,
        reworks: Dict[int, str] | None = None,
    ) -> None:
        cur = start_dt
        for idx, (st, d_days) in enumerate(zip(stages, dwell_days_list)):
            en = cur
            ex = (en + timedelta(days=d_days)) if d_days is not None else None
            wd_h = work_delays_h[idx] if (work_delays_h and idx in work_delays_h) else 4.0
            h_info = holds.get(idx) if holds else None
            rw = reworks.get(idx) if reworks else None
            exc = exc_refs.get(idx) if exc_refs else None
            _add_ev(
                fref,
                wdef,
                off,
                st,
                idx + 1,
                en,
                ex,
                work_delay_h=wd_h,
                ev_type="STAGE_HOLD" if h_info else ("STAGE_REWORK" if rw else "STAGE_TRANSITION"),
                hold_type=h_info[0] if h_info else None,
                hold_reason=h_info[1] if h_info else None,
                rework_reason=rw,
                exc_ref=exc,
                priority=priority,
            )
            cur = ex if ex is not None else (en + timedelta(days=2))

    # Generate ~560 synthetic files covering Q3 & Q4 and ALL 20 test scenarios cleanly
    # A. 460 Baseline Normal & Bottleneck Files across all 12 offices & 6 services (Q3 + Q4)
    all_wfs = [wf_map["WF-SYN-KHATA-V1"], wf_map["WF-SYN-KHATA-V2"], wf_map["WF-SYN-INCOME-V1"], wf_map["WF-SYN-BLDG-V1"], wf_map["WF-SYN-CASTE-V1"], wf_map["WF-SYN-DL-V1"]]
    for i in range(460):
        fref = f"SYN-FILE-{i:04d}"
        off = offices[i % len(offices)]
        is_q3 = (i % 2 == 0)
        base_dt = datetime(2026, 7 + (i % 3) if is_q3 else 10 + (i % 2), 1 + (i % 24), 9, 30, tzinfo=IST)
        wdef = wf_map["WF-SYN-KHATA-V1"] if is_q3 and (i % 6 == 0) else all_wfs[1 + (i % 5)]
        mandatory = json.loads(wdef.mandatory_stages_json)
        exp_map = json.loads(wdef.expected_durations_json)

        dwells: List[float] = []
        for st in mandatory:
            base_d = float(exp_map.get(st, 2.0))
            # SYN-OFF-01 & RI_INSPECTION / FIELD_INSPECTION intentionally exhibit persistent bottleneck dwell
            if off.office_code in {"SYN-OFF-01", "SYN-OFF-04"} and st in {"RI_INSPECTION", "FIELD_INSPECTION"}:
                d_val = round(base_d * rng.uniform(2.2, 3.6), 2)
                if fref not in expected_ground_truth["persistent_bottleneck_files"]:
                    expected_ground_truth["persistent_bottleneck_files"].append(fref)
            else:
                d_val = 0.0 if base_d == 0 else round(max(0.25, base_d * rng.uniform(0.7, 1.2)), 2)
            dwells.append(d_val)

        if wdef.workflow_code == "WF-SYN-KHATA-V1":
            expected_ground_truth["historical_v1_files"].append(fref)
        if any(d == 0.0 for d in dwells):
            expected_ground_truth["zero_duration_stage_files"].append(fref)
        else:
            expected_ground_truth["normal_compliant"].append(fref)
            expected_ground_truth["optional_omitted_valid"].append(fref)

        _emit_chain(fref, wdef, off, base_dt, mandatory, dwells)

    # B. Explicit Ground-Truth Anomaly / Conformance Scenario Pack (100 targeted files: SYN-SCEN-0460..0559)
    idx_f = 460
    # 1. Excessive stage dwell (10 files)
    for k in range(10):
        fref = f"SYN-FILE-{idx_f:04d}"; idx_f += 1
        _emit_chain(fref, wf_map["WF-SYN-INCOME-V1"], offices[2], datetime(2026, 10, 5 + k, 10, 0, tzinfo=IST),
                    ["INTAKE", "VA_VERIFY", "TAHSILDAR_SIGN", "ISSUANCE"], [0.5, 22.0 + k, 1.5, 0.5])
        expected_ground_truth["excessive_dwell"].append(fref)

    # 2. Pending file without exit timestamp (12 files)
    for k in range(12):
        fref = f"SYN-FILE-{idx_f:04d}"; idx_f += 1
        _emit_chain(fref, wf_map["WF-SYN-KHATA-V2"], offices[3], datetime(2026, 10, 12 + k, 10, 0, tzinfo=IST),
                    ["INTAKE", "EKYC_AUTO", "DOC_VERIFY", "RI_INSPECTION"], [0.5, 0.0, 2.0, None])
        expected_ground_truth["pending_no_exit"].append(fref)

    # 3. Missing mandatory stage (8 files — VA_VERIFY / DOC_VERIFY omitted when reached DISPATCH/ISSUANCE)
    for k in range(8):
        fref = f"SYN-FILE-{idx_f:04d}"; idx_f += 1
        _emit_chain(fref, wf_map["WF-SYN-INCOME-V1"], offices[4], datetime(2026, 10, 2 + k, 9, 0, tzinfo=IST),
                    ["INTAKE", "TAHSILDAR_SIGN", "ISSUANCE"], [0.5, 2.0, 0.5])
        expected_ground_truth["missing_mandatory_stage"].append(fref)

    # 4. Reordered mandatory stages (8 files — TAHSILDAR_ORDER before RI_INSPECTION)
    for k in range(8):
        fref = f"SYN-FILE-{idx_f:04d}"; idx_f += 1
        _emit_chain(fref, wf_map["WF-SYN-KHATA-V2"], offices[5], datetime(2026, 10, 4 + k, 9, 0, tzinfo=IST),
                    ["INTAKE", "EKYC_AUTO", "TAHSILDAR_ORDER", "RI_INSPECTION", "DOC_VERIFY", "DISPATCH"],
                    [0.5, 0.0, 2.0, 4.0, 1.5, 1.0])
        expected_ground_truth["reordered_mandatory_stage"].append(fref)

    # 5. Valid parallel processing (8 files — EKYC_AUTO + DOC_VERIFY overlapping timestamps)
    for k in range(8):
        fref = f"SYN-FILE-{idx_f:04d}"; idx_f += 1
        base = datetime(2026, 11, 2 + k, 9, 0, tzinfo=IST)
        w = wf_map["WF-SYN-KHATA-V2"]
        _add_ev(fref, w, offices[1], "INTAKE", 1, base, base + timedelta(hours=12))
        _add_ev(fref, w, offices[1], "EKYC_AUTO", 2, base + timedelta(hours=12), base + timedelta(days=2))
        _add_ev(fref, w, offices[1], "DOC_VERIFY", 3, base + timedelta(hours=14), base + timedelta(days=2, hours=6))  # overlapping!
        _add_ev(fref, w, offices[1], "RI_INSPECTION", 4, base + timedelta(days=2, hours=6), base + timedelta(days=6))
        _add_ev(fref, w, offices[1], "TAHSILDAR_ORDER", 5, base + timedelta(days=6), base + timedelta(days=8))
        _add_ev(fref, w, offices[1], "DISPATCH", 6, base + timedelta(days=8), base + timedelta(days=9))
        expected_ground_truth["parallel_valid"].append(fref)

    # 6. Approved alternative workflow (8 files)
    for k in range(8):
        fref = f"SYN-FILE-{idx_f:04d}"; idx_f += 1
        _emit_chain(fref, wf_map["WF-SYN-KHATA-V2"], offices[1], datetime(2026, 11, 1 + k, 9, 0, tzinfo=IST),
                    ["INTAKE", "EKYC_AUTO", "FAST_TRACK_APPROVAL", "DISPATCH"], [0.5, 0.0, 1.5, 0.5],
                    exc_refs={2: "AUTH_PRIORITY_FASTTRACK"}, priority="PRIORITY")
        expected_ground_truth["approved_alternative_path"].append(fref)
        expected_ground_truth["approved_priority_processing"].append(fref)

    # 7. Authorized rework loop (8 files)
    for k in range(8):
        fref = f"SYN-FILE-{idx_f:04d}"; idx_f += 1
        _emit_chain(fref, wf_map["WF-SYN-KHATA-V2"], offices[6], datetime(2026, 11, 3 + k, 9, 0, tzinfo=IST),
                    ["INTAKE", "EKYC_AUTO", "DOC_VERIFY", "RI_INSPECTION", "DOC_VERIFY", "RI_INSPECTION", "TAHSILDAR_ORDER", "DISPATCH"],
                    [0.5, 0.0, 2.0, 4.0, 1.5, 3.0, 2.0, 1.0],
                    reworks={4: "Boundary clarification uploaded"})
        expected_ground_truth["authorized_rework_loop"].append(fref)

    # 8. Unusual repeated rework (6 files — 4+ loops)
    for k in range(6):
        fref = f"SYN-FILE-{idx_f:04d}"; idx_f += 1
        _emit_chain(fref, wf_map["WF-SYN-DL-V1"], offices[7], datetime(2026, 10, 6 + k, 9, 0, tzinfo=IST),
                    ["INTAKE", "BIOMETRIC", "TRACK_TEST", "TRACK_TEST", "TRACK_TEST", "TRACK_TEST", "RTO_APPROVAL", "PRINT_DISPATCH"],
                    [1.0, 1.0, 3.0, 3.0, 3.0, 3.0, 2.0, 2.0],
                    reworks={3: "Re-test #1", 4: "Re-test #2", 5: "Re-test #3"})
        expected_ground_truth["unusual_repeated_rework"].append(fref)

    # 9. Potential FIFO deviation vs NORMAL queue (10 files at SYN-OFF-08 VA_VERIFY)
    # Earlier arrivals wait longer before work_start_timestamp than later arrivals!
    for k in range(10):
        fref = f"SYN-FILE-{idx_f:04d}"; idx_f += 1
        arr = datetime(2026, 10, 10, 9, 0, tzinfo=IST) + timedelta(hours=k * 3)
        # Reversed work_start wait so later indices start BEFORE earlier indices
        wk_wait_h = float((10 - k) * 6)
        _emit_chain(fref, wf_map["WF-SYN-INCOME-V1"], offices[8], arr,
                    ["INTAKE", "VA_VERIFY", "TAHSILDAR_SIGN", "ISSUANCE"], [0.5, 2.5, 1.0, 0.5],
                    work_delays_h={1: wk_wait_h})
        if k < 4:
            expected_ground_truth["potential_fifo_deviation"].append(fref)

    # 10. Citizen-dependent document hold (8 files)
    for k in range(8):
        fref = f"SYN-FILE-{idx_f:04d}"; idx_f += 1
        _emit_chain(fref, wf_map["WF-SYN-BLDG-V1"], offices[4], datetime(2026, 10, 8 + k, 9, 0, tzinfo=IST),
                    ["INTAKE", "AUTODCR_CHECK", "FIELD_INSPECTION", "CITIZEN_CLARIFICATION", "FIELD_INSPECTION", "ENG_APPROVAL", "ISSUANCE"],
                    [1.0, 2.0, 5.0, 9.0, 3.0, 3.0, 1.0],
                    holds={3: ("CITIZEN_DEPENDENT", "Awaiting applicant revised structural drawing")})
        expected_ground_truth["citizen_dependent_hold"].append(fref)

    # 11. Incomplete event logs (6 files — single start event only, terminated)
    for k in range(6):
        fref = f"SYN-FILE-{idx_f:04d}"; idx_f += 1
        _emit_chain(fref, wf_map["WF-SYN-CASTE-V1"], offices[9], datetime(2026, 10, 15 + k, 9, 0, tzinfo=IST),
                    ["INTAKE"], [0.5])
        expected_ground_truth["incomplete_event_log"].append(fref)

    # 12. Invalid negative-duration events & duplicate event UIDs (to test automated exclusion)
    for k in range(4):
        fref = f"SYN-FILE-BAD-{k:02d}"
        en = datetime(2026, 11, 10, 12, 0, tzinfo=IST)
        ex = datetime(2026, 11, 9, 10, 0, tzinfo=IST)  # exit before entry!
        _add_ev(fref, wf_map["WF-SYN-INCOME-V1"], offices[10], "VA_VERIFY", 1, en, ex)
        expected_ground_truth["invalid_negative_duration_events"].append(fref)

    for k in range(4):
        fref = f"SYN-FILE-{k:04d}"
        en = datetime(2026, 11, 12, 10, 0, tzinfo=IST)
        dup_uid = f"EV-SYN-DUP-{k:03d}"
        _add_ev(fref, wf_map["WF-SYN-INCOME-V1"], offices[1], "INTAKE", 1, en, en + timedelta(hours=6), uid_override=dup_uid)
        _add_ev(fref, wf_map["WF-SYN-INCOME-V1"], offices[1], "INTAKE", 1, en, en + timedelta(hours=6), uid_override=dup_uid)
        expected_ground_truth["duplicate_events"].append(dup_uid)

    db.add_all(events_batch)
    db.commit()

    return {
        "already_seeded": False,
        "seed": seed,
        "offices_count": len(offices),
        "workflows_created": len(wf_specs),
        "files_generated": idx_f + 4,
        "raw_events_created": len(events_batch),
        "expected_ground_truth": expected_ground_truth,
    }
