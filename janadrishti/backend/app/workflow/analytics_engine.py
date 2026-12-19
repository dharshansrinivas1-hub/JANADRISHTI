"""Phase 7 Process Mining, Stage Baselines, Bottlenecks, Heatmaps & Idempotent Orchestration."""
from __future__ import annotations

import hashlib
import json
import uuid
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    HolidayCalendar,
    Office,
    ReconstructedFileJourney,
    WorkflowCalculationRun,
    WorkflowDefinition,
    WorkflowEvent,
    WorkflowRecommendation,
    WorkflowStageBaseline,
)
from app.workflow.reconstruction import (
    IST,
    _jload,
    analyze_fifo_queues,
    load_verified_holiday_dates,
    parse_ist_datetime,
    reconstruct_file_journey,
    validate_and_filter_raw_events,
)

MIN_BASELINE_SAMPLES = 5
MIN_PRIVACY_CELL_SIZE = 3
MIN_IF_SAMPLES = 20  # Statistical IQR/MAD preferred for smaller cohorts < 20 for stability


def _compute_workflow_signature(
    db: Session,
    *,
    source_classification: str,
    period_label: Optional[str],
) -> str:
    h = hashlib.sha256()
    h.update(f"wf_p7|{source_classification}|{period_label or 'ALL'}|".encode("utf-8"))

    ev_rows = (
        db.query(
            WorkflowEvent.event_id,
            WorkflowEvent.event_uid,
            WorkflowEvent.file_ref_pseudo,
            WorkflowEvent.workflow_code,
            WorkflowEvent.workflow_version,
            WorkflowEvent.stage_id,
            WorkflowEvent.entry_timestamp,
            WorkflowEvent.exit_timestamp,
            WorkflowEvent.work_start_timestamp,
            WorkflowEvent.exception_ref,
        )
        .filter(WorkflowEvent.source_classification == source_classification)
        .order_by(WorkflowEvent.event_id.asc())
        .all()
    )
    h.update(f"ev={len(ev_rows)}:".encode("utf-8"))
    for r in ev_rows:
        h.update(f"{r[0]}:{r[1]}:{r[2]}:{r[3]}:{r[4]}:{r[5]}:{r[6]}:{r[7]}:{r[8]}:{r[9]};".encode("utf-8"))

    wd_rows = (
        db.query(
            WorkflowDefinition.workflow_id,
            WorkflowDefinition.workflow_code,
            WorkflowDefinition.workflow_version,
            WorkflowDefinition.mandatory_stages_json,
            WorkflowDefinition.permitted_transitions_json,
            WorkflowDefinition.authorized_exceptions_json,
            WorkflowDefinition.working_day_rule,
        )
        .filter(WorkflowDefinition.source_classification == source_classification)
        .order_by(WorkflowDefinition.workflow_id.asc())
        .all()
    )
    for r in wd_rows:
        h.update(f"|wd:{r[0]}:{r[1]}:{r[2]}:{r[3]}:{r[4]}:{r[5]}:{r[6]}".encode("utf-8"))

    hol_rows = (
        db.query(HolidayCalendar.holiday_date)
        .filter(HolidayCalendar.verification_status == "VERIFIED")
        .order_by(HolidayCalendar.holiday_date.asc())
        .all()
    )
    for (hd,) in hol_rows:
        h.update(f"|hol:{hd}".encode("utf-8"))

    return h.hexdigest()


def _stats_summary(values: List[float]) -> Dict[str, Optional[float]]:
    if not values:
        return {
            "sample_size": 0,
            "mean": None,
            "median": None,
            "min": None,
            "max": None,
            "std": None,
            "p75": None,
            "p90": None,
            "p95": None,
            "iqr": None,
            "mad": None,
        }
    arr = np.array(values, dtype=float)
    n = len(arr)
    med = float(np.median(arr))
    mad = float(np.median(np.abs(arr - med)))
    q1, q3 = float(np.percentile(arr, 25)), float(np.percentile(arr, 75))
    return {
        "sample_size": n,
        "mean": round(float(np.mean(arr)), 4),
        "median": round(med, 4),
        "min": round(float(np.min(arr)), 4),
        "max": round(float(np.max(arr)), 4),
        "std": round(float(np.std(arr)), 4),
        "p75": round(float(np.percentile(arr, 75)), 4) if n >= MIN_BASELINE_SAMPLES else None,
        "p90": round(float(np.percentile(arr, 90)), 4) if n >= MIN_BASELINE_SAMPLES else None,
        "p95": round(float(np.percentile(arr, 95)), 4) if n >= 20 else None,
        "iqr": round(max(0.0, q3 - q1), 4),
        "mad": round(mad, 4),
    }


def compute_comparable_stage_baselines(
    journeys: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Compute comparable statistical baselines separated into COMPLETED vs PENDING_CENSORED cohorts,
    grouped by (service_name, workflow_code, workflow_version, stage_id, office_type, period_label, priority_category).
    """
    buckets: Dict[Tuple[str, str, str, str, str, str, str, str], List[float]] = {}
    counts: Dict[Tuple[str, str, str, str, str, str, str], Dict[str, int]] = {}

    for j in journeys:
        base_meta = (
            j["service_name"],
            j["workflow_code"],
            j["workflow_version"],
            j["office_type"],
            j["period_label"],
            j["priority_category"],
        )
        for occ in j["stage_occurrences"]:
            st_id = occ["stage_id"]
            obs_type = "PENDING_CENSORED" if occ["is_pending"] else "COMPLETED"
            b_key = (
                base_meta[0],
                base_meta[1],
                base_meta[2],
                st_id,
                base_meta[3],
                base_meta[4],
                base_meta[5],
                obs_type,
            )
            buckets.setdefault(b_key, []).append(float(occ["dwell_days"]))

            c_key = (base_meta[0], base_meta[1], base_meta[2], st_id, base_meta[3], base_meta[4], base_meta[5])
            counts.setdefault(c_key, {"pending": 0, "throughput": 0, "wip": 0})
            if occ["is_pending"]:
                counts[c_key]["pending"] += 1
                counts[c_key]["wip"] += 1
            else:
                counts[c_key]["throughput"] += 1

    baselines: List[Dict[str, Any]] = []
    for (svc, wcode, wver, st_id, off_type, per, pri, obs_type), vals in sorted(buckets.items()):
        st = _stats_summary(vals)
        cnt_meta = counts[(svc, wcode, wver, st_id, off_type, per, pri)]
        baselines.append({
            "service_name": svc,
            "workflow_code": wcode,
            "workflow_version": wver,
            "stage_id": st_id,
            "office_type": off_type,
            "period_label": per,
            "priority_category": pri,
            "observation_type": obs_type,
            "sample_size": st["sample_size"],
            "mean_days": st["mean"],
            "median_days": st["median"],
            "min_days": st["min"],
            "max_days": st["max"],
            "std_days": st["std"],
            "p75_days": st["p75"],
            "p90_days": st["p90"],
            "p95_days": st["p95"],
            "iqr_days": st["iqr"],
            "mad_days": st["mad"],
            "is_insufficient_sample": (st["sample_size"] or 0) < MIN_BASELINE_SAMPLES,
            "pending_count": cnt_meta["pending"],
            "throughput_count": cnt_meta["throughput"],
            "wip_count": cnt_meta["wip"],
        })
    return baselines


def discover_process_graph(journeys: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Lightweight directly-follows process-mining discovery over actual chronological event sequences."""
    node_stats: Dict[str, Dict[str, Any]] = {}
    edge_stats: Dict[Tuple[str, str], Dict[str, Any]] = {}
    variants_counter: Counter = Counter()
    variant_examples: Dict[Tuple[str, ...], Dict[str, Any]] = {}

    for j in journeys:
        occs = j["stage_occurrences"]
        if not occs:
            continue
        seq = tuple(o["stage_id"] for o in occs)
        variants_counter[seq] += 1
        if seq not in variant_examples:
            variant_examples[seq] = {
                "service_name": j["service_name"],
                "workflow_code": j["workflow_code"],
                "conformance_status": j["conformance_status"],
            }

        for idx, o in enumerate(occs):
            st = o["stage_id"]
            ns = node_stats.setdefault(st, {
                "stage_id": st,
                "stage_name": o["stage_name"],
                "visits": 0,
                "dwell_list": [],
                "pending_count": 0,
                "rework_count": 0,
                "is_discretionary": False,
            })
            ns["visits"] += 1
            ns["dwell_list"].append(float(o["dwell_days"]))
            if o["is_pending"]:
                ns["pending_count"] += 1
            if o["is_rework"]:
                ns["rework_count"] += 1
            if o["is_discretionary"]:
                ns["is_discretionary"] = True

            if idx > 0:
                prev_o = occs[idx - 1]
                edge_key = (prev_o["stage_id"], st)
                es = edge_stats.setdefault(edge_key, {
                    "source": prev_o["stage_id"],
                    "target": st,
                    "frequency": 0,
                    "transition_durations": [],
                    "is_rework_loop": o["is_rework"] or prev_o["stage_id"] == st,
                })
                es["frequency"] += 1
                es["transition_durations"].append(float(prev_o["dwell_days"]))

    nodes_out: List[Dict[str, Any]] = []
    for st, ns in node_stats.items():
        arr = np.array(ns["dwell_list"], dtype=float)
        nodes_out.append({
            "stage_id": st,
            "stage_name": ns["stage_name"],
            "visits": ns["visits"],
            "mean_dwell_days": round(float(np.mean(arr)), 2),
            "median_dwell_days": round(float(np.median(arr)), 2),
            "pending_count": ns["pending_count"],
            "rework_count": ns["rework_count"],
            "is_discretionary": ns["is_discretionary"],
        })
    nodes_out.sort(key=lambda x: x["visits"], reverse=True)

    edges_out: List[Dict[str, Any]] = []
    for _ek, es in edge_stats.items():
        arr = np.array(es["transition_durations"], dtype=float)
        edges_out.append({
            "source": es["source"],
            "target": es["target"],
            "frequency": es["frequency"],
            "mean_transition_days": round(float(np.mean(arr)), 2),
            "median_transition_days": round(float(np.median(arr)), 2),
            "is_rework_loop": es["is_rework_loop"],
        })
    edges_out.sort(key=lambda x: x["frequency"], reverse=True)

    total_j = max(1, len(journeys))
    variants_out: List[Dict[str, Any]] = []
    for seq, cnt in variants_counter.most_common(12):
        meta = variant_examples[seq]
        variants_out.append({
            "variant_path": " -> ".join(seq),
            "stages": list(seq),
            "file_count": cnt,
            "share_pct": round((cnt / total_j) * 100.0, 2),
            "is_rare_variant": cnt <= 2,
            "service_name": meta["service_name"],
            "workflow_code": meta["workflow_code"],
            "sample_conformance": meta["conformance_status"],
        })

    return {
        "total_journeys_mined": len(journeys),
        "unique_variants_count": len(variants_counter),
        "nodes": nodes_out,
        "edges": edges_out,
        "variants": variants_out,
    }


def detect_stage_bottlenecks_and_anomalies(
    journeys: List[Dict[str, Any]],
    baselines: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Data-driven bottleneck & statistical outlier screening:
    - Computes stage deviation = observed - comparable_median & dwell_ratio (zero-median safe)
    - Separates individual stage outliers (IQR / Robust Z / IF) from persistent stage/office bottlenecks
    """
    completed_base_lookup: Dict[Tuple[str, str, str, str, str], Dict[str, Any]] = {}
    stage_pooled_lookup: Dict[Tuple[str, str], List[float]] = {}

    for b in baselines:
        if b["observation_type"] != "COMPLETED" or b["is_insufficient_sample"]:
            continue
        k = (b["service_name"], b["workflow_code"], b["stage_id"], b["office_type"], b["period_label"])
        completed_base_lookup[k] = b
        stage_pooled_lookup.setdefault((b["service_name"], b["stage_id"]), []).append(float(b["median_days"] or 0.0))

    # Stage & Office x Stage aggregation
    stage_obs: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    office_stage_obs: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    stage_deviations: List[Dict[str, Any]] = []

    for j in journeys:
        total_el = max(0.01, float(j["total_elapsed_days"] or 0.01))
        for occ in j["stage_occurrences"]:
            st = occ["stage_id"]
            svc = j["service_name"]
            b = completed_base_lookup.get((svc, j["workflow_code"], st, j["office_type"], j["period_label"]))
            peer_med = (
                float(b["median_days"])
                if b and b["median_days"] is not None
                else (
                    float(np.median(stage_pooled_lookup[(svc, st)]))
                    if (svc, st) in stage_pooled_lookup
                    else None
                )
            )
            peer_iqr = float(b["iqr_days"]) if b and b["iqr_days"] is not None else 0.0
            peer_mad = float(b["mad_days"]) if b and b["mad_days"] is not None else 0.0
            peer_p90 = float(b["p90_days"]) if b and b["p90_days"] is not None else None
            obs_d = float(occ["dwell_days"])

            deviation = round(obs_d - peer_med, 4) if peer_med is not None else None
            ratio = round(obs_d / peer_med, 4) if (peer_med is not None and peer_med > 1e-6) else None
            mod_z = (
                round(0.6745 * (obs_d - peer_med) / peer_mad, 3)
                if (peer_med is not None and peer_mad > 1e-6)
                else 0.0
            )
            share_pct = round(min(100.0, (obs_d / total_el) * 100.0), 2)

            rec_entry = {
                "file_ref_pseudo": j["file_ref_pseudo"],
                "office_name": j["office_name"],
                "department": j["department"],
                "service_name": svc,
                "workflow_version": j["workflow_version"],
                "period_label": j["period_label"],
                "stage_id": st,
                "stage_name": occ["stage_name"],
                "dwell_days": obs_d,
                "expected_days": occ["expected_days"],
                "baseline_median": peer_med,
                "deviation_days": deviation,
                "dwell_ratio": ratio,
                "modified_z": mod_z,
                "duration_share_pct": share_pct,
                "is_pending": occ["is_pending"],
                "is_rework": occ["is_rework"],
                "is_hold": occ["is_hold"],
                "hold_type": occ["hold_type"],
                "is_discretionary": occ["is_discretionary"],
                "queue_wait_days": occ["queue_wait_days"],
                "iqr_outlier": bool(peer_med is not None and obs_d > (peer_med + 1.5 * max(peer_iqr, 1.0) + 2.0)),
                "p90_outlier": bool(peer_p90 is not None and obs_d > max(peer_p90 * 1.4, peer_p90 + 4.0)),
            }
            stage_obs.setdefault((svc, st), []).append(rec_entry)
            office_stage_obs.setdefault((j["office_name"], svc, st), []).append(rec_entry)

            if rec_entry["iqr_outlier"] or rec_entry["p90_outlier"] or mod_z >= 3.5:
                stage_deviations.append(rec_entry)

    # Fit stage-level IsolationForest ONLY on cohorts with n >= MIN_IF_SAMPLES
    if_stage_flags = 0
    for (svc, st), rows in stage_obs.items():
        if len(rows) < MIN_IF_SAMPLES:
            continue
        X = np.array(
            [
                [
                    r["dwell_days"],
                    r["dwell_ratio"] if r["dwell_ratio"] is not None else 1.0,
                    r["duration_share_pct"],
                    1.0 if r["is_rework"] else 0.0,
                ]
                for r in rows
            ],
            dtype=float,
        )
        iso = IsolationForest(n_estimators=100, contamination=0.08, random_state=20261209)
        preds = iso.fit_predict(X)
        for r, p in zip(rows, preds):
            if p == -1 and r["dwell_days"] > max(2.0, (r["expected_days"] or 1.0) * 1.5):
                r["isolation_forest_outlier"] = True
                if_stage_flags += 1
                if r not in stage_deviations:
                    stage_deviations.append(r)

    # Identify Persistent Stage Bottlenecks & Office x Stage Bottlenecks
    stage_bottlenecks: List[Dict[str, Any]] = []
    for (svc, st), rows in sorted(stage_obs.items()):
        if len(rows) < MIN_BASELINE_SAMPLES:
            continue
        dwells = np.array([r["dwell_days"] for r in rows], dtype=float)
        med_d = float(np.median(dwells))
        p90_d = float(np.percentile(dwells, 90))
        iqr_d = float(np.percentile(dwells, 75) - np.percentile(dwells, 25))
        pending_cnt = sum(1 for r in rows if r["is_pending"])
        rework_cnt = sum(1 for r in rows if r["is_rework"])
        avg_share = float(np.mean([r["duration_share_pct"] for r in rows]))
        exp_vals = [r["expected_days"] for r in rows if r["expected_days"] is not None]
        exp_med = float(np.median(exp_vals)) if exp_vals else None
        periods_delayed = {
            r["period_label"] for r in rows
            if (exp_med is not None and r["dwell_days"] > exp_med * 1.5) or r["iqr_outlier"]
        }

        # Do NOT label stage as bottleneck merely because it's naturally longer than another stage;
        # require elevated share + exceedance over verified expected time or P90/pending backlog
        exceeds_expected = exp_med is not None and med_d > exp_med * 1.35
        high_tail_share = p90_d > max(8.0, (exp_med or 5.0) * 2.0) and avg_share >= 35.0
        high_pending = pending_cnt >= max(3, int(0.25 * len(rows)))

        if exceeds_expected or high_tail_share or high_pending:
            scope_type = (
                "SERVICE_WIDE_RECURRING_BOTTLENECK"
                if len(periods_delayed) >= 2
                else "PERSISTENT_STAGE_BOTTLENECK"
            )
            stage_bottlenecks.append({
                "bottleneck_scope": scope_type,
                "service_name": svc,
                "stage_id": st,
                "stage_name": rows[0]["stage_name"],
                "department": rows[0]["department"],
                "sample_size": len(rows),
                "median_dwell_days": round(med_d, 2),
                "p90_dwell_days": round(p90_d, 2),
                "iqr_days": round(iqr_d, 2),
                "expected_days": exp_med,
                "pending_count": pending_cnt,
                "rework_count": rework_cnt,
                "rework_rate_pct": round((rework_cnt / len(rows)) * 100.0, 2),
                "avg_duration_share_pct": round(avg_share, 2),
                "recurring_periods": sorted(periods_delayed),
                "evidence_quality": "High" if len(rows) >= 20 else "Moderate",
                "recommended_action": (
                    f"Review resource allocation, automated deadline alerts, and digital verification rules for {st} in {svc}."
                ),
            })

    office_bottlenecks: List[Dict[str, Any]] = []
    for (off_name, svc, st), rows in sorted(office_stage_obs.items()):
        if len(rows) < MIN_PRIVACY_CELL_SIZE:
            continue
        dwells = np.array([r["dwell_days"] for r in rows], dtype=float)
        med_off = float(np.median(dwells))
        p90_off = float(np.percentile(dwells, 90))
        peer_rows = stage_obs.get((svc, st), [])
        peer_med = float(np.median([r["dwell_days"] for r in peer_rows])) if peer_rows else med_off
        if med_off > max(peer_med * 1.45, peer_med + 4.0) or sum(1 for r in rows if r["is_pending"]) >= max(3, int(len(rows) * 0.4)):
            office_bottlenecks.append({
                "bottleneck_scope": "OFFICE_LEVEL_BOTTLENECK",
                "office_name": off_name,
                "service_name": svc,
                "stage_id": st,
                "department": rows[0]["department"],
                "sample_size": len(rows),
                "median_dwell_days": round(med_off, 2),
                "p90_dwell_days": round(p90_off, 2),
                "peer_median_days": round(peer_med, 2),
                "deviation_days": round(med_off - peer_med, 2),
                "pending_count": sum(1 for r in rows if r["is_pending"]),
                "rework_rate_pct": round((sum(1 for r in rows if r["is_rework"]) / len(rows)) * 100.0, 2),
                "recommended_action": f"Inspect desk backlog & manual holds at {off_name} for {st}.",
            })

    stage_bottlenecks.sort(key=lambda x: (x["p90_dwell_days"], x["pending_count"]), reverse=True)
    office_bottlenecks.sort(key=lambda x: x["deviation_days"], reverse=True)
    stage_deviations.sort(key=lambda x: x["dwell_days"], reverse=True)

    return {
        "stage_bottlenecks": stage_bottlenecks,
        "office_bottlenecks": office_bottlenecks,
        "individual_stage_outliers": stage_deviations[:35],
        "isolation_forest_stage_flags": if_stage_flags,
    }


def build_workflow_heatmaps(journeys: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Build real Office x Stage, Service x Stage, Period x Stage, and Desk x Stage heatmaps with privacy suppression."""
    def _agg_grid(dim_key: str) -> List[Dict[str, Any]]:
        cells: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        for j in journeys:
            for o in j["stage_occurrences"]:
                dim_val = o["officer_role"] if dim_key == "desk" else j.get(dim_key, "Unspecified")
                cells.setdefault((str(dim_val), o["stage_id"]), []).append(o)
        out: List[Dict[str, Any]] = []
        for (dval, st), occs in sorted(cells.items()):
            n = len(occs)
            suppressed = n < MIN_PRIVACY_CELL_SIZE
            if suppressed:
                out.append({
                    "dimension": dval,
                    "stage_id": st,
                    "sample_size": n,
                    "is_suppressed": True,
                    "median_dwell_days": None,
                    "p90_dwell_days": None,
                    "pending_count": None,
                    "rework_rate_pct": None,
                })
                continue
            arr = np.array([float(x["dwell_days"]) for x in occs], dtype=float)
            out.append({
                "dimension": dval,
                "stage_id": st,
                "sample_size": n,
                "is_suppressed": False,
                "median_dwell_days": round(float(np.median(arr)), 2),
                "p90_dwell_days": round(float(np.percentile(arr, 90)), 2) if n >= MIN_BASELINE_SAMPLES else None,
                "pending_count": sum(1 for x in occs if x["is_pending"]),
                "rework_rate_pct": round((sum(1 for x in occs if x["is_rework"]) / n) * 100.0, 2),
            })
        return out

    return {
        "office_x_stage": _agg_grid("office_name"),
        "service_x_stage": _agg_grid("service_name"),
        "period_x_stage": _agg_grid("period_label"),
        "desk_x_stage": _agg_grid("desk"),
        "small_sample_threshold": MIN_PRIVACY_CELL_SIZE,
    }


def analyze_discretionary_and_desks(journeys: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Analyze discretionary steps & pseudonymous desks safely without public officer rankings or corruption scores."""
    disc_buckets: Dict[str, List[Dict[str, Any]]] = {}
    desk_buckets: Dict[str, List[Dict[str, Any]]] = {}

    for j in journeys:
        for o in j["stage_occurrences"]:
            if o["is_discretionary"]:
                disc_buckets.setdefault(o["stage_id"], []).append(o)
            role = o["officer_role"] or "Desk Role Unspecified"
            desk_buckets.setdefault(role, []).append(o)

    discretionary_summary: List[Dict[str, Any]] = []
    for st, occs in sorted(disc_buckets.items()):
        n = len(occs)
        arr = np.array([float(x["dwell_days"]) for x in occs], dtype=float)
        hold_cnt = sum(1 for x in occs if x["is_hold"])
        rework_cnt = sum(1 for x in occs if x["is_rework"])
        discretionary_summary.append({
            "stage_id": st,
            "stage_name": occs[0]["stage_name"],
            "sample_size": n,
            "median_dwell_days": round(float(np.median(arr)), 2),
            "iqr_days": round(float(np.percentile(arr, 75) - np.percentile(arr, 25)), 2),
            "manual_hold_rate_pct": round((hold_cnt / max(1, n)) * 100.0, 2),
            "rework_rate_pct": round((rework_cnt / max(1, n)) * 100.0, 2),
            "digitization_opportunities": [
                "Standardized verification checklist & digital criteria",
                "Faceless peer queue allocation where permitted under Sakala/Department SOP",
            ],
            "interpretation_note": "Discretionary stages often require contextual verification; metrics track administrative variance, never misconduct.",
        })

    desk_summary: List[Dict[str, Any]] = []
    for role, occs in sorted(desk_buckets.items()):
        n = len(occs)
        if n < MIN_PRIVACY_CELL_SIZE:
            continue
        arr = np.array([float(x["dwell_days"]) for x in occs], dtype=float)
        pend = sum(1 for x in occs if x["is_pending"])
        comp = n - pend
        trf = sum(1 for x in occs if x["transfer_to_desk"])
        rw = sum(1 for x in occs if x["is_rework"])
        desk_summary.append({
            "desk_role_pseudo": role,
            "assigned_occurrences": n,
            "completed_count": comp,
            "pending_count": pend,
            "median_dwell_days": round(float(np.median(arr)), 2),
            "p90_dwell_days": round(float(np.percentile(arr, 90)), 2) if n >= MIN_BASELINE_SAMPLES else None,
            "transfer_frequency_pct": round((trf / n) * 100.0, 2),
            "rework_frequency_pct": round((rw / n) * 100.0, 2),
            "governance_guardrail": "Pseudonymous operational workload view; not an individual officer ranking.",
        })

    return {
        "discretionary_stages": discretionary_summary,
        "desk_workloads": sorted(desk_summary, key=lambda x: x["assigned_occurrences"], reverse=True),
        "privacy_notice": "Subgroups below 3 records are suppressed; no named officer rankings, misconduct allegations, or individual fault scores are generated.",
    }


def generate_workflow_recommendations(
    *,
    bottlenecks: Dict[str, Any],
    fifo_res: Dict[str, Any],
    discretionary_res: Dict[str, Any],
    conformance_summary: Dict[str, int],
    journeys_count: int,
    period_label: str,
    source_classification: str,
) -> List[Dict[str, Any]]:
    recs: List[Dict[str, Any]] = []

    for b in bottlenecks.get("stage_bottlenecks", [])[:4]:
        recs.append({
            "source_classification": source_classification,
            "period_label": period_label,
            "service_name": b["service_name"],
            "stage_id": b["stage_id"],
            "office_scope": "Service-Wide Peer Cohort",
            "recommendation_type": "BOTTLENECK_QUEUE_TRIAGE",
            "finding_summary": f"Stage {b['stage_name']} shows P90 dwell of {b['p90_dwell_days']}d (median {b['median_dwell_days']}d vs expected {b['expected_days']}d; {b['pending_count']} pending).",
            "measured_evidence": f"n={b['sample_size']} stage visits; duration share {b['avg_duration_share_pct']}%; rework rate {b['rework_rate_pct']}%.",
            "expected_objective": "Reduce pending stage queue aging and improve Sakala statutory SLA predictability.",
            "implementation_dependencies": "Department SLA monitoring dashboard & automated queue alert configuration.",
            "legal_considerations": "Maintain statutory inspection checklist requirements under Karnataka Sakala Rules.",
            "data_limitations": "Reflects qualitative prioritization from observed event timestamps; no budget/ROI table modeled.",
            "priority": "High" if b["pending_count"] >= 5 else "Moderate",
        })

    if fifo_res.get("potential_fifo_deviations", 0) > 0:
        top_f = fifo_res["findings"][0]
        recs.append({
            "source_classification": source_classification,
            "period_label": period_label,
            "service_name": "Cross-Service Queue Management",
            "stage_id": top_f["stage_id"],
            "office_scope": top_f["office_name"],
            "recommendation_type": "AUTOMATED_FIFO_ALLOCATION",
            "finding_summary": f"Detected {fifo_res['potential_fifo_deviations']} potential FIFO processing-start order deviations among NORMAL priority queues.",
            "measured_evidence": f"{top_f['out_of_order_starts']}/{top_f['queue_sample_size']} out-of-order starts ({top_f['deviation_rate_pct']}%) in {top_f['stage_id']}.",
            "expected_objective": "Promote equitable oldest-first queue allocation with auditable exception codes.",
            "implementation_dependencies": "Digital work_start queue dispatch integration with documented statutory priority tags.",
            "legal_considerations": "Preserve statutory senior-citizen/emergency priority exemptions cleanly via exception_ref.",
            "data_limitations": "Requires verified assignment & work_start timestamps; citizen holds excluded.",
            "priority": "High",
        })

    for d in discretionary_res.get("discretionary_stages", [])[:2]:
        if d["manual_hold_rate_pct"] >= 10.0 or d["iqr_days"] >= 5.0:
            recs.append({
                "source_classification": source_classification,
                "period_label": period_label,
                "service_name": "Discretionary Verification Workflows",
                "stage_id": d["stage_id"],
                "office_scope": "Departmental Desks",
                "recommendation_type": "STANDARDIZED_DIGITAL_CRITERIA",
                "finding_summary": f"Discretionary step {d['stage_name']} has IQR {d['iqr_days']}d and manual hold rate {d['manual_hold_rate_pct']}%.",
                "measured_evidence": f"n={d['sample_size']}; rework rate {d['rework_rate_pct']}%; median dwell {d['median_dwell_days']}d.",
                "expected_objective": "Standardize inspection criteria and structured digital citizen hold notices.",
                "implementation_dependencies": "Departmental SOP digitization & faceless random desk routing.",
                "legal_considerations": "Quasi-judicial revenue inspections must preserve statutory reasoned order requirements.",
                "data_limitations": "High variance may also reflect genuine case complexity not encoded in event logs.",
                "priority": "Moderate",
            })

    if conformance_summary.get("POTENTIAL_DEVIATION", 0) > 0:
        recs.append({
            "source_classification": source_classification,
            "period_label": period_label,
            "service_name": "Workflow Conformance & Audit",
            "stage_id": "ALL_MANDATORY_STAGES",
            "office_scope": "All Tracked Offices",
            "recommendation_type": "DIGITAL_MANDATORY_GATES",
            "finding_summary": f"{conformance_summary['POTENTIAL_DEVIATION']} of {journeys_count} files showed missing mandatory stages or disallowed transitions.",
            "measured_evidence": f"Deterministic conformance evaluation against versioned WorkflowDefinitions.",
            "expected_objective": "Enforce structured workflow state gates and mandatory exception_ref capture.",
            "implementation_dependencies": "eOffice / Seva Sindhu workflow gate validation rules.",
            "legal_considerations": "Authorized emergency overrides remain valid when tagged with approved exception codes.",
            "data_limitations": "Partial telemetry logs are classified separately as INCOMPLETE_EVENT_LOG.",
            "priority": "High",
        })

    return recs


def run_workflow_intelligence_pipeline(
    db: Session,
    *,
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
    period_label: Optional[str] = None,
    force: bool = False,
    triggered_by: Optional[int] = None,
    reporting_now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Reconstruct file journeys, compute dwell/queue baselines, discover process graphs,
    check conformance, detect bottlenecks/FIFO deviations, and persist idempotently.
    """
    sig = _compute_workflow_signature(
        db, source_classification=source_classification, period_label=period_label
    )
    if not force:
        prev = (
            db.query(WorkflowCalculationRun)
            .filter(
                WorkflowCalculationRun.input_signature == sig,
                WorkflowCalculationRun.source_classification == source_classification,
                WorkflowCalculationRun.status == "COMPLETED",
            )
            .order_by(WorkflowCalculationRun.calc_run_id.desc())
            .first()
        )
        if prev:
            return {
                "status": "SKIPPED_IDEMPOTENT",
                "run_uuid": prev.run_uuid,
                "calc_run_id": prev.calc_run_id,
                "source_classification": source_classification,
                "period_label": period_label or "ALL_PERIODS",
                "summary": _jload(prev.summary_json, {}),
            }

    raw_events = (
        db.query(WorkflowEvent)
        .filter(WorkflowEvent.source_classification == source_classification)
        .all()
    )
    valid_events, excluded_events = validate_and_filter_raw_events(raw_events)
    definitions = (
        db.query(WorkflowDefinition)
        .filter(WorkflowDefinition.source_classification == source_classification)
        .all()
    )
    offices_all = db.query(Office).all()
    offices_map: Dict[Any, Office] = {}
    for o in offices_all:
        offices_map[o.office_id] = o
        offices_map[o.office_code] = o

    verified_holidays, hols_verified = load_verified_holiday_dates(db)

    by_file: Dict[str, List[WorkflowEvent]] = {}
    for ev in valid_events:
        by_file.setdefault(ev.file_ref_pseudo.strip(), []).append(ev)

    journeys: List[Dict[str, Any]] = []
    for fref, f_evs in sorted(by_file.items()):
        j = reconstruct_file_journey(
            fref,
            f_evs,
            definitions,
            offices_map,
            verified_holidays,
            hols_verified,
            reporting_now=reporting_now,
        )
        if period_label and j["period_label"] != period_label:
            continue
        journeys.append(j)

    run_uuid = f"WF-{uuid.uuid4().hex[:12].upper()}"
    calc_run = WorkflowCalculationRun(
        run_uuid=run_uuid,
        input_signature=sig,
        source_classification=source_classification,
        period_label=period_label or "ALL_PERIODS",
        status="RUNNING",
        events_processed=len(valid_events),
        events_excluded_invalid=len(excluded_events),
        triggered_by=triggered_by,
    )
    db.add(calc_run)
    db.flush()

    baselines = compute_comparable_stage_baselines(journeys)
    process_graph = discover_process_graph(journeys)
    bottleneck_res = detect_stage_bottlenecks_and_anomalies(journeys, baselines)
    fifo_res = analyze_fifo_queues(journeys)
    heatmaps = build_workflow_heatmaps(journeys)
    disc_desks = analyze_discretionary_and_desks(journeys)

    conformance_counts = Counter(j["conformance_status"] for j in journeys)
    completion_counts = Counter(j["completion_status"] for j in journeys)
    total_rework_files = sum(1 for j in journeys if j["rework_count"] > 0)

    # Clear prior cached snapshots for same source scope before persisting latest calculation
    db.query(ReconstructedFileJourney).filter(
        ReconstructedFileJourney.source_classification == source_classification
    ).delete(synchronize_session=False)
    db.query(WorkflowStageBaseline).filter(
        WorkflowStageBaseline.source_classification == source_classification
    ).delete(synchronize_session=False)
    db.query(WorkflowRecommendation).filter(
        WorkflowRecommendation.source_classification == source_classification
    ).delete(synchronize_session=False)

    for j in journeys:
        db.add(ReconstructedFileJourney(
            calc_run_id=calc_run.calc_run_id,
            file_ref_pseudo=j["file_ref_pseudo"],
            workflow_code=j["workflow_code"],
            workflow_version=j["workflow_version"],
            service_name=j["service_name"],
            office_code=j["office_code"],
            office_name=j["office_name"],
            department=j["department"],
            district=j["district"],
            period_label=j["period_label"],
            source_classification=source_classification,
            priority_category=j["priority_category"],
            completion_status=j["completion_status"],
            conformance_status=j["conformance_status"],
            total_elapsed_days=j["total_elapsed_days"],
            active_processing_days=j["active_processing_days"],
            queue_wait_days=j["queue_wait_days"],
            hold_days=j["hold_days"],
            rework_count=j["rework_count"],
            transfer_count=j["transfer_count"],
            stage_occurrences_json=json.dumps(j["stage_occurrences"], ensure_ascii=False),
            conformance_findings_json=json.dumps(j["conformance_findings"], ensure_ascii=False),
            data_quality_notes=j["data_quality_notes"],
        ))

    for b in baselines:
        db.add(WorkflowStageBaseline(
            calc_run_id=calc_run.calc_run_id,
            service_name=b["service_name"],
            workflow_code=b["workflow_code"],
            workflow_version=b["workflow_version"],
            stage_id=b["stage_id"],
            office_type=b["office_type"],
            period_label=b["period_label"],
            priority_category=b["priority_category"],
            source_classification=source_classification,
            observation_type=b["observation_type"],
            sample_size=b["sample_size"],
            mean_days=b["mean_days"],
            median_days=b["median_days"],
            min_days=b["min_days"],
            max_days=b["max_days"],
            std_days=b["std_days"],
            p75_days=b["p75_days"],
            p90_days=b["p90_days"],
            p95_days=b["p95_days"],
            iqr_days=b["iqr_days"],
            mad_days=b["mad_days"],
            is_insufficient_sample=b["is_insufficient_sample"],
            pending_count=b["pending_count"],
            throughput_count=b["throughput_count"],
            wip_count=b["wip_count"],
        ))

    recs = generate_workflow_recommendations(
        bottlenecks=bottleneck_res,
        fifo_res=fifo_res,
        discretionary_res=disc_desks,
        conformance_summary=dict(conformance_counts),
        journeys_count=len(journeys),
        period_label=period_label or "2026-Q4",
        source_classification=source_classification,
    )
    for rec in recs:
        db.add(WorkflowRecommendation(calc_run_id=calc_run.calc_run_id, **rec))

    summary_payload = {
        "files_reconstructed": len(journeys),
        "events_valid": len(valid_events),
        "events_excluded_invalid": len(excluded_events),
        "excluded_reasons": dict(Counter(e["reason"] for e in excluded_events)),
        "completion_counts": dict(completion_counts),
        "conformance_counts": dict(conformance_counts),
        "rework_files_count": total_rework_files,
        "stage_bottlenecks_count": len(bottleneck_res["stage_bottlenecks"]),
        "office_bottlenecks_count": len(bottleneck_res["office_bottlenecks"]),
        "fifo_deviations_count": fifo_res["potential_fifo_deviations"],
        "unique_variants_count": process_graph["unique_variants_count"],
        "holidays_verified": hols_verified,
    }

    calc_run.files_reconstructed = len(journeys)
    calc_run.status = "COMPLETED"
    calc_run.completed_at = datetime.now(timezone.utc)
    calc_run.summary_json = json.dumps(summary_payload, ensure_ascii=False)
    db.add(AuditLog(user_id=triggered_by, action=f"WORKFLOW_PIPELINE_RUN:{source_classification}:{len(journeys)}"))
    db.commit()

    return {
        "status": "COMPLETED",
        "run_uuid": run_uuid,
        "calc_run_id": calc_run.calc_run_id,
        "source_classification": source_classification,
        "period_label": period_label or "ALL_PERIODS",
        "summary": summary_payload,
        "journeys": journeys,
        "baselines": baselines,
        "process_graph": process_graph,
        "bottlenecks": bottleneck_res,
        "fifo_analysis": fifo_res,
        "heatmaps": heatmaps,
        "discretionary_and_desks": disc_desks,
        "recommendations": recs,
        "excluded_events": excluded_events[:25],
    }
