"""Phase 8 Integrated Assessment, Correlation Analysis, Interventions & Cross-Module Cache Invalidation."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from scipy.stats import pearsonr, spearmanr
from sqlalchemy.orm import Session

from app.governance.aggregator import aggregate_cross_module_evidence
from app.governance.authorization import (
    TIER_OVERSIGHT_MODULE_C,
    AuthorizationContext,
    build_cache_key,
)
from app.governance.dimensions import canonical_office_key, canonical_service_key, normalize_period
from app.models import (
    ConsentRecord,
    DatasetImport,
    GovernanceAssessment,
    GovernanceEvidenceSnapshot,
    GovernanceIntervention,
    GovernanceReportRecord,
    Grievance,
    KnowledgeDocument,
    MLExecutionRun,
    MLModelRegistry,
    ReconstructedFileJourney,
    RtiRequest,
    ServiceTransaction,
    TransparencyCalculationRun,
    TransparencyIndicator,
    WorkflowCalculationRun,
    WorkflowEvent,
)
from app.services.transparency_engine import compute_transparency_index_report

VALID_INTERVENTION_STATUSES = {
    "PROPOSED",
    "UNDER_REVIEW",
    "APPROVED_FOR_PILOT",
    "IMPLEMENTED",
    "MONITORING",
    "VERIFIED_IMPROVEMENT",
    "INCONCLUSIVE",
    "REJECTED",
}

MIN_CORRELATION_PAIRS = 5


def compute_cross_module_signature(
    db: Session,
    *,
    source_classification: str,
    period: str,
    office: Optional[str],
    service: Optional[str],
    department: Optional[str],
    tier: str,
) -> str:
    """Compute content-aware SHA-256 signature across Module A, B, and C underlying state."""
    ind_rows = (
        db.query(TransparencyIndicator)
        .filter(
            TransparencyIndicator.source_classification == source_classification,
            TransparencyIndicator.period_label == period,
        )
        .all()
    )
    ind_digest = [
        (r.indicator_id, r.breach_rate_score, r.complaint_density_score, r.digitization_gap_score, r.sample_size)
        for r in ind_rows
    ]

    g_cnt = db.query(Grievance).filter(Grievance.source_classification == source_classification).count()
    r_cnt = db.query(RtiRequest).filter(RtiRequest.source_classification == source_classification).count()
    tx_cnt = db.query(ServiceTransaction).filter(ServiceTransaction.source_classification == source_classification).count()
    consent_withdrawn = db.query(ConsentRecord).filter(ConsentRecord.granted == False).count()  # noqa: E712
    wf_cnt = db.query(WorkflowEvent).filter(WorkflowEvent.source_classification == source_classification).count()
    last_wf = (
        db.query(WorkflowCalculationRun)
        .filter(WorkflowCalculationRun.source_classification == source_classification)
        .order_by(WorkflowCalculationRun.calc_run_id.desc())
        .first()
    )
    last_ml = db.query(MLExecutionRun).order_by(MLExecutionRun.ml_run_id.desc()).first()

    payload = {
        "tier": tier,
        "source": source_classification,
        "period": period,
        "office": office or "",
        "service": service or "",
        "department": department or "",
        "ind_digest": ind_digest[:100],
        "g_cnt": g_cnt,
        "r_cnt": r_cnt,
        "tx_cnt": tx_cnt,
        "consent_withdrawn": consent_withdrawn,
        "wf_cnt": wf_cnt,
        "last_wf_sig": last_wf.input_signature if last_wf else "",
        "last_ml_sig": last_ml.input_signature if last_ml else "",
    }
    raw = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _extract_raw_val(row: Dict[str, Any], key: str) -> Optional[float]:
    rv = row.get("raw_values") or {}
    if key in rv and isinstance(rv[key], dict):
        v = rv[key].get("raw_value")
        if v is not None and v != "N/A":
            return float(v)
    ri = row.get("raw_indicators") or {}
    if key in ri and ri[key] is not None:
        return float(ri[key])
    return None


def compute_cross_module_correlations(
    db: Session,
    *,
    ctx: AuthorizationContext,
    source_classification: str,
    period: str,
    department: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Compute statistical correlations (Spearman & Pearson) across strictly aligned (office, service)
    units ONLY when n >= 5 paired units exist; otherwise explicitly report insufficient sample size.
    """
    if not ctx.can_access_module_b:
        return {
            "status": "RESTRICTED",
            "reason": "Cross-module correlation analysis is restricted to oversight analysts.",
            "correlations": [],
        }

    idx = compute_transparency_index_report(
        db, period=period, source_classification=source_classification, department=department
    )
    unit_rows = idx.get("by_office") or idx.get("office_service_rankings") or []
    unit_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for row in unit_rows:
        key = (canonical_office_key(row.get("office_name")), canonical_service_key(row.get("service_name")))
        if key[0] and key[1]:
            unit_map[key] = row

    wf_by_unit: Dict[Tuple[str, str], Dict[str, float]] = {}
    if ctx.can_access_module_c and source_classification in {"AUTHORIZED_INTERNAL_GOVERNMENT", "SYNTHETIC_DEMONSTRATION"}:
        journeys = (
            db.query(ReconstructedFileJourney)
            .filter(ReconstructedFileJourney.source_classification == source_classification)
            .all()
        )
        grouped: Dict[Tuple[str, str], List[ReconstructedFileJourney]] = {}
        for j in journeys:
            key = (canonical_office_key(j.office_name), canonical_service_key(j.service_name))
            if key[0] and key[1]:
                grouped.setdefault(key, []).append(j)
        for k, items in grouped.items():
            if len(items) < ctx.privacy_suppression_threshold:
                continue
            wf_by_unit[k] = {
                "mean_elapsed_days": sum(float(x.total_elapsed_days or 0.0) for x in items) / len(items),
                "rework_rate_pct": (sum(1 for x in items if (x.rework_count or 0) > 0) / len(items)) * 100.0,
                "conformance_pct": (sum(1 for x in items if x.conformance_status in {"CONFORMANT", "APPROVED_EXCEPTION"}) / len(items)) * 100.0,
            }

    correlations: List[Dict[str, Any]] = []

    def _run_pair_test(
        pair_id: str,
        x_label: str,
        y_label: str,
        pairs: List[Tuple[float, float, str]],
        hypothesis_note: str,
    ) -> None:
        if len(pairs) < MIN_CORRELATION_PAIRS:
            correlations.append({
                "pair_id": pair_id,
                "x_metric": x_label,
                "y_metric": y_label,
                "sample_units": len(pairs),
                "status": "INSUFFICIENT_SAMPLE_SIZE",
                "relationship_type": "CAUSALITY_UNESTABLISHED",
                "note": (
                    f"Only {len(pairs)} compatible (office, service) pairs available; "
                    f"minimum {MIN_CORRELATION_PAIRS} paired units required before reporting correlation."
                ),
            })
            return
        xs = [p[0] for p in pairs]
        ys = [p[1] for p in pairs]
        if len(set(xs)) < 2 or len(set(ys)) < 2:
            correlations.append({
                "pair_id": pair_id,
                "x_metric": x_label,
                "y_metric": y_label,
                "sample_units": len(pairs),
                "status": "CONSTANT_METRIC_NO_VARIANCE",
                "relationship_type": "CAUSALITY_UNESTABLISHED",
                "note": "Zero variance across paired units; correlation cannot be computed.",
            })
            return
        sp_rho, sp_p = spearmanr(xs, ys)
        pe_r, pe_p = pearsonr(xs, ys)
        correlations.append({
            "pair_id": pair_id,
            "x_metric": x_label,
            "y_metric": y_label,
            "sample_units": len(pairs),
            "spearman_rho": round(float(sp_rho), 4),
            "spearman_p_value": round(float(sp_p), 4),
            "pearson_r": round(float(pe_r), 4),
            "pearson_p_value": round(float(pe_p), 4),
            "status": "COMPUTED",
            "relationship_type": "OBSERVED_CORRELATION",
            "statistically_notable": bool(abs(float(sp_rho)) >= 0.40 and float(sp_p) < 0.10),
            "interpretation_caveat": "Statistical correlation reflects observed co-occurrence across matched office-service units and does NOT prove causation.",
            "contributing_hypothesis": hypothesis_note,
        })

    dig_breach = []
    breach_comp = []
    for r in unit_rows:
        dig = _extract_raw_val(r, "digitization_gap")
        br = _extract_raw_val(r, "breach_rate")
        cd = _extract_raw_val(r, "complaint_density")
        label = f"{r.get('office_name')}::{r.get('service_name')}"
        if dig is not None and br is not None:
            dig_breach.append((dig, br, label))
        if br is not None and cd is not None:
            breach_comp.append((br, cd, label))

    _run_pair_test(
        "CORR-MODB-DIG-BREACH",
        "Module B Digitization Gap (%)",
        "Module B SLA Breach Rate (%)",
        dig_breach,
        "Manual/offline handoffs may co-occur with elevated Sakala deadline breaches.",
    )
    _run_pair_test(
        "CORR-MODAB-BREACH-GRIEV",
        "Module B SLA Breach Rate (%)",
        "Module A/B Complaint Density (/1k apps)",
        breach_comp,
        "Prolonged processing delays frequently coincide with increased citizen grievance escalation.",
    )

    if wf_by_unit:
        dwell_risk: List[Tuple[float, float, str]] = []
        rework_breach: List[Tuple[float, float, str]] = []
        for k, wf_m in wf_by_unit.items():
            b_row = unit_map.get(k)
            if not b_row or b_row.get("score") is None:
                continue
            dwell_risk.append((wf_m["mean_elapsed_days"], float(b_row["score"]), f"{k[0]}::{k[1]}"))
            br = _extract_raw_val(b_row, "breach_rate")
            if br is not None:
                rework_breach.append((wf_m["rework_rate_pct"], br, f"{k[0]}::{k[1]}"))
        _run_pair_test(
            "CORR-MODCB-DWELL-RISK",
            "Module C Mean Elapsed Workflow Days",
            "Module B Transparency-Risk Index",
            dwell_risk,
            "Extended internal workflow elapsed durations co-occur with elevated overall office-service risk.",
        )
        _run_pair_test(
            "CORR-MODCB-REWORK-BREACH",
            "Module C Rework Rate (%)",
            "Module B SLA Breach Rate (%)",
            rework_breach,
            "Repeated stage returns/rework cycles contribute to statutory deadline overruns.",
        )

    return {
        "status": "COMPLETED",
        "period_label": period,
        "source_classification": source_classification,
        "paired_unit_count": len(unit_map),
        "correlations": correlations,
    }


def _build_findings_and_priorities(
    aggregated: Dict[str, Any],
    correlations: Dict[str, Any],
    ctx: AuthorizationContext,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Synthesize evidence-linked cross-module findings and qualitative oversight priorities (zero fabricated ROI)."""
    findings: List[Dict[str, Any]] = []
    priorities: List[Dict[str, Any]] = []

    mod_a = aggregated.get("module_a") or {}
    mod_b = aggregated.get("module_b") or {}
    mod_c = aggregated.get("module_c") or {}
    coverage = aggregated.get("coverage") or {}
    dims = aggregated.get("dimensions") or {}

    idx_report = mod_b.get("index_report") or {}
    ml_summary = mod_b.get("ml_summary") or {}
    wf_summary = mod_c.get("workflow_summary") or {}
    office_rankings = idx_report.get("office_rankings") or []
    svc_rankings = idx_report.get("office_service_rankings") or office_rankings

    a_metrics = mod_a.get("metrics") or {}
    if office_rankings and ctx.can_access_module_b:
        top_off = office_rankings[0]
        br_v = _extract_raw_val(top_off, "breach_rate")
        dig_v = _extract_raw_val(top_off, "digitization_gap")
        findings.append({
            "finding_id": "FND-SLA-COMP",
            "title": f"Delay & Complaint Concentration in {top_off.get('office_name')}",
            "relationship_type": "CONTRIBUTING_INDICATOR",
            "modules_involved": [m for m in ["MODULE_A_CITIZEN" if a_metrics.get("grievance_count") else None, "MODULE_B_INDEX_ML"] if m],
            "summary": (
                f"{top_off.get('office_name')} ({top_off.get('service_name')}) records a Transparency-Risk Index of {top_off.get('score')} "
                f"({top_off.get('risk_classification')}), with SLA breach rate {br_v}% and digitization gap {dig_v}%."
            ),
            "confidence_note": f"Based on {top_off.get('sample_size', 0)} underlying records ({top_off.get('data_coverage_pct', 0)}% indicator coverage).",
        })

    top_anoms = ml_summary.get("top_anomalies") or []
    top_clusters = ml_summary.get("top_clusters") or []
    if top_anoms or top_clusters:
        modules_used = ["MODULE_B_INDEX_ML"]
        if wf_summary:
            modules_used.append("MODULE_C_WORKFLOW")
        anom_desc = (
            f"Top detected anomaly: {top_anoms[0].get('office_name')} — {top_anoms[0].get('service_name')} "
            f"({top_anoms[0].get('anomaly_type')}, method {top_anoms[0].get('detection_method')})."
            if top_anoms
            else "No critical administrative anomalies surfaced in current cohort."
        )
        cluster_desc = (
            f" Top semantic cluster: '{top_clusters[0].get('label')}' ({top_clusters[0].get('size')} anonymized complaints)."
            if top_clusters
            else ""
        )
        findings.append({
            "finding_id": "FND-ML-PATTERN",
            "title": "Semantic Grievance Themes & Statistical Anomalies",
            "relationship_type": "OBSERVED_CORRELATION",
            "modules_involved": modules_used,
            "summary": f"{anom_desc}{cluster_desc}".strip(),
            "confidence_note": "ML anomaly scores highlight statistical outliers for oversight review; not proof of misconduct.",
        })

    top_bns = wf_summary.get("top_bottlenecks") or []
    if ctx.can_access_module_c and wf_summary:
        bn_text = (
            f"Primary bottleneck stage '{top_bns[0].get('stage_id')}' for {top_bns[0].get('service_name')} "
            f"reaches P90 dwell of {top_bns[0].get('p90_days')} days (n={top_bns[0].get('sample_size')})."
            if top_bns
            else "No single stage exceeded bottleneck P90 thresholds in this cohort."
        )
        findings.append({
            "finding_id": "FND-WF-BOTTLENECK",
            "title": "Internal Stage Bottleneck, Rework & FIFO Deviation Profile",
            "relationship_type": "CONTRIBUTING_INDICATOR",
            "modules_involved": ["MODULE_C_WORKFLOW", "MODULE_B_INDEX_ML"],
            "summary": (
                f"Across {wf_summary.get('total_files')} reconstructed files, workflow conformance is "
                f"{wf_summary.get('conformance_rate_pct')}%, rework occurs in {wf_summary.get('rework_rate_pct')}%, "
                f"and FIFO deviation rate is {wf_summary.get('fifo_deviation_rate_pct')}%. {bn_text}"
            ),
            "confidence_note": "Derived strictly from timestamped workflow_events without hardcoded dwell labels.",
        })

    if ctx.can_manage_interventions and (svc_rankings or top_bns):
        for idx_rank, unit in enumerate(svc_rankings[:3], start=1):
            br_v = _extract_raw_val(unit, "breach_rate") or 0.0
            dig_v = _extract_raw_val(unit, "digitization_gap") or 0.0
            cd_v = _extract_raw_val(unit, "complaint_density") or 0.0
            driver_parts = []
            if br_v >= 25:
                driver_parts.append(f"elevated SLA breach rate ({br_v}%)")
            if dig_v >= 25:
                driver_parts.append(f"high digitization gap ({dig_v}%)")
            if cd_v >= 35:
                driver_parts.append(f"complaint concentration ({cd_v}/1k)")
            if wf_summary.get("rework_rate_pct", 0) >= 15:
                driver_parts.append(f"workflow rework ({wf_summary.get('rework_rate_pct')}%)")
            if not driver_parts:
                driver_parts.append("multi-indicator risk review threshold")

            priorities.append({
                "recommendation_ref": f"REC-{dims.get('period_label', 'CUR')}-{idx_rank:02d}",
                "priority_rank": idx_rank,
                "priority_band": "HIGH" if (unit.get("score") or 0) >= 55 else "MEDIUM",
                "affected_office": unit.get("office_name"),
                "affected_service": unit.get("service_name"),
                "risk_score": unit.get("score"),
                "evidence_coverage_pct": coverage.get("evidence_coverage_pct"),
                "suggested_action": (
                    f"Conduct targeted process & digitization review for {unit.get('service_name')} at "
                    f"{unit.get('office_name')}, focusing on {', '.join(driver_parts)}."
                ),
                "expected_monitoring_outcome": "Track SLA breach rate, stage P90 dwell, and complaint density in follow-up quarter via governance intervention monitoring.",
                "fabricated_savings_claimed": False,
                "review_status": "PROPOSED_FOR_OVERSIGHT_REVIEW",
            })

    return findings, priorities


def get_or_compute_integrated_assessment(
    db: Session,
    *,
    ctx: AuthorizationContext,
    office: Optional[str] = None,
    service: Optional[str] = None,
    department: Optional[str] = None,
    period: Optional[str] = None,
    source_classification: Optional[str] = None,
    force_recompute: bool = False,
) -> Dict[str, Any]:
    """Compute or load cached integrated cross-module assessment scoped strictly to authorization tier."""
    norm_period = normalize_period(period) or "2026-Q4"
    aggregated = aggregate_cross_module_evidence(
        db,
        ctx=ctx,
        office=office,
        service=service,
        department=department,
        period=norm_period,
        source_classification=source_classification,
    )
    resolved_src = aggregated["dimensions"]["source_classification"]
    sig = compute_cross_module_signature(
        db,
        source_classification=resolved_src,
        period=norm_period,
        office=aggregated["dimensions"]["office"],
        service=aggregated["dimensions"]["service"],
        department=aggregated["dimensions"]["department"],
        tier=ctx.tier,
    )

    correlations = compute_cross_module_correlations(
        db,
        ctx=ctx,
        source_classification=resolved_src,
        period=norm_period,
        department=aggregated["dimensions"]["department"],
    )
    findings, priorities = _build_findings_and_priorities(aggregated, correlations, ctx)

    assessment_uuid = f"ASM-{uuid.uuid4().hex[:10].upper()}"
    if ctx.tier == TIER_OVERSIGHT_MODULE_C:
        existing = (
            db.query(GovernanceAssessment)
            .filter(
                GovernanceAssessment.input_signature == sig,
                GovernanceAssessment.authorization_tier == ctx.tier,
                GovernanceAssessment.compatibility_status != "STALE_INVALIDATED",
            )
            .order_by(GovernanceAssessment.assessment_id.desc())
            .first()
        )
        if existing and not force_recompute:
            assessment_uuid = existing.assessment_uuid
        else:
            row = GovernanceAssessment(
                assessment_uuid=assessment_uuid,
                input_signature=sig,
                office_name=aggregated["dimensions"]["office"] or "All Covered Offices",
                service_name=aggregated["dimensions"]["service"] or "All Covered Services",
                department=aggregated["dimensions"]["department"] or "ALL_DEPARTMENTS",
                period_label=norm_period,
                source_classification=resolved_src,
                authorization_tier=ctx.tier,
                available_modules_json=json.dumps(aggregated["coverage"]["available_modules"]),
                missing_modules_json=json.dumps(aggregated["coverage"]["missing_modules"]),
                evidence_coverage_pct=aggregated["coverage"]["evidence_coverage_pct"],
                compatibility_status=aggregated["compatibility_status"],
                findings_json=json.dumps(findings),
                correlations_json=json.dumps(correlations.get("correlations", [])),
                prioritized_score=(
                    priorities[0]["risk_score"] if priorities and priorities[0].get("risk_score") is not None else None
                ),
                data_quality_warnings_json=json.dumps(aggregated["coverage"]["warnings"]),
            )
            db.add(row)
            db.flush()
            for ev in aggregated["evidence_objects"][:25]:
                db.add(GovernanceEvidenceSnapshot(
                    evidence_uid=ev["evidence_id"],
                    assessment_id=row.assessment_id,
                    originating_module=ev["originating_module"],
                    metric_type=ev["metric_type"],
                    office_code=(ev["office_name"] or "ALL")[:50],
                    service_name=ev["service_name"] or "All Covered Services",
                    period_label=ev["period_label"],
                    value_float=ev["value_float"],
                    value_text=ev["value_text"],
                    unit=(ev["unit"] or "ratio")[:40],
                    sample_size=int(ev["sample_size"] or 0),
                    evidence_coverage_pct=ev["evidence_coverage_pct"],
                    dataset_version=ev["dataset_version"],
                    source_classification=ev["source_classification"],
                    calculation_method=(ev["calculation_method"] or "")[:120],
                    model_version=ev["model_version"],
                    workflow_version=ev["workflow_version"],
                    source_reference=ev["source_reference"],
                    data_limitations=ev["data_limitations"],
                    authorization_scope=ev["authorization_scope"],
                ))
            db.commit()

    return {
        "assessment_uuid": assessment_uuid,
        "input_signature": sig,
        "cache_key": build_cache_key(ctx, sig, office, service, norm_period, resolved_src),
        "dimensions": aggregated["dimensions"],
        "authorization_tier": ctx.tier,
        "compatibility_status": aggregated["compatibility_status"],
        "compatibility_issues": aggregated["compatibility_issues"],
        "coverage": aggregated["coverage"],
        "evidence_objects": aggregated["evidence_objects"],
        "findings": findings,
        "correlations": correlations,
        "prioritized_recommendations": priorities,
        "module_summaries": {
            "module_a": aggregated["module_a"],
            "module_b": {
                "summary": (aggregated["module_b"].get("index_report") or {}).get("summary"),
                "office_rankings": (aggregated["module_b"].get("index_report") or {}).get("office_rankings", [])[:10],
                "office_service_rankings": (aggregated["module_b"].get("index_report") or {}).get("office_service_rankings", [])[:15],
                "ml_summary": aggregated["module_b"].get("ml_summary"),
            },
            "module_c": aggregated["module_c"],
        },
        "source_disclaimer": (
            "SYNTHETIC_DEMONSTRATION: Illustrative synthetic evaluation figures — not official government performance."
            if resolved_src == "SYNTHETIC_DEMONSTRATION"
            else f"Source scope: {resolved_src}."
        ),
    }


def compare_before_after_periods(
    db: Session,
    *,
    ctx: AuthorizationContext,
    baseline_period: str,
    followup_period: str,
    office: Optional[str] = None,
    service: Optional[str] = None,
    department: Optional[str] = None,
    source_classification: Optional[str] = None,
) -> Dict[str, Any]:
    """Compare Module A/B metrics between two explicit periods with transparent confounder & coverage caveats."""
    base_p = normalize_period(baseline_period) or baseline_period
    foll_p = normalize_period(followup_period) or followup_period
    if base_p == foll_p:
        return {
            "status": "INVALID_PERIOD_PAIR",
            "reason": "Baseline period and follow-up period must be distinct.",
            "deltas": {},
        }

    base_agg = aggregate_cross_module_evidence(
        db, ctx=ctx, office=office, service=service, department=department,
        period=base_p, source_classification=source_classification,
    )
    foll_agg = aggregate_cross_module_evidence(
        db, ctx=ctx, office=office, service=service, department=department,
        period=foll_p, source_classification=source_classification,
    )

    def _extract_kpis(agg: Dict[str, Any]) -> Dict[str, Optional[float]]:
        b_sum = ((agg.get("module_b") or {}).get("index_report") or {}).get("summary") or {}
        off_ranks = ((agg.get("module_b") or {}).get("index_report") or {}).get("office_rankings") or []
        top_row = off_ranks[0] if off_ranks else {}
        a_metrics = (agg.get("module_a") or {}).get("metrics") or {}
        wf_sum = (agg.get("module_c") or {}).get("workflow_summary") or {}
        return {
            "avg_risk_index": b_sum.get("average_score"),
            "breach_rate_pct": _extract_raw_val(top_row, "breach_rate"),
            "complaint_density": _extract_raw_val(top_row, "complaint_density"),
            "digitization_gap_pct": _extract_raw_val(top_row, "digitization_gap"),
            "transaction_count": a_metrics.get("transaction_count"),
            "workflow_conformance_pct": wf_sum.get("conformance_rate_pct"),
            "evidence_coverage_pct": (agg.get("coverage") or {}).get("evidence_coverage_pct"),
        }

    base_kpis = _extract_kpis(base_agg)
    foll_kpis = _extract_kpis(foll_agg)
    deltas: Dict[str, Any] = {}
    for k, bv in base_kpis.items():
        fv = foll_kpis.get(k)
        if bv is not None and fv is not None:
            diff = round(float(fv) - float(bv), 2)
            deltas[k] = {
                "baseline": bv,
                "followup": fv,
                "delta": diff,
                "direction": "DECREASED" if diff < 0 else ("INCREASED" if diff > 0 else "UNCHANGED"),
            }
        else:
            deltas[k] = {
                "baseline": bv,
                "followup": fv,
                "delta": None,
                "direction": "INSUFFICIENT_DATA",
            }

    return {
        "status": "COMPLETED",
        "baseline_period": base_p,
        "followup_period": foll_p,
        "source_classification": base_agg["dimensions"]["source_classification"],
        "office": base_agg["dimensions"]["office"] or "All Covered Offices",
        "service": base_agg["dimensions"]["service"] or "All Covered Services",
        "baseline_coverage_pct": (base_agg.get("coverage") or {}).get("evidence_coverage_pct"),
        "followup_coverage_pct": (foll_agg.get("coverage") or {}).get("evidence_coverage_pct"),
        "deltas": deltas,
        "causality_caveat": (
            "Before/after period differences observe operational shifts between quarters. "
            "Seasonal volume swings, concurrent policy changes, or incomplete period data may confound outcomes; "
            "these deltas do not independently establish causal proof."
        ),
    }


def create_intervention(
    db: Session,
    *,
    ctx: AuthorizationContext,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    if not ctx.can_manage_interventions:
        raise PermissionError("Only authorized oversight officers can register governance interventions.")

    code = f"INT-{uuid.uuid4().hex[:8].upper()}"
    baseline_p = normalize_period(payload.get("baseline_period")) or "2026-Q4"
    source_cls = payload.get("source_classification") or "SYNTHETIC_DEMONSTRATION"
    base_snapshot = aggregate_cross_module_evidence(
        db,
        ctx=ctx,
        office=payload.get("affected_office"),
        service=payload.get("affected_service"),
        period=baseline_p,
        source_classification=source_cls,
    )
    b_sum = ((base_snapshot.get("module_b") or {}).get("index_report") or {}).get("summary") or {}
    base_metrics = {
        "avg_risk_index": b_sum.get("average_score"),
        "total_units": b_sum.get("total_units"),
        "evidence_coverage_pct": (base_snapshot.get("coverage") or {}).get("evidence_coverage_pct"),
    }

    row = GovernanceIntervention(
        intervention_code=code,
        recommendation_ref=payload.get("recommendation_ref"),
        associated_findings=payload.get("associated_findings") or "",
        proposed_intervention=payload["proposed_intervention"],
        affected_office=payload.get("affected_office") or "All Covered Offices",
        affected_service=payload.get("affected_service") or "All Covered Services",
        review_status="PROPOSED",
        responsible_role=payload.get("responsible_role") or "District Nodal Officer",
        target_review_date=payload.get("target_review_date"),
        baseline_period=baseline_p,
        baseline_metrics_json=json.dumps(base_metrics),
        review_notes=payload.get("review_notes"),
        source_classification=base_snapshot["dimensions"]["source_classification"],
        created_by=ctx.user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_intervention(row)


def update_intervention_status(
    db: Session,
    *,
    ctx: AuthorizationContext,
    intervention_id: int,
    new_status: str,
    review_notes: Optional[str] = None,
    followup_period: Optional[str] = None,
) -> Dict[str, Any]:
    if not ctx.can_manage_interventions:
        raise PermissionError("Only authorized oversight officers can update governance interventions.")
    status_up = (new_status or "").strip().upper()
    if status_up not in VALID_INTERVENTION_STATUSES:
        raise ValueError(f"Invalid review_status '{new_status}'. Allowed: {sorted(VALID_INTERVENTION_STATUSES)}")

    row = db.query(GovernanceIntervention).filter(GovernanceIntervention.intervention_id == intervention_id).first()
    if not row:
        raise LookupError("Intervention record not found.")

    row.review_status = status_up
    if review_notes is not None:
        row.review_notes = review_notes
    if followup_period:
        foll_p = normalize_period(followup_period) or followup_period
        row.followup_period = foll_p
        comp = compare_before_after_periods(
            db,
            ctx=ctx,
            baseline_period=row.baseline_period or "2026-Q3",
            followup_period=foll_p,
            office=row.affected_office,
            service=row.affected_service,
            source_classification=row.source_classification,
        )
        row.followup_metrics_json = json.dumps(comp.get("deltas", {}))
    row.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(row)
    return serialize_intervention(row)


def list_interventions(db: Session, source_classification: Optional[str] = None) -> List[Dict[str, Any]]:
    q = db.query(GovernanceIntervention)
    if source_classification:
        q = q.filter(GovernanceIntervention.source_classification == source_classification)
    rows = q.order_by(GovernanceIntervention.intervention_id.desc()).all()
    return [serialize_intervention(r) for r in rows]


def serialize_intervention(row: GovernanceIntervention) -> Dict[str, Any]:
    def _j(raw: Optional[str]) -> Any:
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except Exception:
            return {}

    return {
        "intervention_id": row.intervention_id,
        "intervention_code": row.intervention_code,
        "recommendation_ref": row.recommendation_ref,
        "associated_findings": row.associated_findings,
        "proposed_intervention": row.proposed_intervention,
        "affected_office": row.affected_office,
        "affected_service": row.affected_service,
        "review_status": row.review_status,
        "responsible_role": row.responsible_role,
        "target_review_date": row.target_review_date,
        "baseline_period": row.baseline_period,
        "baseline_metrics": _j(row.baseline_metrics_json),
        "followup_period": row.followup_period,
        "followup_metrics": _j(row.followup_metrics_json),
        "review_notes": row.review_notes,
        "source_classification": row.source_classification,
        "created_at": row.created_at.isoformat() + "Z" if row.created_at else None,
        "updated_at": row.updated_at.isoformat() + "Z" if row.updated_at else None,
    }


def invalidate_cross_module_cache(db: Session, *, reason: str, actor_id: Optional[int] = None) -> int:
    """Mark previously persisted cross-module assessments stale so next access recomputes from fresh source data."""
    rows = (
        db.query(GovernanceAssessment)
        .filter(GovernanceAssessment.compatibility_status != "STALE_INVALIDATED")
        .all()
    )
    count = 0
    for r in rows:
        r.compatibility_status = "STALE_INVALIDATED"
        try:
            w = json.loads(r.data_quality_warnings_json or "[]")
        except Exception:
            w = []
        w.append(f"Invalidated on {datetime.utcnow().isoformat()}Z: {reason}")
        r.data_quality_warnings_json = json.dumps(w)
        count += 1
    if count:
        db.commit()
    return count


def get_admin_system_monitoring(db: Session) -> Dict[str, Any]:
    """
    Administrative Monitoring Summary (Phase 8 Section 10).
    Exposes dataset freshness, pipeline job statuses, RAG verification counts, ML model versions,
    and report generation counts — ZERO confidential Module C desk/file movements or private citizen drafts!
    """
    latest_import = db.query(DatasetImport).order_by(DatasetImport.import_id.desc()).first()
    latest_idx_run = db.query(TransparencyCalculationRun).order_by(TransparencyCalculationRun.run_id.desc()).first()
    latest_ml_run = db.query(MLExecutionRun).order_by(MLExecutionRun.ml_run_id.desc()).first()
    latest_wf_run = db.query(WorkflowCalculationRun).order_by(WorkflowCalculationRun.calc_run_id.desc()).first()
    latest_asm = db.query(GovernanceAssessment).order_by(GovernanceAssessment.assessment_id.desc()).first()
    stale_count = (
        db.query(GovernanceAssessment)
        .filter(GovernanceAssessment.compatibility_status == "STALE_INVALIDATED")
        .count()
    )

    verified_docs = db.query(KnowledgeDocument).filter(KnowledgeDocument.verification_status == "VERIFIED").count()
    total_docs = db.query(KnowledgeDocument).count()
    active_models = db.query(MLModelRegistry).filter(MLModelRegistry.is_active == True).count()  # noqa: E712
    report_count = db.query(GovernanceReportRecord).count()
    recent_reports = db.query(GovernanceReportRecord).order_by(GovernanceReportRecord.report_id.desc()).limit(5).all()

    return {
        "monitoring_scope": "ADMIN_SYSTEM_MONITORING_ONLY",
        "privacy_notice": "Confidential internal file movements, desk distributions, and private citizen drafts are excluded from Administrative Monitoring.",
        "knowledge_base": {
            "total_documents": total_docs,
            "verified_documents": verified_docs,
        },
        "datasets": {
            "total_imports": db.query(DatasetImport).count(),
            "last_import_dataset": latest_import.dataset_name if latest_import else None,
            "last_import_source": latest_import.source_classification if latest_import else None,
            "last_import_status": latest_import.import_status if latest_import else None,
            "last_import_at": latest_import.uploaded_at.isoformat() + "Z" if latest_import and latest_import.uploaded_at else None,
        },
        "calculation_pipelines": {
            "module_b_index_last_run_at": latest_idx_run.started_at.isoformat() + "Z" if latest_idx_run and latest_idx_run.started_at else None,
            "module_b_index_status": latest_idx_run.status if latest_idx_run else "NOT_RUN",
            "module_b_ml_last_run_at": latest_ml_run.started_at.isoformat() + "Z" if latest_ml_run and latest_ml_run.started_at else None,
            "module_b_ml_status": latest_ml_run.status if latest_ml_run else "NOT_RUN",
            "active_ml_models": active_models,
            "module_c_workflow_last_run_at": latest_wf_run.started_at.isoformat() + "Z" if latest_wf_run and latest_wf_run.started_at else None,
            "module_c_workflow_status": latest_wf_run.status if latest_wf_run else "NOT_RUN",
        },
        "cross_module_cache": {
            "latest_assessment_uuid": latest_asm.assessment_uuid if latest_asm else None,
            "latest_compatibility_status": latest_asm.compatibility_status if latest_asm else "NONE",
            "latest_evidence_coverage_pct": latest_asm.evidence_coverage_pct if latest_asm else None,
            "stale_assessment_count": stale_count,
            "computed_at": latest_asm.computed_at.isoformat() + "Z" if latest_asm and latest_asm.computed_at else None,
        },
        "reports": {
            "total_exported_reports": report_count,
            "recent_exports": [
                {
                    "report_uuid": r.report_uuid,
                    "title": r.title,
                    "format": r.file_format,
                    "period": r.period_label,
                    "generated_at": r.generated_at.isoformat() + "Z" if r.generated_at else None,
                }
                for r in recent_reports
            ],
        },
    }
