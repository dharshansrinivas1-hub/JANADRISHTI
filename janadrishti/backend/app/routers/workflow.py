"""Phase 7 Module C File-Movement, Process Mining, Conformance & Bottleneck API."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.utils import get_admin_user, get_file_analytics_user
from app.database import get_db
from app.models import (
    AuditLog,
    ReconstructedFileJourney,
    User,
    WorkflowCalculationRun,
    WorkflowEvent,
    WorkflowRecommendation,
    WorkflowStageBaseline,
)
from app.workflow.analytics_engine import (
    analyze_discretionary_and_desks,
    build_workflow_heatmaps,
    detect_stage_bottlenecks_and_anomalies,
    discover_process_graph,
    run_workflow_intelligence_pipeline,
)
from app.workflow.reconstruction import _jload, analyze_fifo_queues
from app.workflow.synthetic_workflow import seed_synthetic_workflow_bundle

router = APIRouter(prefix="/workflow", tags=["Phase 7 Module C File-Movement Intelligence"])

EVAL_SUMMARY_PATH = (
    Path(__file__).resolve().parents[1] / "workflow" / "evaluation" / "workflow_benchmark_summary.json"
)

_ALLOWED_MODULE_C_SOURCES = {"SYNTHETIC_DEMONSTRATION", "AUTHORIZED_INTERNAL_GOVERNMENT"}


class WorkflowRecalculateRequest(BaseModel):
    source_classification: str = Field(default="SYNTHETIC_DEMONSTRATION")
    period_label: Optional[str] = None
    force: bool = False


def _validate_module_c_source(source_classification: str) -> str:
    sc = (source_classification or "SYNTHETIC_DEMONSTRATION").strip().upper()
    if sc not in _ALLOWED_MODULE_C_SOURCES:
        raise HTTPException(
            status_code=403,
            detail=f"Source classification '{sc}' is not permitted for Module C file-movement analytics. Only AUTHORIZED_INTERNAL_GOVERNMENT or SYNTHETIC_DEMONSTRATION are allowed.",
        )
    return sc


def _serialize_journey(row: ReconstructedFileJourney) -> Dict[str, Any]:
    return {
        "journey_id": row.journey_id,
        "file_ref_pseudo": row.file_ref_pseudo,
        "workflow_code": row.workflow_code,
        "workflow_version": row.workflow_version,
        "service_name": row.service_name,
        "office_code": row.office_code,
        "office_name": row.office_name,
        "department": row.department,
        "district": row.district,
        "period_label": row.period_label,
        "source_classification": row.source_classification,
        "priority_category": row.priority_category,
        "completion_status": row.completion_status,
        "conformance_status": row.conformance_status,
        "total_elapsed_days": row.total_elapsed_days,
        "active_processing_days": row.active_processing_days,
        "queue_wait_days": row.queue_wait_days,
        "hold_days": row.hold_days,
        "rework_count": row.rework_count,
        "transfer_count": row.transfer_count,
        "stage_occurrences": _jload(row.stage_occurrences_json, []),
        "conformance_findings": _jload(row.conformance_findings_json, {}),
        "data_quality_notes": row.data_quality_notes,
        "calculated_at": row.calculated_at.isoformat() if row.calculated_at else None,
    }


def _load_or_compute_journeys(
    db: Session,
    *,
    source_classification: str,
    period_label: Optional[str] = None,
) -> List[Dict[str, Any]]:
    q = db.query(ReconstructedFileJourney).filter(
        ReconstructedFileJourney.source_classification == source_classification
    )
    if period_label:
        q = q.filter(ReconstructedFileJourney.period_label == period_label)
    rows = q.all()
    if not rows:
        has_raw = (
            db.query(WorkflowEvent)
            .filter(WorkflowEvent.source_classification == source_classification)
            .count()
            > 0
        )
        if has_raw:
            run_workflow_intelligence_pipeline(
                db, source_classification=source_classification, period_label=period_label
            )
            q2 = db.query(ReconstructedFileJourney).filter(
                ReconstructedFileJourney.source_classification == source_classification
            )
            if period_label:
                q2 = q2.filter(ReconstructedFileJourney.period_label == period_label)
            rows = q2.all()
    out = [_serialize_journey(r) for r in rows]
    for item in out:
        item["office_type"] = "Standard Office"
    return out


@router.post("/recalculate")
def recalculate_workflow_endpoint(
    payload: WorkflowRecalculateRequest,
    db: Session = Depends(get_db),
    authorized_user: User = Depends(get_file_analytics_user),
):
    """Module C: Trigger deterministic idempotent workflow reconstruction & process mining."""
    sc = _validate_module_c_source(payload.source_classification)
    res = run_workflow_intelligence_pipeline(
        db,
        source_classification=sc,
        period_label=payload.period_label,
        force=payload.force,
        triggered_by=authorized_user.id,
    )
    from app.governance.assessment import invalidate_cross_module_cache
    invalidate_cross_module_cache(db, reason=f"Module C workflow recalculated ({sc})", actor_id=authorized_user.id)
    return {
        "status": res["status"],
        "run_uuid": res["run_uuid"],
        "source_classification": sc,
        "period_label": res["period_label"],
        "summary": res["summary"],
    }


@router.post("/synthetic-seed")
def seed_synthetic_workflows_endpoint(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Admin-only: Seed 20-scenario reproducible synthetic raw workflow dataset & run pipeline."""
    stats = seed_synthetic_workflow_bundle(db)
    run_res = run_workflow_intelligence_pipeline(
        db, source_classification="SYNTHETIC_DEMONSTRATION", force=True, triggered_by=admin.id
    )
    db.add(AuditLog(user_id=admin.id, action=f"SEED_SYNTHETIC_WORKFLOWS_P7:{run_res['summary'].get('files_reconstructed', 0)}"))
    db.commit()
    return {
        "seed_stats": {k: v for k, v in stats.items() if k != "expected_ground_truth"},
        "pipeline_summary": run_res["summary"],
    }


@router.get("/journeys")
def list_reconstructed_journeys(
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    period_label: Optional[str] = Query(None),
    office_name: Optional[str] = Query(None),
    service_name: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    workflow_code: Optional[str] = Query(None),
    conformance_status: Optional[str] = Query(None),
    completion_status: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=600),
    db: Session = Depends(get_db),
    authorized_user: User = Depends(get_file_analytics_user),
):
    sc = _validate_module_c_source(source_classification)
    journeys = _load_or_compute_journeys(db, source_classification=sc, period_label=period_label)
    filtered = []
    for j in journeys:
        if office_name and office_name.lower() not in j["office_name"].lower():
            continue
        if service_name and service_name.lower() not in j["service_name"].lower():
            continue
        if department and department.lower() not in j["department"].lower():
            continue
        if workflow_code and workflow_code.upper() != j["workflow_code"].upper():
            continue
        if conformance_status and conformance_status.upper() != j["conformance_status"].upper():
            continue
        if completion_status and completion_status.upper() != j["completion_status"].upper():
            continue
        filtered.append(j)

    filtered.sort(key=lambda x: x["total_elapsed_days"], reverse=True)
    return {
        "source_classification": sc,
        "total_matched": len(filtered),
        "journeys": filtered[:limit],
        "privacy_notice": "Pseudonymous file references only; unauthorized citizen identities omitted.",
    }


@router.get("/journeys/{file_ref}")
def get_single_file_journey(
    file_ref: str,
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    db: Session = Depends(get_db),
    authorized_user: User = Depends(get_file_analytics_user),
):
    sc = _validate_module_c_source(source_classification)
    journeys = _load_or_compute_journeys(db, source_classification=sc)
    for j in journeys:
        if j["file_ref_pseudo"] == file_ref:
            return j
    raise HTTPException(status_code=404, detail="Reconstructed file journey not found in authorized scope.")


@router.get("/baselines")
def list_stage_baselines(
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    service_name: Optional[str] = Query(None),
    stage_id: Optional[str] = Query(None),
    period_label: Optional[str] = Query(None),
    observation_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    authorized_user: User = Depends(get_file_analytics_user),
):
    sc = _validate_module_c_source(source_classification)
    _load_or_compute_journeys(db, source_classification=sc)
    q = db.query(WorkflowStageBaseline).filter(WorkflowStageBaseline.source_classification == sc)
    if service_name:
        q = q.filter(WorkflowStageBaseline.service_name.ilike(f"%{service_name}%"))
    if stage_id:
        q = q.filter(WorkflowStageBaseline.stage_id == stage_id)
    if period_label:
        q = q.filter(WorkflowStageBaseline.period_label == period_label)
    if observation_type:
        q = q.filter(WorkflowStageBaseline.observation_type == observation_type.upper())

    rows = q.order_by(WorkflowStageBaseline.p90_days.desc()).limit(250).all()
    return {
        "source_classification": sc,
        "total": len(rows),
        "baselines": [
            {
                "baseline_id": r.baseline_id,
                "service_name": r.service_name,
                "workflow_code": r.workflow_code,
                "workflow_version": r.workflow_version,
                "stage_id": r.stage_id,
                "office_type": r.office_type,
                "period_label": r.period_label,
                "priority_category": r.priority_category,
                "observation_type": r.observation_type,
                "sample_size": r.sample_size,
                "mean_days": r.mean_days,
                "median_days": r.median_days,
                "p75_days": r.p75_days,
                "p90_days": r.p90_days,
                "p95_days": r.p95_days,
                "iqr_days": r.iqr_days,
                "mad_days": r.mad_days,
                "is_insufficient_sample": bool(r.is_insufficient_sample),
                "pending_count": r.pending_count,
                "throughput_count": r.throughput_count,
                "wip_count": r.wip_count,
            }
            for r in rows
        ],
    }


@router.get("/process-graph")
def get_process_graph_endpoint(
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    service_name: Optional[str] = Query(None),
    period_label: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    authorized_user: User = Depends(get_file_analytics_user),
):
    sc = _validate_module_c_source(source_classification)
    journeys = _load_or_compute_journeys(db, source_classification=sc, period_label=period_label)
    if service_name:
        journeys = [j for j in journeys if service_name.lower() in j["service_name"].lower()]
    graph = discover_process_graph(journeys)
    return {
        "source_classification": sc,
        "service_filter": service_name,
        "period_filter": period_label,
        **graph,
    }


@router.get("/intelligence")
def get_comprehensive_bottleneck_intelligence(
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    department: Optional[str] = Query(None),
    office_name: Optional[str] = Query(None),
    service_name: Optional[str] = Query(None),
    workflow_code: Optional[str] = Query(None),
    stage_id: Optional[str] = Query(None),
    period_label: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    authorized_user: User = Depends(get_file_analytics_user),
):
    sc = _validate_module_c_source(source_classification)
    journeys = _load_or_compute_journeys(db, source_classification=sc, period_label=period_label)
    filtered = []
    for j in journeys:
        if department and department.lower() not in j["department"].lower():
            continue
        if office_name and office_name.lower() not in j["office_name"].lower():
            continue
        if service_name and service_name.lower() not in j["service_name"].lower():
            continue
        if workflow_code and workflow_code.upper() != j["workflow_code"].upper():
            continue
        filtered.append(j)

    if not filtered:
        return {
            "source_classification": sc,
            "no_data": True,
            "journeys_count": 0,
            "message": "No raw workflow events matched the selected filters/scope.",
        }

    base_rows = (
        db.query(WorkflowStageBaseline)
        .filter(WorkflowStageBaseline.source_classification == sc)
        .all()
    )
    baselines_dicts = [
        {
            "service_name": b.service_name,
            "workflow_code": b.workflow_code,
            "workflow_version": b.workflow_version,
            "stage_id": b.stage_id,
            "office_type": b.office_type,
            "period_label": b.period_label,
            "priority_category": b.priority_category,
            "observation_type": b.observation_type,
            "sample_size": b.sample_size,
            "mean_days": b.mean_days,
            "median_days": b.median_days,
            "p90_days": b.p90_days,
            "iqr_days": b.iqr_days,
            "mad_days": b.mad_days,
            "is_insufficient_sample": bool(b.is_insufficient_sample),
        }
        for b in base_rows
    ]
    bottleneck_res = detect_stage_bottlenecks_and_anomalies(filtered, baselines_dicts)
    if stage_id:
        bottleneck_res["stage_bottlenecks"] = [b for b in bottleneck_res["stage_bottlenecks"] if b["stage_id"] == stage_id]
        bottleneck_res["office_bottlenecks"] = [b for b in bottleneck_res["office_bottlenecks"] if b["stage_id"] == stage_id]

    fifo_res = analyze_fifo_queues(filtered)
    heatmaps = build_workflow_heatmaps(filtered)
    disc_desks = analyze_discretionary_and_desks(filtered)
    graph = discover_process_graph(filtered)

    recs = (
        db.query(WorkflowRecommendation)
        .filter(WorkflowRecommendation.source_classification == sc)
        .order_by(WorkflowRecommendation.wf_rec_id.desc())
        .limit(12)
        .all()
    )

    return {
        "source_classification": sc,
        "no_data": False,
        "journeys_count": len(filtered),
        "bottlenecks": bottleneck_res,
        "fifo_analysis": fifo_res,
        "heatmaps": heatmaps,
        "discretionary_and_desks": disc_desks,
        "process_graph": graph,
        "recommendations": [
            {
                "wf_rec_id": r.wf_rec_id,
                "service_name": r.service_name,
                "stage_id": r.stage_id,
                "office_scope": r.office_scope,
                "recommendation_type": r.recommendation_type,
                "finding_summary": r.finding_summary,
                "measured_evidence": r.measured_evidence,
                "expected_objective": r.expected_objective,
                "implementation_dependencies": r.implementation_dependencies,
                "legal_considerations": r.legal_considerations,
                "data_limitations": r.data_limitations,
                "priority": r.priority,
            }
            for r in recs
        ],
    }


@router.get("/runs")
def list_workflow_runs(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    authorized_user: User = Depends(get_file_analytics_user),
):
    rows = db.query(WorkflowCalculationRun).order_by(WorkflowCalculationRun.calc_run_id.desc()).limit(limit).all()
    return {
        "runs": [
            {
                "calc_run_id": r.calc_run_id,
                "run_uuid": r.run_uuid,
                "source_classification": r.source_classification,
                "period_label": r.period_label,
                "status": r.status,
                "files_reconstructed": r.files_reconstructed,
                "events_processed": r.events_processed,
                "events_excluded_invalid": r.events_excluded_invalid,
                "summary": _jload(r.summary_json, {}),
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            }
            for r in rows
        ]
    }


@router.get("/evaluation/benchmark")
def get_workflow_benchmark_summary(
    authorized_user: User = Depends(get_file_analytics_user),
):
    if EVAL_SUMMARY_PATH.exists():
        try:
            return {"available": True, "benchmark": json.loads(EVAL_SUMMARY_PATH.read_text(encoding="utf-8"))}
        except Exception:
            pass
    return {"available": False, "note": "Run scripts/evaluate_phase7_workflow.py for full benchmark output."}
