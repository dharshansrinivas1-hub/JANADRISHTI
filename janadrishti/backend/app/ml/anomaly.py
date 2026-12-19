"""Phase 6 Administrative Anomaly Detection (Isolation Forest + IQR + MAD / Robust Z-Score + Service Baselines)."""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.models import (
    AdministrativeAnomaly,
    Grievance,
    MLExecutionRun,
    Office,
    Service,
    ServiceTransaction,
)

logger = logging.getLogger(__name__)

_MIN_GROUP_SAMPLES = 5


def _normalize_service_name(name: Optional[str]) -> str:
    if not name:
        return "General Service"
    return name.split(" (")[0].strip()


def _mad_and_modified_z(values: np.ndarray) -> Tuple[float, float, np.ndarray]:
    """
    Compute Median, Median Absolute Deviation (MAD), and Modified Robust Z-Scores.
    Handles MAD == 0 cleanly without division by zero.
    """
    med = float(np.median(values))
    abs_dev = np.abs(values - med)
    mad = float(np.median(abs_dev))
    if mad <= 1e-9:
        return med, 0.0, np.zeros_like(values, dtype=float)
    z_scores = 0.6745 * (values - med) / mad
    return med, mad, z_scores


def _optional_gemini_anomaly_explanation(
    *,
    office_name: str,
    service_name: str,
    anomaly_type: str,
    observed: float,
    baseline: float,
    sample_size: int,
    source_classification: str,
) -> Optional[str]:
    if (
        source_classification == "AUTHORIZED_INTERNAL_GOVERNMENT"
        or not janadrishti_ai.has_api
        or janadrishti_ai.client is None
    ):
        return None
    prompt = (
        "Provide one neutral, non-accusatory administrative review hypothesis (under 28 words) for an automated ML anomaly flag. "
        "Never mention corruption, bribery, fraud, or individual staff fault. "
        f"Context: office={office_name}, service={service_name}, pattern={anomaly_type}, observed={observed:.2f}, peer_baseline={baseline:.2f}, n={sample_size}."
    )
    try:
        resp = janadrishti_ai.client.models.generate_content(
            model=janadrishti_ai.model_name,
            contents=prompt,
        )
        txt = (getattr(resp, "text", None) or "").strip()
        if txt:
            return txt[:260]
    except Exception as exc:
        logger.debug("Optional Gemini anomaly explanation skipped (%s)", type(exc).__name__)
    return None


def _quarter_from_date(date_str: Optional[str]) -> str:
    if date_str and len(date_str) >= 7:
        try:
            y = int(date_str[:4])
            m = int(date_str[5:7])
            return f"{y}-Q{((m - 1) // 3) + 1}"
        except ValueError:
            pass
    return "2026-Q4"


def _compute_anomaly_signature(
    *,
    source_classification: str,
    period_label: Optional[str],
    tx_rows: List[Tuple[ServiceTransaction, Optional[Office], Optional[Service]]],
) -> str:
    parts = [f"{source_classification}:{period_label or 'ALL'}:{len(tx_rows)}"]
    for tx, off, svc in tx_rows:
        p_lbl = _quarter_from_date(tx.application_date)
        parts.append(
            f"{tx.transaction_id}:{tx.processing_duration_days}:{tx.sla_breached}:{tx.application_status}:{p_lbl}:"
            f"{off.office_name if off else ''}:{svc.service_name if svc else ''}"
        )
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def run_administrative_anomaly_detection(
    db: Session,
    *,
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
    period_label: Optional[str] = None,
    use_gemini_explanation: bool = False,
    actor_id: Optional[int] = None,
    force_rerun: bool = False,
    seed: int = 20261209,
) -> Dict[str, Any]:
    """
    Detect statistically unusual processing durations, breach surges, variance spikes, and multi-feature
    office-service anomalies using Isolation Forest alongside IQR, Modified Z-Score (MAD), and 90th-percentile baselines.
    """
    q = (
        db.query(ServiceTransaction, Office, Service)
        .outerjoin(Office, ServiceTransaction.office_id == Office.office_id)
        .outerjoin(Service, ServiceTransaction.service_id == Service.service_id)
        .filter(ServiceTransaction.source_classification == source_classification)
    )
    all_rows = q.order_by(ServiceTransaction.transaction_id.asc()).all()
    if period_label:
        raw_rows = [
            row for row in all_rows if _quarter_from_date(row[0].application_date) == period_label
        ]
    else:
        raw_rows = all_rows

    input_sig = _compute_anomaly_signature(
        source_classification=source_classification,
        period_label=period_label,
        tx_rows=raw_rows,
    )

    if not force_rerun:
        prev_run = (
            db.query(MLExecutionRun)
            .filter(
                MLExecutionRun.model_purpose == "ANOMALY_DETECTION",
                MLExecutionRun.input_signature == input_sig,
                MLExecutionRun.status == "COMPLETED",
            )
            .order_by(MLExecutionRun.ml_run_id.desc())
            .first()
        )
        if prev_run:
            existing_anomalies = (
                db.query(AdministrativeAnomaly)
                .filter(AdministrativeAnomaly.run_uuid == prev_run.run_uuid)
                .order_by(AdministrativeAnomaly.anomaly_score.desc())
                .all()
            )
            return {
                "run_uuid": prev_run.run_uuid,
                "idempotent_cache_hit": True,
                "source_classification": source_classification,
                "period_label": period_label or "ALL_PERIODS",
                "summary": json.loads(prev_run.summary_json) if isinstance(prev_run.summary_json, str) else (prev_run.summary_json or {}),
                "anomalies": [_serialize_anomaly(a) for a in existing_anomalies],
            }

    # Filter negative/invalid durations cleanly while retaining legitimate extreme delays
    valid_records: List[Dict[str, Any]] = []
    excluded_invalid = 0
    for tx, off, svc in raw_rows:
        days = tx.processing_duration_days
        if days is None or days < 0:
            excluded_invalid += 1
            continue
        if tx.application_date and tx.completion_date and tx.completion_date < tx.application_date:
            excluded_invalid += 1
            continue
        p_lbl = _quarter_from_date(tx.application_date)
        st_up = (tx.application_status or "").upper()
        is_esc = 1.0 if ("APPEAL" in st_up or "ESCALAT" in st_up) else 0.0
        valid_records.append({
            "tx_id": tx.transaction_id,
            "office_name": off.office_name if off else "Unspecified Office",
            "department": off.department_name if off else (svc.department if svc else "General Department"),
            "district": off.district if off else "Karnataka",
            "service_name": _normalize_service_name(svc.service_name if svc else None),
            "period_label": p_lbl,
            "processing_days": float(days),
            "is_breached": 1.0 if tx.sla_breached else 0.0,
            "is_escalated": is_esc,
        })

    run_uuid = str(uuid.uuid4())
    run_row = MLExecutionRun(
        run_uuid=run_uuid,
        input_signature=input_sig,
        model_purpose="ANOMALY_DETECTION",
        source_classification=source_classification,
        period_label=period_label or "ALL_PERIODS",
        status="RUNNING",
        records_evaluated=len(valid_records),
        triggered_by=actor_id,
    )
    db.add(run_row)
    db.flush()

    if len(valid_records) < _MIN_GROUP_SAMPLES:
        summary = {
            "status": "INSUFFICIENT_SAMPLE",
            "valid_records": len(valid_records),
            "excluded_invalid_records": excluded_invalid,
            "anomalies_detected": 0,
            "method_breakdown": {},
        }
        run_row.status = "COMPLETED"
        run_row.summary_json = json.dumps(summary, ensure_ascii=False)
        run_row.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "run_uuid": run_uuid,
            "idempotent_cache_hit": False,
            "source_classification": source_classification,
            "period_label": period_label or "ALL_PERIODS",
            "summary": summary,
            "anomalies": [],
        }

    # Aggregate into (office_name, service_name, period_label) cohorts AND compute service-normalized baselines
    svc_period_groups: Dict[Tuple[str, str], List[float]] = {}
    cohort_buckets: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}

    for rec in valid_records:
        svc_period_groups.setdefault((rec["service_name"], rec["period_label"]), []).append(rec["processing_days"])
        cohort_buckets.setdefault((rec["office_name"], rec["service_name"], rec["period_label"]), []).append(rec)

    svc_baselines: Dict[Tuple[str, str], Dict[str, float]] = {}
    skipped_small_svc_groups = 0
    for (svc_name, p_lbl), durations in svc_period_groups.items():
        if len(durations) < _MIN_GROUP_SAMPLES:
            skipped_small_svc_groups += 1
            continue
        arr = np.array(durations, dtype=float)
        q1 = float(np.percentile(arr, 25))
        q3 = float(np.percentile(arr, 75))
        iqr = max(0.0, q3 - q1)
        p90 = float(np.percentile(arr, 90))
        med, mad, _ = _mad_and_modified_z(arr)
        mean_val = float(np.mean(arr))
        std_val = float(np.std(arr))
        svc_baselines[(svc_name, p_lbl)] = {
            "count": float(len(arr)),
            "median": med,
            "mad": mad,
            "mean": mean_val,
            "std": std_val,
            "q1": q1,
            "q3": q3,
            "iqr": iqr,
            "iqr_upper": q3 + 1.5 * iqr,
            "p90": p90,
        }

    # Build cohort feature table for multi-feature Isolation Forest
    cohort_rows: List[Dict[str, Any]] = []
    for (off_name, svc_name, p_lbl), items in sorted(cohort_buckets.items()):
        if len(items) < 3:
            continue
        base = svc_baselines.get((svc_name, p_lbl))
        if not base:
            continue
        d_arr = np.array([x["processing_days"] for x in items], dtype=float)
        med_off = float(np.median(d_arr))
        p90_off = float(np.percentile(d_arr, 90))
        iqr_off = float(np.percentile(d_arr, 75) - np.percentile(d_arr, 25))
        breach_rate = float(np.mean([x["is_breached"] for x in items])) * 100.0
        esc_rate = float(np.mean([x["is_escalated"] for x in items])) * 100.0

        # Robust Z-score of office median vs service distribution
        if base["mad"] > 1e-9:
            mod_z = float(0.6745 * (med_off - base["median"]) / base["mad"])
        else:
            # MAD == 0 handled safely using spread / tolerance without division by zero
            mod_z = 0.0

        cohort_rows.append({
            "office_name": off_name,
            "service_name": svc_name,
            "department": items[0]["department"],
            "district": items[0]["district"],
            "period_label": p_lbl,
            "sample_size": len(items),
            "median_days": round(med_off, 2),
            "p90_days": round(p90_off, 2),
            "iqr_days": round(iqr_off, 2),
            "breach_rate_pct": round(breach_rate, 2),
            "escalation_rate_pct": round(esc_rate, 2),
            "svc_median_days": round(base["median"], 2),
            "svc_iqr_upper": round(base["iqr_upper"], 2),
            "svc_p90": round(base["p90"], 2),
            "svc_mad": round(base["mad"], 2),
            "modified_z_score": round(mod_z, 3),
            "ratio_to_svc_median": round(med_off / max(base["median"], 1.0), 3),
        })

    # Fit Isolation Forest across cohort multi-feature vectors
    if_labels = [1] * len(cohort_rows)
    if_scores = [0.0] * len(cohort_rows)
    if len(cohort_rows) >= 6:
        X_mat = np.array(
            [
                [
                    c["ratio_to_svc_median"],
                    c["p90_days"] / max(c["svc_p90"], 1.0),
                    c["breach_rate_pct"] / 100.0,
                    c["iqr_days"] / max(c["svc_median_days"], 1.0),
                    c["escalation_rate_pct"] / 100.0,
                ]
                for c in cohort_rows
            ],
            dtype=float,
        )
        iso = IsolationForest(
            n_estimators=150,
            contamination=min(0.18, max(0.08, 3.0 / len(cohort_rows))),
            random_state=seed,
        )
        if_labels = list(iso.fit_predict(X_mat))
        # decision_function: negative = more anomalous -> convert to positive [0..1] anomaly severity
        raw_df = iso.decision_function(X_mat)
        if_scores = [round(float(np.clip(0.5 - s, 0.0, 1.0)), 4) for s in raw_df]

    # Persist detected anomalies across methods
    db.query(AdministrativeAnomaly).filter(
        AdministrativeAnomaly.source_classification == source_classification,
        AdministrativeAnomaly.period_label == (period_label or "ALL_PERIODS"),
    ).delete(synchronize_session=False)

    created_anomalies: List[Dict[str, Any]] = []
    method_counts: Dict[str, int] = {}

    for c, iso_lbl, iso_sc in zip(cohort_rows, if_labels, if_scores):
        triggered_methods: List[str] = []
        if iso_lbl == -1:
            triggered_methods.append("ISOLATION_FOREST")
        if c["modified_z_score"] >= 3.0:
            triggered_methods.append("MODIFIED_Z_SCORE")
        if c["median_days"] > max(c["svc_iqr_upper"], c["svc_median_days"] + 2.0) and c["svc_iqr_upper"] > 0:
            triggered_methods.append("IQR_OUTLIER")
        if c["p90_days"] > max(c["svc_p90"] * 1.35, c["svc_p90"] + 5.0):
            triggered_methods.append("P90_BASELINE")

        if not triggered_methods:
            continue

        primary_method = (
            "ISOLATION_FOREST_PLUS_STATISTICAL"
            if ("ISOLATION_FOREST" in triggered_methods and len(triggered_methods) > 1)
            else triggered_methods[0]
        )
        for m in triggered_methods:
            method_counts[m] = method_counts.get(m, 0) + 1

        if c["breach_rate_pct"] >= 45.0 and "ISOLATION_FOREST" in triggered_methods:
            anom_type = "Unusual Processing Pattern"
        elif c["p90_days"] > c["svc_p90"] * 1.35:
            anom_type = "Workflow Tail-Delay Anomaly (P90 Exceedance)"
        else:
            anom_type = "Requires Administrative Review"

        deviation = round(c["median_days"] - c["svc_median_days"], 2)
        composite_score = round(
            min(1.0, max(iso_sc, abs(c["modified_z_score"]) / 6.0, c["breach_rate_pct"] / 120.0)),
            4,
        )

        llm_exp = (
            _optional_gemini_anomaly_explanation(
                office_name=c["office_name"],
                service_name=c["service_name"],
                anomaly_type=anom_type,
                observed=c["median_days"],
                baseline=c["svc_median_days"],
                sample_size=c["sample_size"],
                source_classification=source_classification,
            )
            if use_gemini_explanation
            else None
        )

        explanation = llm_exp or (
            f"Observed median processing duration of {c['median_days']} days (P90: {c['p90_days']} days) "
            f"exceeds the same-service peer baseline median of {c['svc_median_days']} days "
            f"(P90 baseline: {c['svc_p90']} days, Modified Z-score: {c['modified_z_score']}). "
            f"Statistical hypothesis: workload congestion, manual desk handoffs, or document verification bottlenecks may be occurring."
        )
        rec_action = (
            "Requires Administrative Review: Audit workflow stage logs, check staff/portal backlog capacity, and inspect verification handoff rules."
        )
        limitations = (
            f"Evaluated on n={c['sample_size']} records in scope {source_classification}. "
            "Statistical anomaly signals indicate unusual administrative patterns only and do not establish misconduct or staff fault."
        )

        row = AdministrativeAnomaly(
            run_uuid=run_uuid,
            anomaly_type=anom_type,
            detection_method=primary_method,
            office_name=c["office_name"],
            service_name=c["service_name"],
            department=c["department"],
            district=c["district"],
            period_label=c["period_label"],
            source_classification=source_classification,
            observed_value=c["median_days"],
            baseline_value=c["svc_median_days"],
            deviation_magnitude=deviation,
            anomaly_score=composite_score,
            sample_size=c["sample_size"],
            feature_values_json=json.dumps(
                {
                    "median_days": c["median_days"],
                    "p90_days": c["p90_days"],
                    "iqr_days": c["iqr_days"],
                    "breach_rate_pct": c["breach_rate_pct"],
                    "escalation_rate_pct": c["escalation_rate_pct"],
                    "modified_z_score": c["modified_z_score"],
                    "triggered_methods": triggered_methods,
                    "isolation_forest_score": iso_sc,
                },
                ensure_ascii=False,
            ),
            explanation_text=explanation,
            recommended_action=rec_action,
            limitations=limitations,
            review_status="REQUIRES_ADMINISTRATIVE_REVIEW",
            model_version="phase6_if_iqr_mad_v1",
        )
        db.add(row)
        db.flush()
        created_anomalies.append(_serialize_anomaly(row))

    created_anomalies.sort(key=lambda x: x["anomaly_score"], reverse=True)
    summary = {
        "status": "COMPLETED",
        "valid_records": len(valid_records),
        "excluded_invalid_records": excluded_invalid,
        "skipped_small_service_groups": skipped_small_svc_groups,
        "cohorts_evaluated": len(cohort_rows),
        "anomalies_detected": len(created_anomalies),
        "method_breakdown": method_counts,
        "mad_zero_safe_groups": sum(1 for b in svc_baselines.values() if b["mad"] == 0.0),
    }
    run_row.status = "COMPLETED"
    run_row.summary_json = json.dumps(summary, ensure_ascii=False)
    run_row.completed_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "run_uuid": run_uuid,
        "idempotent_cache_hit": False,
        "source_classification": source_classification,
        "period_label": period_label or "ALL_PERIODS",
        "summary": summary,
        "anomalies": created_anomalies,
    }


def _serialize_anomaly(row: AdministrativeAnomaly) -> Dict[str, Any]:
    return {
        "anomaly_id": row.anomaly_id,
        "run_uuid": row.run_uuid,
        "anomaly_type": row.anomaly_type,
        "detection_method": row.detection_method,
        "office_name": row.office_name,
        "service_name": row.service_name,
        "department": row.department,
        "district": row.district,
        "period_label": row.period_label,
        "source_classification": row.source_classification,
        "observed_value": row.observed_value,
        "baseline_value": row.baseline_value,
        "deviation_magnitude": row.deviation_magnitude,
        "anomaly_score": row.anomaly_score,
        "sample_size": row.sample_size,
        "feature_values": json.loads(row.feature_values_json) if isinstance(row.feature_values_json, str) else (row.feature_values_json or {}),
        "explanation_text": row.explanation_text,
        "recommended_action": row.recommended_action,
        "limitations": row.limitations,
        "review_status": row.review_status,
        "model_version": row.model_version,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }
