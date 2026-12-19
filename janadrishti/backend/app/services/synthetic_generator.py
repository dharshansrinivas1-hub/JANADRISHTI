"""Reproducible Phase 5 Synthetic Demonstration Dataset Generator (Fixed Seed, Fictional Offices Only).

Strictly separated from real citizen records via `source_classification = 'SYNTHETIC_DEMONSTRATION'`
and fictional identifiers (`SYN-OFF-*`, `SYN-TXN-*`, `SYN-GRV-*`, `SYN-RTI-*`).
"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models import (
    Grievance,
    Office,
    RtiRequest,
    Service,
    ServiceTransaction,
    User,
    WorkflowDefinition,
)

SYNTHETIC_OFFICES = [
    ("SYN-OFF-01", "Demo Taluk Office Bengaluru North (Synthetic)", "Revenue Department", "Bengaluru Demo", "Taluk"),
    ("SYN-OFF-02", "Demo Taluk Office Bengaluru South (Synthetic)", "Revenue Department", "Bengaluru Demo", "Taluk"),
    ("SYN-OFF-03", "Demo BBMP East Zonal Office (Synthetic)", "Municipal Administration", "Bengaluru Demo", "Zonal"),
    ("SYN-OFF-04", "Demo ULB Municipal Office Mysuru (Synthetic)", "Municipal Administration", "Mysuru Demo", "ULB"),
    ("SYN-OFF-05", "Demo Tahsildar Office Mysuru Rural (Synthetic)", "Revenue Department", "Mysuru Demo", "Taluk"),
    ("SYN-OFF-06", "Demo RTO Central Office Belagavi (Synthetic)", "Transport Department", "Belagavi Demo", "RTO"),
    ("SYN-OFF-07", "Demo Tahsildar Office Belagavi (Synthetic)", "Revenue Department", "Belagavi Demo", "Taluk"),
    ("SYN-OFF-08", "Demo Food & Civil Supplies Hubballi (Synthetic)", "Food & Civil Supplies", "Dharwad Demo", "Taluk"),
    ("SYN-OFF-09", "Demo ULB Planning Cell Mangaluru (Synthetic)", "Municipal Administration", "Dakshina Kannada Demo", "ULB"),
    ("SYN-OFF-10", "Demo Taluk Office Kalaburagi (Synthetic)", "Revenue Department", "Kalaburagi Demo", "Taluk"),
    ("SYN-OFF-11", "Demo Sub-Registrar Office Shivamogga (Synthetic)", "Stamps & Registration", "Shivamogga Demo", "Sub-Registrar"),
    ("SYN-OFF-12", "Demo Low-Volume Hill Office Kodagu (Synthetic)", "Revenue Department", "Kodagu Demo", "Taluk"),
]

SYNTHETIC_WORKFLOWS = [
    (
        "SYN-WF-INC",
        "Income Certificate",
        "REV-INCOME",
        {"Online Submission": "DIGITAL", "Document Verification": "PARTIAL", "RI Field Check": "MANUAL", "Tahsildar Sign-off": "DIGITAL"},
    ),
    (
        "SYN-WF-KHA",
        "Khata Transfer",
        "REV-KHATA",
        {"Portal Intake": "DIGITAL", "Spot Inspection": "MANUAL", "Mutation Register": "MANUAL", "ARO Approval": "MANUAL", "E-Sign Dispatch": "DIGITAL", "Archived Notice": "NOT_APPLICABLE"},
    ),
    (
        "SYN-WF-CAS",
        "Caste Certificate",
        "REV-CASTE",
        {"Portal Intake": "DIGITAL", "Village Accountant Report": "PARTIAL", "RTO/RI Countersign": "MANUAL", "Final Issue": "DIGITAL"},
    ),
    (
        "SYN-WF-BLD",
        "Building Plan Sanction",
        "MUNI-BUILD",
        {"Auto-DCR Scrutiny": "DIGITAL", "Site Inspection": "MANUAL", "Town Planning Review": "MANUAL", "Commissioner Sanction": "PARTIAL", "Legacy Stamp": "UNKNOWN"},
    ),
    (
        "SYN-WF-DL",
        "Driving License",
        "TRAN-DL",
        {"Sarathi Slot": "DIGITAL", "Track Test": "PARTIAL", "Biometric Card Print": "DIGITAL"},
    ),
]


def seed_reproducible_synthetic_bundle(
    db: Session,
    *,
    owner_user_id: int,
    seed: int = 20261209,
    include_known_benchmark: bool = True,
) -> Dict[str, Any]:
    """
    Generate ~1,400 synthetic service transactions, ~270 grievances, ~140 RTIs, 12 fictional offices,
    and 5 workflow stage digitization maps across 2026-Q3 and 2026-Q4 using fixed seed.
    Includes duplicates, invalid negative durations, missing denominators, and unverified service cases.
    """
    rng = random.Random(seed)
    services = db.query(Service).all()
    svc_by_kw: Dict[str, Service] = {}
    for s in services:
        base = s.service_name.split(" (")[0].strip().lower()
        svc_by_kw[base] = s

    income_svc = next((v for k, v in svc_by_kw.items() if "income" in k), None)
    khata_svc = next((v for k, v in svc_by_kw.items() if "khata" in k), None)
    caste_svc = next((v for k, v in svc_by_kw.items() if "caste" in k), None)
    build_svc = next((v for k, v in svc_by_kw.items() if "building" in k), None)
    dl_svc = next((v for k, v in svc_by_kw.items() if "driving" in k), None)

    svc_specs = [
        ("Income Certificate", "REV-INCOME", income_svc, 7),
        ("Khata Transfer", "REV-KHATA", khata_svc, 30),
        ("Caste Certificate", "REV-CASTE", caste_svc, 21),
        ("Building Plan Sanction", "MUNI-BUILD", build_svc, 30),
        ("Driving License", "TRAN-DL", dl_svc, 30),
    ]

    # 1. Offices
    offices: List[Office] = []
    for code, name, dept, dist, otype in SYNTHETIC_OFFICES:
        off = db.query(Office).filter(Office.office_code == code).first()
        if not off:
            off = Office(
                office_code=code,
                office_name=name,
                department_name=dept,
                district=dist,
                office_type=otype,
                source_classification="SYNTHETIC_DEMONSTRATION",
            )
            db.add(off)
            db.flush()
        offices.append(off)

    # 2. Workflows with stage digitization maps
    for wf_code, svc_name, svc_code, stage_map in SYNTHETIC_WORKFLOWS:
        wf = db.query(WorkflowDefinition).filter(WorkflowDefinition.workflow_code == wf_code).first()
        if not wf:
            svc_obj = next((sp[2] for sp in svc_specs if sp[0] == svc_name), None)
            wf = WorkflowDefinition(
                workflow_code=wf_code,
                service_id=svc_obj.service_id if svc_obj else None,
                service_name=svc_name,
                workflow_version="2026.1",
                effective_date="2026-01-01",
                mandatory_stages_json=json.dumps(list(stage_map.keys())),
                stage_digitization_json=json.dumps(stage_map),
                source_classification="SYNTHETIC_DEMONSTRATION",
            )
            db.add(wf)

    tx_count = 0
    grv_count = 0
    rti_count = 0

    def _add_txn(ref: str, off: Office, svc_name: str, svc_code: Optional[str], svc_obj: Optional[Service],
                 app_d: date, sla: Optional[int], comp_d: Optional[date], status: str, dur: Optional[int],
                 breached: Optional[bool], rule_ref: Optional[str]) -> None:
        nonlocal tx_count
        if db.query(ServiceTransaction).filter(ServiceTransaction.application_ref_pseudo == ref).first():
            return
        db.add(
            ServiceTransaction(
                application_ref_pseudo=ref,
                service_id=svc_obj.service_id if svc_obj else None,
                service_code=svc_code,
                office_id=off.office_id,
                office_code=off.office_code,
                application_date=app_d.isoformat(),
                applicable_deadline_days=sla,
                completion_date=comp_d.isoformat() if comp_d else None,
                application_status=status,
                processing_duration_days=dur,
                sla_breached=breached,
                verified_rule_ref=rule_ref,
                source_classification="SYNTHETIC_DEMONSTRATION",
            )
        )
        tx_count += 1

    # 3. Deterministic exact-known benchmark for SYN-OFF-01 x Income Certificate in 2026-Q4 (n=100 valid + edge cases)
    if include_known_benchmark:
        off0 = offices[0]
        q4_base = date(2026, 10, 5)
        for i in range(100):
            ref = f"SYN-BENCH-Q4-{i:03d}"
            if i < 25:
                # Completed breached (duration = 12 days on 7d SLA)
                _add_txn(ref, off0, "Income Certificate", "REV-INCOME", income_svc, q4_base, 7, q4_base + timedelta(days=12), "COMPLETED", 12, True, "CATALOG-REV-INCOME")
            elif i < 30:
                # Pending overdue as of 2026-12-31 (submitted Oct 5)
                _add_txn(ref, off0, "Income Certificate", "REV-INCOME", income_svc, q4_base, 7, None, "PENDING", None, None, "CATALOG-REV-INCOME")
            else:
                # Completed on-time (durations alternating 3..6 days)
                dur = 3 + (i % 4)
                _add_txn(ref, off0, "Income Certificate", "REV-INCOME", income_svc, q4_base, 7, q4_base + timedelta(days=dur), "COMPLETED", dur, False, "CATALOG-REV-INCOME")

        # 2 invalid negative-duration transactions (must be excluded by pipeline)
        _add_txn("SYN-BENCH-Q4-BAD-1", off0, "Income Certificate", "REV-INCOME", income_svc, q4_base, 7, q4_base + timedelta(days=2), "COMPLETED", -3, False, "CATALOG-REV-INCOME")
        # 6 synthetic grievances for SYN-OFF-01 x Income Certificate -> 6 / 100 * 1000 = 60.0 / 1k
        for g_idx in range(6):
            db.add(
                Grievance(
                    user_id=owner_user_id,
                    service_id=income_svc.service_id if income_svc else None,
                    office_id=off0.office_id,
                    office_code=off0.office_code,
                    subject=f"Synthetic delay notice Income Certificate #{g_idx}",
                    complaint_category="SLA_DELAY",
                    department=off0.department_name,
                    grievance_text=f"Synthetic grievance benchmark record {g_idx} for Income Certificate SLA delay.",
                    status="SUBMITTED",
                    acknowledgment_number=f"SYN-ACK-BENCH-{g_idx:03d}",
                    submitted_at="2026-11-10",
                    source_classification="SYNTHETIC_DEMONSTRATION",
                )
            )
            grv_count += 1
        # 15 synthetic RTIs: 12 transparency-related + 3 general -> 80.0%
        for r_idx in range(15):
            is_trans = r_idx < 12
            db.add(
                RtiRequest(
                    user_id=owner_user_id,
                    office_id=off0.office_id,
                    office_code=off0.office_code,
                    department=off0.department_name,
                    public_authority=off0.office_name,
                    subject="File movement & processing delay status for Income Certificate" if is_trans else "General annual budget statistical booklet",
                    generated_rti="Synthetic RTI request for file movement register and delay reasons." if is_trans else "Requesting general published office directory.",
                    status="SUBMITTED",
                    acknowledgment_number=f"SYN-RTI-BENCH-{r_idx:03d}",
                    submitted_at="2026-11-12",
                    source_classification="SYNTHETIC_DEMONSTRATION",
                )
            )
            rti_count += 1

    # 4. Bulk synthetic volume across SYN-OFF-02..12 & Q3/Q4 periods (~1,350+ txns)
    period_starts = [("2026-Q3", date(2026, 7, 6)), ("2026-Q4", date(2026, 10, 6))]
    for p_label, p_start in period_starts:
        for idx, off in enumerate(offices[1:], start=1):
            svc_name, svc_code, svc_obj, sla = svc_specs[idx % len(svc_specs)]
            # SYN-OFF-12 gets low volume (n=15 -> tests min sample provisional handling)
            n_txns = 15 if off.office_code == "SYN-OFF-12" else (55 + (idx * 7))
            # Skip SYN-OFF-11 RTIs intentionally to test missing indicator handling; skip SYN-OFF-10 complaints
            breach_prob = 0.08 + ((idx % 5) * 0.10)  # 8% .. 48% across offices
            for t in range(n_txns):
                app_dt = p_start + timedelta(days=rng.randint(0, 50))
                if t % 20 == 19:
                    # Unverified rule test row on SYN-OFF-09 only -> should be excluded
                    _add_txn(f"SYN-{p_label}-{off.office_code}-{t:03d}", off, "Unverified Local Utility Permit", "UNV-UTIL", None, app_dt, None, app_dt + timedelta(days=10), "COMPLETED", 10, None, None)
                    continue
                is_breach = rng.random() < breach_prob
                dur = (sla + rng.randint(2, 22)) if is_breach else rng.randint(max(1, sla // 3), max(2, sla - 1))
                comp_dt = app_dt + timedelta(days=dur)
                _add_txn(
                    f"SYN-{p_label}-{off.office_code}-{t:03d}",
                    off,
                    svc_name,
                    svc_code,
                    svc_obj,
                    app_dt,
                    sla,
                    comp_dt,
                    "COMPLETED",
                    dur,
                    is_breach,
                    f"CATALOG-{svc_code}",
                )

            # Grievances (except SYN-OFF-10 missing-complaint check or low)
            n_grv = 0 if off.office_code == "SYN-OFF-10" else rng.randint(4, 14)
            for g in range(n_grv):
                db.add(
                    Grievance(
                        user_id=owner_user_id,
                        service_id=svc_obj.service_id if svc_obj else None,
                        office_id=off.office_id,
                        office_code=off.office_code,
                        subject=f"{svc_name} pendency complaint {p_label}-{g}",
                        complaint_category=rng.choice(["SLA_DELAY", "DOCUMENT_DISPUTE", "NO_RESPONSE"]),
                        department=off.department_name,
                        grievance_text=f"Synthetic demonstration grievance for {svc_name} in {p_label}.",
                        status="SUBMITTED",
                        acknowledgment_number=f"SYN-G-{p_label}-{off.office_code}-{g:02d}",
                        submitted_at=(p_start + timedelta(days=rng.randint(5, 65))).isoformat(),
                        source_classification="SYNTHETIC_DEMONSTRATION",
                    )
                )
                grv_count += 1

            # RTIs (skip SYN-OFF-11 intentionally for missing-indicator evaluation)
            if off.office_code != "SYN-OFF-11":
                n_rti = rng.randint(3, 8)
                for r in range(n_rti):
                    is_trans = rng.random() < (0.35 + ((idx % 4) * 0.15))
                    db.add(
                        RtiRequest(
                            user_id=owner_user_id,
                            office_id=off.office_id,
                            office_code=off.office_code,
                            department=off.department_name,
                            public_authority=off.office_name,
                            subject=f"{svc_name} file status & delay reasons" if is_trans else f"{svc_name} annual statistical summary",
                            generated_rti="Requesting file movement and pending stage reasons." if is_trans else "Requesting general annual circular.",
                            status="SUBMITTED",
                            acknowledgment_number=f"SYN-R-{p_label}-{off.office_code}-{r:02d}",
                            submitted_at=(p_start + timedelta(days=rng.randint(5, 65))).isoformat(),
                            source_classification="SYNTHETIC_DEMONSTRATION",
                        )
                    )
                    rti_count += 1

    db.commit()
    return {
        "source_classification": "SYNTHETIC_DEMONSTRATION",
        "seed": seed,
        "offices_created_or_verified": len(offices),
        "transactions_created": tx_count,
        "grievances_created": grv_count,
        "rti_records_created": rti_count,
    }
