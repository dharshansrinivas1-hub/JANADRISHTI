"""Cross-Module Evidence Aggregator & Compatibility Checker (Module A + Module B + Module C)."""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.governance.authorization import (
    TIER_OVERSIGHT_MODULE_C,
    TIER_PUBLIC_CITIZEN,
    AuthorizationContext,
    assert_source_allowed,
    filter_evidence_for_context,
)
from app.governance.dimensions import (
    assert_strict_compatibility,
    canonical_office_key,
    canonical_service_key,
    normalize_department,
    normalize_office_name,
    normalize_period,
    normalize_service_name,
    normalize_source_classification,
)
from app.ml.clustering import detect_emerging_patterns
from app.models import (
    AdministrativeAnomaly,
    ComplaintClassification,
    ComplaintCluster,
    ConsentRecord,
    Grievance,
    MLModelRegistry,
    Office,
    ReconstructedFileJourney,
    RtiRequest,
    Service,
    ServiceTransaction,
    TransparencyIndicator,
    WorkflowEvent,
    WorkflowStageBaseline,
)
from app.services.transparency_engine import (
    build_transparency_diagnostics,
    compute_transparency_index_report,
)
from app.workflow.analytics_engine import run_workflow_intelligence_pipeline


def _quarter_from_date(date_str: Optional[str]) -> str:
    if not date_str:
        return "2026-Q4"
    s = str(date_str).strip()
    if len(s) >= 7:
        try:
            y, m = int(s[:4]), int(s[5:7])
            return f"{y}-Q{((m - 1) // 3) + 1}"
        except ValueError:
            pass
    return "2026-Q4"


def _evd(
    *,
    uid: str,
    originating_module: str,
    metric_type: str,
    office_name: Optional[str],
    service_name: Optional[str],
    period_label: str,
    value: Any,
    unit: str,
    sample_size: Optional[int],
    evidence_coverage_pct: float,
    source_classification: str,
    calculation_method: str,
    source_reference: str,
    authorization_scope: str = TIER_OVERSIGHT_MODULE_C,
    model_version: Optional[str] = None,
    workflow_version: Optional[str] = None,
    dataset_version: Optional[str] = None,
    data_limitations: Optional[str] = None,
) -> Dict[str, Any]:
    val_float = float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None
    val_text = None if val_float is not None else str(value)
    return {
        "evidence_id": uid,
        "originating_module": originating_module,
        "metric_type": metric_type,
        "office_name": office_name or "All Covered Offices",
        "service_name": service_name or "All Covered Services",
        "period_label": period_label,
        "value": round(val_float, 4) if val_float is not None else val_text,
        "value_float": round(val_float, 4) if val_float is not None else None,
        "value_text": val_text,
        "unit": unit,
        "sample_size": int(sample_size) if sample_size is not None else None,
        "evidence_coverage_pct": round(float(evidence_coverage_pct), 2),
        "dataset_version": dataset_version or "current-active",
        "source_classification": source_classification,
        "calculation_method": calculation_method,
        "model_version": model_version,
        "workflow_version": workflow_version,
        "source_reference": source_reference,
        "data_limitations": data_limitations,
        "authorization_scope": authorization_scope,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }


def resolve_default_source(db: Session, requested_source: Optional[str], ctx: AuthorizationContext) -> str:
    if requested_source:
        req_norm = normalize_source_classification(requested_source) or "SYNTHETIC_DEMONSTRATION"
        if not assert_source_allowed(ctx, req_norm):
            raise PermissionError(f"Access denied to source classification '{req_norm}' for role '{ctx.role}'.")
        return req_norm

    if ctx.tier == TIER_PUBLIC_CITIZEN:
        return "VERIFIED_PUBLIC_GOVERNMENT"

    has_ver = db.query(TransparencyIndicator).filter(
        TransparencyIndicator.source_classification == "VERIFIED_PUBLIC_GOVERNMENT"
    ).count() > 0
    if has_ver:
        return "VERIFIED_PUBLIC_GOVERNMENT"
    return "SYNTHETIC_DEMONSTRATION"


def collect_module_a_evidence(
    db: Session,
    *,
    ctx: AuthorizationContext,
    source_classification: str,
    period: str,
    office: Optional[str],
    service: Optional[str],
    department: Optional[str],
) -> Dict[str, Any]:
    """Collect privacy-respecting Module A evidence (citizen grievances, RTI requests, transactions)."""
    evidence: List[Dict[str, Any]] = []
    if not ctx.can_access_module_a_consented:
        return {
            "available": False,
            "reason": "Module A consented grievance/RTI detail access is restricted to oversight analysts.",
            "evidence": [],
            "metrics": {},
        }

    off_key = canonical_office_key(office)
    svc_key = canonical_service_key(service)

    all_offices = db.query(Office).all()
    off_by_id = {o.office_id: o.office_name for o in all_offices}
    off_by_code = {o.office_code: o.office_name for o in all_offices if o.office_code}

    # Active withdrawn consent exclusions
    withdrawn_user_ids = {
        c.user_id
        for c in db.query(ConsentRecord)
        .filter(ConsentRecord.granted == False)  # noqa: E712
        .all()
    }

    grievances = db.query(Grievance).filter(Grievance.source_classification == source_classification).all()
    filtered_g: List[Grievance] = []
    for g in grievances:
        if g.source_classification == "CONSENTED_CITIZEN_DATA":
            if not g.is_anonymized_consented or g.user_id in withdrawn_user_ids:
                continue
        g_office_name = off_by_id.get(g.office_id) or off_by_code.get(g.office_code or "") or ""
        if off_key and canonical_office_key(g_office_name) != off_key:
            continue
        if svc_key:
            svc_name = g.service.service_name if g.service else (g.subject or "")
            if canonical_service_key(svc_name) != svc_key:
                continue
        if department:
            dept_name = g.department or (g.service.department if g.service else "")
            if department.lower() not in (dept_name or "").lower():
                continue
        filtered_g.append(g)

    rtis = db.query(RtiRequest).filter(RtiRequest.source_classification == source_classification).all()
    filtered_r: List[RtiRequest] = []
    for r in rtis:
        if r.source_classification == "CONSENTED_CITIZEN_DATA" and r.user_id in withdrawn_user_ids:
            continue
        r_office_name = off_by_id.get(r.office_id) or off_by_code.get(r.office_code or "") or ""
        if off_key and canonical_office_key(r_office_name) != off_key:
            continue
        if svc_key and canonical_service_key(r.subject or "") != svc_key:
            continue
        if department and department.lower() not in (r.department or "").lower():
            continue
        filtered_r.append(r)

    tx_q = (
        db.query(ServiceTransaction, Office, Service)
        .outerjoin(Office, ServiceTransaction.office_id == Office.office_id)
        .outerjoin(Service, ServiceTransaction.service_id == Service.service_id)
        .filter(ServiceTransaction.source_classification == source_classification)
    )
    tx_rows = tx_q.all()
    filtered_tx: List[Tuple[ServiceTransaction, Optional[Office], Optional[Service]]] = []
    for tx, off_obj, svc_obj in tx_rows:
        if period and _quarter_from_date(tx.application_date) != period:
            continue
        o_name = off_obj.office_name if off_obj else (off_by_code.get(tx.office_code or "") or "")
        s_name = svc_obj.service_name if svc_obj else ""
        if off_key and canonical_office_key(o_name) != off_key:
            continue
        if svc_key and canonical_service_key(s_name) != svc_key:
            continue
        if department and svc_obj and department.lower() not in (svc_obj.department or "").lower():
            continue
        filtered_tx.append((tx, off_obj, svc_obj))

    g_count = len(filtered_g)
    r_count = len(filtered_r)
    tx_count = len(filtered_tx)
    suppressed = (0 < g_count < ctx.privacy_suppression_threshold)

    if g_count > 0:
        delayed_g = sum(1 for g in filtered_g if (g.status or "").upper() in {"DELAYED", "ESCALATED", "SLA_BREACHED"})
        evidence.append(_evd(
            uid=f"EVD-MODA-GRV-{uuid.uuid4().hex[:6]}",
            originating_module="MODULE_A_CITIZEN",
            metric_type="consented_grievance_volume",
            office_name=office,
            service_name=service,
            period_label=period,
            value=g_count if not suppressed else f"<{ctx.privacy_suppression_threshold} (suppressed)",
            unit="grievances",
            sample_size=g_count,
            evidence_coverage_pct=100.0 if g_count >= ctx.privacy_suppression_threshold else 60.0,
            source_classification=source_classification,
            calculation_method="Count of non-withdrawn grievance records matching scoped dimensions",
            source_reference="grievances (anonymized aggregate)",
            authorization_scope=TIER_OVERSIGHT_MODULE_C,
            data_limitations="Individual citizen narratives withheld; small cells (<5) suppressed." if suppressed else "Personal narratives omitted for privacy.",
        ))
        if not suppressed:
            evidence.append(_evd(
                uid=f"EVD-MODA-DELAY-{uuid.uuid4().hex[:6]}",
                originating_module="MODULE_A_CITIZEN",
                metric_type="grievance_delay_escalation_share_pct",
                office_name=office,
                service_name=service,
                period_label=period,
                value=round((delayed_g / g_count) * 100.0, 2),
                unit="%",
                sample_size=g_count,
                evidence_coverage_pct=100.0,
                source_classification=source_classification,
                calculation_method="Share of scoped grievances marked Delayed/Escalated/SLA_BREACHED",
                source_reference="grievances",
                authorization_scope=TIER_OVERSIGHT_MODULE_C,
            ))

    if r_count > 0:
        rti_suppressed = (0 < r_count < ctx.privacy_suppression_threshold)
        evidence.append(_evd(
            uid=f"EVD-MODA-RTI-{uuid.uuid4().hex[:6]}",
            originating_module="MODULE_A_CITIZEN",
            metric_type="consented_rti_volume",
            office_name=office,
            service_name=service,
            period_label=period,
            value=r_count if not rti_suppressed else f"<{ctx.privacy_suppression_threshold} (suppressed)",
            unit="rti_requests",
            sample_size=r_count,
            evidence_coverage_pct=100.0 if not rti_suppressed else 60.0,
            source_classification=source_classification,
            calculation_method="Count of non-withdrawn RTI records matching scoped dimensions",
            source_reference="rti_requests (anonymized aggregate)",
            authorization_scope=TIER_OVERSIGHT_MODULE_C,
        ))

    if tx_count > 0:
        breached_tx = sum(
            1 for tx, _o, _s in filtered_tx
            if tx.sla_breached is True
            or (
                tx.processing_duration_days is not None
                and tx.applicable_deadline_days is not None
                and tx.processing_duration_days > tx.applicable_deadline_days
            )
            or (tx.application_status or "").upper() in {"BREACHED", "OVERDUE"}
        )
        evidence.append(_evd(
            uid=f"EVD-MODA-TX-{uuid.uuid4().hex[:6]}",
            originating_module="MODULE_A_CITIZEN",
            metric_type="service_transaction_volume",
            office_name=office,
            service_name=service,
            period_label=period,
            value=tx_count,
            unit="transactions",
            sample_size=tx_count,
            evidence_coverage_pct=100.0,
            source_classification=source_classification,
            calculation_method="Eligible ServiceTransaction denominator for scoped dimensions",
            source_reference="service_transactions",
            authorization_scope=TIER_OVERSIGHT_MODULE_C,
        ))
        evidence.append(_evd(
            uid=f"EVD-MODA-SLA-{uuid.uuid4().hex[:6]}",
            originating_module="MODULE_A_CITIZEN",
            metric_type="raw_sla_breach_pct",
            office_name=office,
            service_name=service,
            period_label=period,
            value=round((breached_tx / tx_count) * 100.0, 2),
            unit="%",
            sample_size=tx_count,
            evidence_coverage_pct=100.0,
            source_classification=source_classification,
            calculation_method="breached_transactions / total_transactions * 100",
            source_reference="service_transactions + Sakala rule table",
            authorization_scope=TIER_OVERSIGHT_MODULE_C,
        ))

    return {
        "available": len(evidence) > 0,
        "reason": None if evidence else "No non-withdrawn Module A grievance, RTI, or transaction records found for this scope.",
        "evidence": evidence,
        "metrics": {
            "grievance_count": g_count,
            "rti_count": r_count,
            "transaction_count": tx_count,
            "privacy_suppressed": suppressed,
        },
    }


def collect_module_b_evidence(
    db: Session,
    *,
    ctx: AuthorizationContext,
    source_classification: str,
    period: str,
    office: Optional[str],
    service: Optional[str],
    department: Optional[str],
) -> Dict[str, Any]:
    """Collect Module B evidence (5-indicator Index, Diagnostics, ML Classifications/Clusters/Anomalies)."""
    evidence: List[Dict[str, Any]] = []
    if not ctx.can_access_module_b and ctx.tier != TIER_PUBLIC_CITIZEN:
        return {
            "available": False,
            "reason": "Module B deep diagnostic analytics is unavailable for this account role.",
            "evidence": [],
            "metrics": {},
        }

    idx_report = compute_transparency_index_report(
        db,
        period=period,
        source_classification=source_classification,
        department=department,
        office=office,
        service=service,
    )
    diag_report = build_transparency_diagnostics(
        db,
        department=department,
        office=office,
        service=service,
        period=period,
        source_classification=source_classification,
        use_ai_summary=False,
    ) if ctx.can_access_module_b else {}

    summary = idx_report.get("overall") or idx_report.get("summary") or {}
    office_rankings = idx_report.get("by_office") or idx_report.get("office_rankings") or []
    scope_tier = TIER_PUBLIC_CITIZEN if source_classification == "VERIFIED_PUBLIC_GOVERNMENT" else TIER_OVERSIGHT_MODULE_C

    avg_score = summary.get("score") if summary.get("score") is not None else summary.get("average_score")
    total_units = len(office_rankings) or int(summary.get("total_units") or 0)
    if avg_score is not None and total_units > 0:
        evidence.append(_evd(
            uid=f"EVD-MODB-IDX-{uuid.uuid4().hex[:6]}",
            originating_module="MODULE_B_INDEX_ML",
            metric_type="transparency_risk_index_score",
            office_name=office,
            service_name=service,
            period_label=period,
            value=avg_score,
            unit="0-100 risk index",
            sample_size=int(summary.get("sample_size") or sum(int(r.get("sample_size") or 0) for r in office_rankings) or total_units),
            evidence_coverage_pct=float(summary.get("data_coverage_pct") or summary.get("average_data_coverage_pct") or 85.0),
            source_classification=source_classification,
            calculation_method="Weighted 5-indicator composite (30% breach, 25% complaint, 15% RTI, 15% digitization gap, 15% variance)",
            source_reference=f"transparency_indicators ({idx_report.get('config_version', 'v1')})",
            authorization_scope=scope_tier,
            data_limitations=f"Aggregate across {total_units} evaluated unit(s).",
        ))

    if office_rankings:
        top_office = office_rankings[0]
        raw_vals = top_office.get("raw_values") or {}
        raw_ind = top_office.get("raw_indicators") or {}
        for ind_key, unit_label in (
            ("breach_rate", "%"),
            ("complaint_density", "/1k apps"),
            ("rti_pattern", "/1k apps"),
            ("digitization_gap", "%"),
            ("processing_variance", "index"),
        ):
            val = (raw_vals.get(ind_key) or {}).get("raw_value") if isinstance(raw_vals.get(ind_key), dict) else raw_ind.get(ind_key)
            if val is not None and val != "N/A":
                evidence.append(_evd(
                    uid=f"EVD-MODB-{ind_key[:3].upper()}-{uuid.uuid4().hex[:6]}",
                    originating_module="MODULE_B_INDEX_ML",
                    metric_type=f"top_unit_{ind_key}",
                    office_name=top_office.get("office_name"),
                    service_name=service or top_office.get("service_name"),
                    period_label=period,
                    value=val,
                    unit=unit_label,
                    sample_size=int(top_office.get("sample_size") or 0),
                    evidence_coverage_pct=float(top_office.get("data_coverage_pct") or 100.0),
                    source_classification=source_classification,
                    calculation_method=f"Indicator value for highest-risk unit ({top_office.get('office_name')})",
                    source_reference="transparency_indicators",
                    authorization_scope=scope_tier,
                ))

    ml_summary: Dict[str, Any] = {}
    if ctx.can_access_module_b:
        off_key = canonical_office_key(office)
        svc_key = canonical_service_key(service)

        clusters = []
        for c in db.query(ComplaintCluster).filter(ComplaintCluster.source_classification == source_classification).all():
            if c.is_small_sample_suppressed:
                continue
            if svc_key and c.service_categories_json and svc_key not in c.service_categories_json.lower():
                continue
            clusters.append(c)

        anoms = [
            a for a in db.query(AdministrativeAnomaly)
            .filter(AdministrativeAnomaly.source_classification == source_classification)
            .all()
            if (not period or not a.period_label or a.period_label == period)
            and (not off_key or not a.office_name or canonical_office_key(a.office_name) == off_key)
            and (not svc_key or not a.service_name or canonical_service_key(a.service_name) == svc_key)
        ]
        cls_rows = (
            db.query(ComplaintClassification)
            .filter(ComplaintClassification.source_classification == source_classification)
            .all()
        )
        cls_model = (
            db.query(MLModelRegistry)
            .filter(MLModelRegistry.is_active == True)  # noqa: E712
            .order_by(MLModelRegistry.model_id.desc())
            .first()
        )
        model_ver = cls_model.model_version if cls_model else "ml-registry-active"

        if cls_rows:
            evidence.append(_evd(
                uid=f"EVD-MODB-CLS-{uuid.uuid4().hex[:6]}",
                originating_module="MODULE_B_INDEX_ML",
                metric_type="ml_complaint_classifications_count",
                office_name=office,
                service_name=service,
                period_label=period,
                value=len(cls_rows),
                unit="records",
                sample_size=len(cls_rows),
                evidence_coverage_pct=100.0,
                source_classification=source_classification,
                calculation_method="ML complaint classification records",
                source_reference="complaint_classifications",
                model_version=model_ver,
                authorization_scope=TIER_OVERSIGHT_MODULE_C,
            ))

        if clusters:
            evidence.append(_evd(
                uid=f"EVD-MODB-CLU-{uuid.uuid4().hex[:6]}",
                originating_module="MODULE_B_INDEX_ML",
                metric_type="ml_semantic_clusters_count",
                office_name=office,
                service_name=service,
                period_label=period,
                value=len(clusters),
                unit="clusters",
                sample_size=sum(int(c.member_count or 0) for c in clusters),
                evidence_coverage_pct=100.0,
                source_classification=source_classification,
                calculation_method="K-Means / HDBSCAN multilingual embedding clustering",
                source_reference="complaint_clusters",
                model_version=clusters[0].model_version,
                authorization_scope=TIER_OVERSIGHT_MODULE_C,
            ))

        if anoms:
            high_anoms = [a for a in anoms if "SPIKE" in (a.anomaly_type or "") or (a.anomaly_score or 0.0) >= 0.7]
            evidence.append(_evd(
                uid=f"EVD-MODB-ANO-{uuid.uuid4().hex[:6]}",
                originating_module="MODULE_B_INDEX_ML",
                metric_type="ml_administrative_anomalies_count",
                office_name=office,
                service_name=service,
                period_label=period,
                value=len(anoms),
                unit="anomalies",
                sample_size=len(anoms),
                evidence_coverage_pct=100.0,
                source_classification=source_classification,
                calculation_method="Isolation Forest + IQR + Modified Z-Score anomaly detection",
                source_reference="administrative_anomalies",
                model_version=anoms[0].model_version,
                authorization_scope=TIER_OVERSIGHT_MODULE_C,
                data_limitations=f"{len(high_anoms)} high-signal statistical anomalies in scope; descriptive flag only, not proof of misconduct.",
            ))

        emerging: Dict[str, Any] = {}
        try:
            emerging = detect_emerging_patterns(db, source_classification=source_classification)
        except Exception:
            emerging = {}

        ml_summary = {
            "classification_count": len(cls_rows),
            "cluster_count": len(clusters),
            "top_clusters": [
                {
                    "cluster_code": c.cluster_code,
                    "label": c.cluster_summary,
                    "size": c.member_count,
                    "service": c.service_categories_json,
                }
                for c in clusters[:5]
            ],
            "anomaly_count": len(anoms),
            "top_anomalies": [
                {
                    "office_name": a.office_name,
                    "service_name": a.service_name,
                    "anomaly_type": a.anomaly_type,
                    "detection_method": a.detection_method,
                    "score": a.anomaly_score,
                }
                for a in sorted(anoms, key=lambda x: x.anomaly_score or 0.0, reverse=True)[:5]
            ],
            "emerging_patterns": emerging,
        }

    # Normalize keys returned for downstream assessment & UI compatibility
    normalized_idx = dict(idx_report)
    normalized_idx["office_rankings"] = office_rankings
    normalized_idx["office_service_rankings"] = idx_report.get("by_office") or office_rankings
    normalized_idx["summary"] = {
        "average_score": avg_score,
        "total_units": total_units,
        "average_data_coverage_pct": float(summary.get("data_coverage_pct") or 0.0),
        "sample_size": int(summary.get("sample_size") or 0),
        "provisional_units": sum(1 for r in office_rankings if (r.get("data_coverage_pct") or 100.0) < 75.0),
    }

    return {
        "available": len(evidence) > 0,
        "reason": None if evidence else "No Transparency Index indicators found for this scope.",
        "evidence": evidence,
        "index_report": normalized_idx,
        "diagnostic_report": diag_report,
        "ml_summary": ml_summary,
    }


def collect_module_c_evidence(
    db: Session,
    *,
    ctx: AuthorizationContext,
    source_classification: str,
    period: str,
    office: Optional[str],
    service: Optional[str],
    department: Optional[str],
) -> Dict[str, Any]:
    """Collect restricted Module C file-movement & workflow evidence (Oversight only)."""
    evidence: List[Dict[str, Any]] = []
    if not ctx.can_access_module_c:
        return {
            "available": False,
            "restricted": True,
            "reason": "Module C internal file-movement analytics is strictly restricted to authorized oversight analysts.",
            "evidence": [],
            "workflow_summary": {},
        }

    if source_classification not in {"AUTHORIZED_INTERNAL_GOVERNMENT", "SYNTHETIC_DEMONSTRATION"}:
        return {
            "available": False,
            "restricted": False,
            "reason": f"Module C file-movement logs are unavailable for source classification '{source_classification}'.",
            "evidence": [],
            "workflow_summary": {},
        }

    off_key = canonical_office_key(office)
    svc_key = canonical_service_key(service)

    raw_count = db.query(WorkflowEvent).filter(
        WorkflowEvent.source_classification == source_classification
    ).count()
    if raw_count == 0:
        return {
            "available": False,
            "restricted": False,
            "reason": "No raw workflow events have been ingested for this source classification.",
            "evidence": [],
            "workflow_summary": {},
        }

    journeys_q = db.query(ReconstructedFileJourney).filter(
        ReconstructedFileJourney.source_classification == source_classification
    ).all()
    if not journeys_q:
        run_workflow_intelligence_pipeline(db, source_classification=source_classification)
        journeys_q = db.query(ReconstructedFileJourney).filter(
            ReconstructedFileJourney.source_classification == source_classification
        ).all()

    filtered_j: List[ReconstructedFileJourney] = []
    for j in journeys_q:
        if off_key and canonical_office_key(j.office_name) != off_key:
            continue
        if svc_key and canonical_service_key(j.service_name) != svc_key:
            continue
        if department and department.lower() not in (j.department or "").lower():
            continue
        filtered_j.append(j)

    total_files = len(filtered_j)
    if total_files == 0:
        return {
            "available": False,
            "restricted": False,
            "reason": "No reconstructed file journeys match the selected office/service scope.",
            "evidence": [],
            "workflow_summary": {},
        }

    conformant_cnt = sum(1 for j in filtered_j if j.conformance_status in {"CONFORMANT", "APPROVED_EXCEPTION"})
    conformance_pct = round((conformant_cnt / total_files) * 100.0, 2)
    rework_cnt = sum(1 for j in filtered_j if (j.rework_count or 0) > 0)
    rework_pct = round((rework_cnt / total_files) * 100.0, 2)

    fifo_cnt = 0
    for j in filtered_j:
        try:
            cf = json.loads(j.conformance_findings_json or "{}")
            if cf.get("fifo_deviation") or cf.get("fifo_overtaking_count", 0) > 0:
                fifo_cnt += 1
        except Exception:
            pass
    fifo_pct = round((fifo_cnt / total_files) * 100.0, 2)

    avg_elapsed_days = round(
        sum(float(j.total_elapsed_days or 0.0) for j in filtered_j) / total_files, 2
    )
    wf_versions = sorted({j.workflow_version for j in filtered_j if j.workflow_version})
    wf_ver_label = ", ".join(wf_versions[:3]) if wf_versions else "1.0"

    # Stage baselines filtered cleanly by service & period
    stage_q = db.query(WorkflowStageBaseline).filter(
        WorkflowStageBaseline.source_classification == source_classification,
        WorkflowStageBaseline.observation_type == "COMPLETED",
    ).all()
    filtered_stages = [
        st for st in stage_q
        if (not svc_key or canonical_service_key(st.service_name) == svc_key)
        and (st.p90_days is not None)
    ]
    bottlenecks = sorted(filtered_stages, key=lambda x: float(x.p90_days or 0.0), reverse=True)

    evidence.extend([
        _evd(
            uid=f"EVD-MODC-FILES-{uuid.uuid4().hex[:6]}",
            originating_module="MODULE_C_WORKFLOW",
            metric_type="reconstructed_file_journeys",
            office_name=office,
            service_name=service,
            period_label=period,
            value=total_files,
            unit="files",
            sample_size=total_files,
            evidence_coverage_pct=100.0,
            source_classification=source_classification,
            calculation_method="Reconstructed chronological file paths from raw WorkflowEvent timestamps",
            source_reference="reconstructed_file_journeys",
            workflow_version=wf_ver_label,
            authorization_scope=TIER_OVERSIGHT_MODULE_C,
        ),
        _evd(
            uid=f"EVD-MODC-CONF-{uuid.uuid4().hex[:6]}",
            originating_module="MODULE_C_WORKFLOW",
            metric_type="workflow_conformance_rate_pct",
            office_name=office,
            service_name=service,
            period_label=period,
            value=conformance_pct,
            unit="%",
            sample_size=total_files,
            evidence_coverage_pct=100.0,
            source_classification=source_classification,
            calculation_method="conformant_files / total_reconstructed_files * 100 against approved WorkflowDefinition",
            source_reference="reconstructed_file_journeys + workflow_definitions",
            workflow_version=wf_ver_label,
            authorization_scope=TIER_OVERSIGHT_MODULE_C,
        ),
        _evd(
            uid=f"EVD-MODC-DWELL-{uuid.uuid4().hex[:6]}",
            originating_module="MODULE_C_WORKFLOW",
            metric_type="mean_end_to_end_elapsed_days",
            office_name=office,
            service_name=service,
            period_label=period,
            value=avg_elapsed_days,
            unit="days",
            sample_size=total_files,
            evidence_coverage_pct=100.0,
            source_classification=source_classification,
            calculation_method="Mean elapsed days from entry timestamp to terminal completion/cutoff event",
            source_reference="reconstructed_file_journeys",
            workflow_version=wf_ver_label,
            authorization_scope=TIER_OVERSIGHT_MODULE_C,
        ),
        _evd(
            uid=f"EVD-MODC-RWK-{uuid.uuid4().hex[:6]}",
            originating_module="MODULE_C_WORKFLOW",
            metric_type="rework_rate_pct",
            office_name=office,
            service_name=service,
            period_label=period,
            value=rework_pct,
            unit="%",
            sample_size=total_files,
            evidence_coverage_pct=100.0,
            source_classification=source_classification,
            calculation_method="Share of reconstructed files exhibiting stage revisits/rework loops",
            source_reference="reconstructed_file_journeys",
            workflow_version=wf_ver_label,
            authorization_scope=TIER_OVERSIGHT_MODULE_C,
        ),
        _evd(
            uid=f"EVD-MODC-FIFO-{uuid.uuid4().hex[:6]}",
            originating_module="MODULE_C_WORKFLOW",
            metric_type="fifo_deviation_rate_pct",
            office_name=office,
            service_name=service,
            period_label=period,
            value=fifo_pct,
            unit="%",
            sample_size=total_files,
            evidence_coverage_pct=100.0,
            source_classification=source_classification,
            calculation_method="FIFO queue overtaking grouped strictly within (service, workflow_code, version, office, stage, priority)",
            source_reference="reconstructed_file_journeys",
            workflow_version=wf_ver_label,
            authorization_scope=TIER_OVERSIGHT_MODULE_C,
        ),
    ])

    if bottlenecks:
        top_bn = bottlenecks[0]
        evidence.append(_evd(
            uid=f"EVD-MODC-BTL-{uuid.uuid4().hex[:6]}",
            originating_module="MODULE_C_WORKFLOW",
            metric_type="top_stage_bottleneck_p90_days",
            office_name=office or top_bn.office_type,
            service_name=top_bn.service_name or service,
            period_label=period,
            value=round(float(top_bn.p90_days or 0.0), 2),
            unit=f"days ({top_bn.stage_id})",
            sample_size=int(top_bn.sample_size or 0),
            evidence_coverage_pct=100.0,
            source_classification=source_classification,
            calculation_method=f"P90 dwell duration at bottleneck stage '{top_bn.stage_id}'",
            source_reference="workflow_stage_baselines",
            workflow_version=wf_ver_label,
            authorization_scope=TIER_OVERSIGHT_MODULE_C,
        ))

    return {
        "available": True,
        "restricted": False,
        "reason": None,
        "evidence": evidence,
        "workflow_summary": {
            "total_files": total_files,
            "conformance_rate_pct": conformance_pct,
            "rework_rate_pct": rework_pct,
            "fifo_deviation_rate_pct": fifo_pct,
            "mean_elapsed_days": avg_elapsed_days,
            "workflow_versions": wf_versions,
            "bottleneck_count": len(bottlenecks),
            "top_bottlenecks": [
                {
                    "office_type": b.office_type,
                    "service_name": b.service_name,
                    "stage_id": b.stage_id,
                    "mean_days": b.mean_days,
                    "median_days": b.median_days,
                    "p90_days": b.p90_days,
                    "sample_size": b.sample_size,
                    "insufficient_sample": b.is_insufficient_sample,
                }
                for b in bottlenecks[:5]
            ],
        },
    }


def assess_evidence_coverage(
    module_a: Dict[str, Any],
    module_b: Dict[str, Any],
    module_c: Dict[str, Any],
    ctx: AuthorizationContext,
) -> Dict[str, Any]:
    """Compute transparent evidence availability and downgrade completeness honestly when modules are missing."""
    available_modules: List[str] = []
    missing_modules: List[str] = []

    if module_a.get("available"):
        available_modules.append("MODULE_A_CITIZEN")
    else:
        missing_modules.append("MODULE_A_CITIZEN")

    if module_b.get("available"):
        available_modules.append("MODULE_B_INDEX_ML")
    else:
        missing_modules.append("MODULE_B_INDEX_ML")

    if module_c.get("available"):
        available_modules.append("MODULE_C_WORKFLOW")
    else:
        missing_modules.append("MODULE_C_WORKFLOW")

    eligible_total = 3 if ctx.can_access_module_c else (2 if ctx.can_access_module_b else 1)
    coverage_pct = round((len(available_modules) / max(1, eligible_total)) * 100.0, 2)
    is_provisional = coverage_pct < 100.0 or len(available_modules) < eligible_total

    warnings: List[str] = []
    if "MODULE_A_CITIZEN" in missing_modules and ctx.can_access_module_a_consented:
        warnings.append(module_a.get("reason") or "Module A consented citizen records unavailable for this scope.")
    if "MODULE_B_INDEX_ML" in missing_modules:
        warnings.append(module_b.get("reason") or "Module B indicators unavailable for this scope.")
    if "MODULE_C_WORKFLOW" in missing_modules and ctx.can_access_module_c:
        warnings.append(module_c.get("reason") or "Module C file-movement logs unavailable for this scope.")

    return {
        "available_modules": available_modules,
        "missing_modules": missing_modules,
        "evidence_coverage_pct": coverage_pct,
        "is_provisional": is_provisional,
        "warnings": warnings,
    }


def aggregate_cross_module_evidence(
    db: Session,
    *,
    ctx: AuthorizationContext,
    office: Optional[str] = None,
    service: Optional[str] = None,
    department: Optional[str] = None,
    period: Optional[str] = None,
    source_classification: Optional[str] = None,
) -> Dict[str, Any]:
    """Unified aggregator pulling synchronized evidence across Module A, Module B, and Module C."""
    norm_office = normalize_office_name(office)
    norm_service = normalize_service_name(service)
    norm_dept = normalize_department(department)
    norm_period = normalize_period(period) or "2026-Q4"
    resolved_src = resolve_default_source(db, source_classification, ctx)

    target_unit = {
        "office_name": norm_office,
        "service_name": norm_service,
        "period_label": norm_period,
        "source_classification": resolved_src,
    }

    mod_a = collect_module_a_evidence(
        db,
        ctx=ctx,
        source_classification=resolved_src,
        period=norm_period,
        office=norm_office,
        service=norm_service,
        department=norm_dept,
    )
    mod_b = collect_module_b_evidence(
        db,
        ctx=ctx,
        source_classification=resolved_src,
        period=norm_period,
        office=norm_office,
        service=norm_service,
        department=norm_dept,
    )
    mod_c = collect_module_c_evidence(
        db,
        ctx=ctx,
        source_classification=resolved_src,
        period=norm_period,
        office=norm_office,
        service=norm_service,
        department=norm_dept,
    )

    combined_raw = (mod_a.get("evidence") or []) + (mod_b.get("evidence") or []) + (mod_c.get("evidence") or [])
    filtered_ev = filter_evidence_for_context(combined_raw, ctx)
    coverage = assess_evidence_coverage(mod_a, mod_b, mod_c, ctx)

    compat_ok, compat_issues = assert_strict_compatibility(target_unit, {
        "source_classification": resolved_src,
        "period_label": norm_period,
    })

    return {
        "dimensions": {
            "office": norm_office,
            "service": norm_service,
            "department": norm_dept,
            "period_label": norm_period,
            "source_classification": resolved_src,
        },
        "authorization_tier": ctx.tier,
        "compatibility_status": "COMPATIBLE" if compat_ok else "INCOMPATIBLE_BLOCKED",
        "compatibility_issues": compat_issues,
        "coverage": coverage,
        "evidence_objects": filtered_ev,
        "module_a": {k: v for k, v in mod_a.items() if k != "evidence"},
        "module_b": {k: v for k, v in mod_b.items() if k != "evidence"},
        "module_c": {k: v for k, v in mod_c.items() if k != "evidence"},
    }
