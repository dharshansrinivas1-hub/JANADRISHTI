import csv
import io
import json
from collections import Counter
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.auth.utils import (
    get_admin_user,
    get_current_user,
    get_file_analytics_user,
    get_oversight_user,
)
from app.database import get_db
from app.models import (
    FileAnalyticsRecord,
    Grievance,
    RtiRequest,
    Service,
    TransparencyCalculationRun,
    TransparencyIndex,
    TransparencyIndicator,
    User,
)
from app.schemas import (
    FileAnalyticsRecordResponse,
    NLQueryRequest,
    NLQueryResponse,
    TransparencyCalculateRequest,
    TransparencyExplainResponse,
    TransparencyIndexResponse,
    TransparencyRecalculateRequest,
    TransparencyScoringConfigUpdate,
)
from app.services.document_exporter import export_document_docx, export_document_pdf
from app.services.indicator_normalization import (
    get_active_scoring_config,
    list_scoring_config_history,
    save_scoring_config_version,
)
from app.services.indicator_pipeline import recalculate_transparency_indicators
from app.services.transparency_engine import (
    build_transparency_diagnostics,
    compute_transparency_index_report,
    compute_weight_sensitivity_analysis,
    get_historical_comparison,
)

router = APIRouter(prefix="/analytics", tags=["Transparency & File Movement Analytics"])


@router.get("/transparency", response_model=List[TransparencyIndexResponse])
def get_transparency_index(
    office: Optional[str] = Query(None, description="Filter index by office name"),
    service: Optional[str] = Query(None, description="Filter index by service name"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Aggregate public Transparency summary (accessible to authenticated users)."""
    query = db.query(TransparencyIndex)
    if office:
        query = query.filter(TransparencyIndex.office_name.like(f"%{office}%"))
    if service:
        query = query.filter(TransparencyIndex.service_name.like(f"%{service}%"))

    rows = query.order_by(TransparencyIndex.risk_score.desc()).all()
    return [
        TransparencyIndexResponse(
            index_id=r.index_id,
            office_name=r.office_name,
            service_name=r.service_name,
            breach_rate=r.breach_rate,
            complaint_density=r.complaint_density,
            digitization_gap=r.digitization_gap,
            risk_score=r.risk_score,
            data_source="demonstration_seed",
        )
        for r in rows
    ]


@router.get("/transparency/explain", response_model=TransparencyExplainResponse)
def explain_transparency_rankings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Grounded aggregate explanation strictly derived from database metrics."""
    rows = db.query(TransparencyIndex).order_by(TransparencyIndex.risk_score.desc()).all()
    if not rows:
        return TransparencyExplainResponse(
            summary_en="No transparency records are currently available in the database.",
            summary_kn="ಡೇಟಾಬೇಸ್‌ನಲ್ಲಿ ಪ್ರಸ್ತುತ ಯಾವುದೇ ಪಾರದರ್ಶಕತೆ ದಾಖಲೆಗಳು ಲಭ್ಯವಿಲ್ಲ.",
            top_risk_offices=[],
            methodology="Composite index combining SLA breach rate, complaint density per 1k requests, and digitization gap.",
            data_source_label="unavailable",
        )

    highest = rows[0]
    lowest = rows[-1]
    avg_risk = round(sum(r.risk_score for r in rows) / len(rows), 2)

    top_list = []
    for r in rows[:3]:
        drivers = []
        if r.breach_rate >= 25:
            drivers.append(f"high SLA breach rate ({r.breach_rate}%)")
        if r.complaint_density >= 40:
            drivers.append(f"elevated complaint density ({r.complaint_density}/1k)")
        if r.digitization_gap >= 20:
            drivers.append(f"manual processing / digitization gap ({r.digitization_gap}%)")
        if not drivers:
            drivers.append(f"moderate delay metrics ({r.breach_rate}% breach)")

        top_list.append({
            "office_name": r.office_name,
            "service_name": r.service_name,
            "risk_score": r.risk_score,
            "explanation": f"Risk Score {r.risk_score} driven by " + ", ".join(drivers) + ".",
        })

    summary_en = (
        f"Across {len(rows)} tracked office-service records (demonstration seed dataset), the average Transparency Risk Score is {avg_risk}/100. "
        f"Highest upgrade priority is {highest.office_name} ({highest.service_name}, Risk Score {highest.risk_score} with {highest.breach_rate}% breach rate and {highest.digitization_gap}% digitization gap). "
        f"Lowest risk is {lowest.office_name} ({lowest.service_name}, Risk Score {lowest.risk_score}). "
        f"These figures reflect statistical service-delay indicators and not accusations against individual officials."
    )
    summary_kn = (
        f"ಪರಿಶೀಲಿಸಿದ {len(rows)} ಕಚೇರಿ-ಸೇವಾ ದಾಖಲೆಗಳಲ್ಲಿ (ಪ್ರದರ್ಶನ ಡೇಟಾಸೆಟ್) ಸರಾಸರಿ ಅಪಾಯ ಸೂಚ್ಯಂಕ {avg_risk}/100 ಆಗಿದೆ. "
        f"{highest.office_name} ({highest.service_name}) ಅತ್ಯಧಿಕ {highest.risk_score} ಸ್ಕೋರ್ ಹೊಂದಿದ್ದು ಡಿಜಿಟಲೀಕರಣ ಸುಧಾರಣೆಗೆ ಆದ್ಯತೆ ಹೊಂದಿದೆ. "
        f"{lowest.office_name} ಕನಿಷ್ಠ {lowest.risk_score} ಸ್ಕೋರ್ ಹೊಂದಿದೆ."
    )

    return TransparencyExplainResponse(
        summary_en=summary_en,
        summary_kn=summary_kn,
        top_risk_offices=top_list,
        methodology="Risk Score is evaluated from Sakala SLA breach rate, normalized complaint density (/1,000 applications), and digitization gap percentage.",
        data_source_label="demonstration_seed",
    )


# --- Oversight Officer Module B: Dedicated Transparency Diagnostic ---
@router.get("/diagnostic")
def get_transparency_diagnostic_report(
    department: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    office: Optional[str] = Query(None),
    service: Optional[str] = Query(None),
    issue_category: Optional[str] = Query(None),
    period: str = Query("2026-Q4"),
    source_classification: Optional[str] = Query(None),
    use_ai_summary: bool = Query(True),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return build_transparency_diagnostics(
        db=db,
        department=department,
        district=district,
        office=office,
        service=service,
        issue_category=issue_category,
        period=period,
        source_classification=source_classification,
        use_ai_summary=use_ai_summary,
    )


# --- Oversight Officer Module B: Dedicated Numerical Transparency-Risk Index ---
@router.get("/index")
def get_computed_transparency_index(
    period: str = Query("2026-Q4"),
    source_classification: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    office: Optional[str] = Query(None),
    service: Optional[str] = Query(None),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return compute_transparency_index_report(
        db=db,
        period=period,
        source_classification=source_classification,
        department=department,
        district=district,
        office=office,
        service=service,
    )


@router.post("/index/calculate")
def calculate_custom_transparency_index(
    req: TransparencyCalculateRequest,
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return compute_transparency_index_report(
            db=db,
            weights=req.weights,
            thresholds=req.thresholds,
            period=req.period,
            source_classification=req.source_classification,
            department=req.department,
            district=req.district,
            office=req.office,
            service=req.service,
            min_sample_override=req.min_sample_override,
            persist_snapshot=req.persist_snapshot,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/index/compare")
def compare_transparency_periods(
    period: str = Query("2026-Q4"),
    previous_period: str = Query("2026-Q3"),
    source_classification: Optional[str] = Query(None),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return get_historical_comparison(
        db=db,
        period=period,
        previous_period=previous_period,
        source_classification=source_classification,
    )


@router.get("/sensitivity")
def get_weight_sensitivity(
    period: str = Query("2026-Q4"),
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return compute_weight_sensitivity_analysis(db=db, period=period, source_classification=source_classification)


@router.post("/recalculate")
def trigger_manual_recalculation(
    req: TransparencyRecalculateRequest,
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return recalculate_transparency_indicators(
            db,
            period_label=req.period_label,
            source_classification=req.source_classification,
            trigger_source="OVERSIGHT_MANUAL_RECALCULATE",
            triggered_by=officer.id,
            force=req.force,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/runs")
def list_calculation_runs(
    limit: int = Query(15, ge=1, le=50),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    rows = (
        db.query(TransparencyCalculationRun)
        .order_by(TransparencyCalculationRun.run_id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "run_id": r.run_id,
            "run_uuid": r.run_uuid,
            "trigger_source": r.trigger_source,
            "period_label": r.period_label,
            "source_classification": r.source_classification,
            "config_version": r.config_version,
            "status": r.status,
            "records_evaluated": r.records_evaluated,
            "groups_computed": r.groups_computed,
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in rows
    ]


@router.get("/config")
def get_scoring_configurations(
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return {
        "active": get_active_scoring_config(db),
        "history": list_scoring_config_history(db)[:10],
    }


@router.put("/config")
def update_scoring_configuration(
    req: TransparencyScoringConfigUpdate,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Authorized Admin update of versioned normalization thresholds, weights, and evidence minimums."""
    try:
        return save_scoring_config_version(
            db,
            weights=req.weights,
            normalization_profile=req.normalization_profile,
            risk_thresholds=req.risk_thresholds,
            min_evidence_coverage_pct=req.min_evidence_coverage_pct,
            min_sample_size=req.min_sample_size,
            partial_digital_weight=req.partial_digital_weight,
            config_note=req.config_note,
            actor_id=admin.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/index/export")
def export_transparency_index_report(
    format: str = Query("pdf"),
    period: str = Query("2026-Q4"),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
):
    report = compute_transparency_index_report(db=db, period=period)
    fmt = format.strip().lower()

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Office Name", "Department", "District", "Service", "Score", "Classification", "Confidence", "Missing Indicators"])
        for row in report["by_office"]:
            writer.writerow([
                row["office_name"],
                row["department"],
                row["district"],
                row["service_name"],
                row["score"],
                row["risk_classification"],
                row["confidence_level"],
                ", ".join(row["missing_indicators"]),
            ])
        return Response(
            content=buf.getvalue().encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="transparency_index_{period}.csv"'},
        )

    lines = [
        f"Period: {period} | Data Source: {report['data_source_label']}",
        f"Overall Score: {report['overall']['score']} ({report['overall']['risk_classification']}) | Confidence: {report['overall']['confidence_level']}",
        f"Methodology: {report['methodology']['description']}",
        "",
        "Office Rankings:",
    ]
    for r in report["by_office"]:
        missing_str = f" | Missing: {', '.join(r['missing_indicators'])}" if r["missing_indicators"] else ""
        lines.append(
            f"- {r['office_name']} ({r['service_name']}): Score={r['score']} [{r['risk_classification']}], Confidence={r['confidence_level']}{missing_str}"
        )
    body = "\n".join(lines)

    if fmt == "docx":
        docx_bytes = export_document_docx("Janadrishti Transparency-Risk Index Report", body, "English")
        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="transparency_index_{period}.docx"'},
        )

    pdf_bytes = export_document_pdf("Janadrishti Transparency-Risk Index Report", body, "English")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="transparency_index_{period}.pdf"'},
    )


@router.get("/departments")
def get_department_and_office_analytics(
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Oversight Officer Department and Office Analytics."""
    rows = db.query(TransparencyIndex).all()
    services = db.query(Service).all()
    svc_to_dept = {s.service_name.split(" (")[0]: s.department for s in services}

    dept_buckets: Dict[str, List[TransparencyIndex]] = {}
    for r in rows:
        dept = svc_to_dept.get(r.service_name, "Karnataka Departmental Office")
        dept_buckets.setdefault(dept, []).append(r)

    departments_summary = []
    for dept, items in dept_buckets.items():
        departments_summary.append({
            "department": dept,
            "office_count": len(items),
            "avg_risk_score": round(sum(x.risk_score for x in items) / len(items), 2),
            "avg_breach_rate": round(sum(x.breach_rate for x in items) / len(items), 2),
            "avg_digitization_gap": round(sum(x.digitization_gap for x in items) / len(items), 2),
            "highest_risk_office": max(items, key=lambda x: x.risk_score).office_name,
        })

    departments_summary.sort(key=lambda d: d["avg_risk_score"], reverse=True)
    return {
        "data_source_label": "demonstration_seed",
        "departments": departments_summary,
    }


@router.get("/offices")
def get_office_analytics(
    district: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    period: str = Query("2026-Q4"),
    source_classification: Optional[str] = Query(None),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Oversight Officer Office-Level Analytics across normalized indicators (no silent period fallback)."""
    q = db.query(TransparencyIndicator).filter(TransparencyIndicator.period_label == period)
    if source_classification:
        q = q.filter(TransparencyIndicator.source_classification == source_classification)
    if district:
        q = q.filter(TransparencyIndicator.district.like(f"%{district}%"))
    if department:
        q = q.filter(TransparencyIndicator.department.like(f"%{department}%"))
    rows = q.all()
    offices = []
    for r in rows:
        offices.append({
            "office_name": r.office_name,
            "department": r.department,
            "district": r.district,
            "service_name": r.service_name,
            "breach_rate_score": r.breach_rate_score,
            "complaint_density_score": r.complaint_density_score,
            "rti_pattern_score": r.rti_pattern_score,
            "digitization_gap_score": r.digitization_gap_score,
            "processing_variance_score": r.processing_variance_score,
            "sample_size": r.sample_size,
            "is_demo_data": bool(r.is_demo_data),
        })
    offices.sort(key=lambda x: x["breach_rate_score"] or 0, reverse=True)
    return {"data_source_label": "demonstration_seed", "offices": offices}


@router.get("/services")
def get_service_performance_analytics(
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Oversight Officer Service-Wise Performance & Delay Analysis."""
    rows = db.query(TransparencyIndicator).filter(TransparencyIndicator.period_label == "2026-Q4").all()
    buckets: Dict[str, List[TransparencyIndicator]] = {}
    for r in rows:
        buckets.setdefault(r.service_name, []).append(r)

    summary = []
    for svc, items in buckets.items():
        breaches = [x.breach_rate_score for x in items if x.breach_rate_score is not None]
        variances = [x.processing_variance_score for x in items if x.processing_variance_score is not None]
        summary.append({
            "service_name": svc,
            "department": items[0].department,
            "offices_tracked": len(items),
            "avg_breach_score": round(sum(breaches) / len(breaches), 2) if breaches else None,
            "avg_processing_variance": round(sum(variances) / len(variances), 2) if variances else None,
            "total_sample_size": sum(x.sample_size for x in items),
        })
    summary.sort(key=lambda x: x["avg_breach_score"] or 0, reverse=True)
    return {"data_source_label": "demonstration_seed", "services": summary}


@router.get("/rti-patterns")
def get_rti_pattern_analysis(
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Oversight Officer RTI File-Status Request Pattern Analysis (aggregated, no citizen PII)."""
    rtis = db.query(RtiRequest).all()
    indicators = db.query(TransparencyIndicator).filter(TransparencyIndicator.period_label == "2026-Q4").all()
    dept_counts = Counter(r.department for r in rtis)
    status_counts = Counter(r.status for r in rtis)
    indicator_rti = [
        {
            "office_name": ind.office_name,
            "department": ind.department,
            "service_name": ind.service_name,
            "rti_pattern_score": ind.rti_pattern_score,
            "breach_rate_score": ind.breach_rate_score,
            "data_status": "Available" if ind.rti_pattern_score is not None else "Missing",
        }
        for ind in indicators
    ]
    return {
        "data_source_label": "demonstration_seed",
        "total_rti_filings": len(rtis),
        "by_department": [{"department": k, "count": v} for k, v in dept_counts.most_common()],
        "by_status": [{"status": k, "count": v} for k, v in status_counts.items()],
        "office_rti_indicators": indicator_rti,
        "privacy_notice": "Applicant names, contact details, and private RTI narratives are excluded.",
    }


@router.get("/digitization-gaps")
def get_digitization_gap_analysis(
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Oversight Officer Digitization Gap & Process Automation Priority Analysis."""
    indicators = db.query(TransparencyIndicator).filter(TransparencyIndicator.period_label == "2026-Q4").all()
    gaps = [
        {
            "office_name": ind.office_name,
            "department": ind.department,
            "district": ind.district,
            "service_name": ind.service_name,
            "digitization_gap_score": ind.digitization_gap_score,
            "processing_variance_score": ind.processing_variance_score,
            "priority": "High" if (ind.digitization_gap_score or 0) >= 50 else "Moderate" if (ind.digitization_gap_score or 0) >= 25 else "Low",
            "recommendation": "Enable end-to-end e-Sign, automated FIFO queues, and digital inspection uploads."
            if (ind.digitization_gap_score or 0) >= 35
            else "Maintain current digital integration and monitor quarterly.",
        }
        for ind in indicators
    ]
    gaps.sort(key=lambda x: x["digitization_gap_score"] or 0, reverse=True)
    return {"data_source_label": "demonstration_seed", "gaps": gaps}


@router.get("/complaint-patterns")
def get_complaint_pattern_analysis(
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Oversight Officer Complaint Pattern Analysis using ONLY anonymized/aggregate statistics."""
    grievances = db.query(Grievance).all()
    status_counts = Counter(g.status for g in grievances)
    service_counts = Counter(
        g.service.service_name if g.service else "Unclassified Service"
        for g in grievances
    )
    consented_count = sum(1 for g in grievances if g.is_anonymized_consented)

    return {
        "data_source_label": "Source: Anonymized Grievance Records",
        "total_records": len(grievances),
        "consented_anonymized_count": consented_count,
        "by_status": [{"status": k, "count": v} for k, v in status_counts.items()],
        "by_service": [{"service_name": k, "count": v} for k, v in service_counts.most_common()],
        "privacy_notice": "Citizen names, emails, private chat transcripts, and non-consented complaint bodies are excluded from oversight pattern analysis.",
    }


@router.get("/file-movement", response_model=List[FileAnalyticsRecordResponse])
def get_authorized_file_movement_analytics(
    district: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    authorized_user: User = Depends(get_file_analytics_user),
    db: Session = Depends(get_db),
):
    """Module C: Derive from raw WorkflowEvent journeys when available; otherwise return clearly labelled historical demo fixtures."""
    from app.models import ReconstructedFileJourney, WorkflowEvent
    from app.workflow.analytics_engine import run_workflow_intelligence_pipeline

    sc = (source_classification or "SYNTHETIC_DEMONSTRATION").strip().upper()
    if sc not in {"SYNTHETIC_DEMONSTRATION", "AUTHORIZED_INTERNAL_GOVERNMENT"}:
        raise HTTPException(status_code=403, detail="Unauthorized Module C source classification.")

    raw_cnt = db.query(WorkflowEvent).filter(WorkflowEvent.source_classification == sc).count()
    if raw_cnt > 0:
        jq = db.query(ReconstructedFileJourney).filter(ReconstructedFileJourney.source_classification == sc)
        if not jq.first():
            run_workflow_intelligence_pipeline(db, source_classification=sc)
            jq = db.query(ReconstructedFileJourney).filter(ReconstructedFileJourney.source_classification == sc)
        if district:
            jq = jq.filter(ReconstructedFileJourney.district.ilike(f"%{district}%"))
        j_rows = jq.order_by(ReconstructedFileJourney.total_elapsed_days.desc()).limit(100).all()
        results: List[FileAnalyticsRecordResponse] = []
        for r in j_rows:
            occs = json.loads(r.stage_occurrences_json or "[]")
            st_mapped = "DELAYED" if (r.total_elapsed_days > 15 or r.conformance_status == "POTENTIAL_DEVIATION") else "ON_TIME"
            if status and st_mapped != status.upper():
                continue
            last_st = occs[-1]["stage_id"] if occs else "UNKNOWN"
            stages = [
                {
                    "stage": o.get("stage_id"),
                    "officer_role": o.get("officer_role") or "Desk Unspecified",
                    "dwell_days": round(float(o.get("dwell_days") or 0), 2),
                    "expected_days": o.get("expected_days") if o.get("expected_days") is not None else 0,
                    "is_discretionary": bool(o.get("is_discretionary")),
                    "status": "PENDING" if o.get("is_pending") else ("REWORK" if o.get("is_rework") else "COMPLETED"),
                }
                for o in occs
            ]
            results.append(
                FileAnalyticsRecordResponse(
                    record_id=r.journey_id,
                    application_number=r.file_ref_pseudo,
                    service_name=r.service_name,
                    department=r.department,
                    district=r.district,
                    office_name=r.office_name,
                    current_stage=last_st,
                    stages=stages,
                    elapsed_days=int(round(r.total_elapsed_days or 0)),
                    sla_days=15,
                    status=st_mapped,
                    anomaly_type=r.conformance_status if r.conformance_status != "CONFORMANT" else None,
                    is_demo_data=(sc == "SYNTHETIC_DEMONSTRATION"),
                )
            )
        return results

    q = db.query(FileAnalyticsRecord)
    if district:
        q = q.filter(FileAnalyticsRecord.district.like(f"%{district}%"))
    if status:
        q = q.filter(FileAnalyticsRecord.status == status.upper())

    rows = q.order_by(FileAnalyticsRecord.elapsed_days.desc()).all()
    results = []
    for r in rows:
        try:
            stages = json.loads(r.stage_sequence_json)
        except Exception:
            stages = []
        results.append(
            FileAnalyticsRecordResponse(
                record_id=r.record_id,
                application_number=r.application_number,
                service_name=r.service_name,
                department=r.department,
                district=r.district,
                office_name=r.office_name,
                current_stage=r.current_stage,
                stages=stages,
                elapsed_days=r.elapsed_days,
                sla_days=r.sla_days,
                status=r.status,
                anomaly_type=r.anomaly_type,
                is_demo_data=bool(r.is_demo_data),
            )
        )
    return results


@router.get("/bottlenecks")
def get_file_bottlenecks(
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    authorized_user: User = Depends(get_file_analytics_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Module C Bottleneck Detection derived from raw WorkflowEvents when present, with historical fallback."""
    from app.models import WorkflowEvent, WorkflowRecommendation
    from app.routers.workflow import _load_or_compute_journeys
    from app.workflow.analytics_engine import (
        build_workflow_heatmaps,
        compute_comparable_stage_baselines,
        detect_stage_bottlenecks_and_anomalies,
    )

    sc = (source_classification or "SYNTHETIC_DEMONSTRATION").strip().upper()
    if sc not in {"SYNTHETIC_DEMONSTRATION", "AUTHORIZED_INTERNAL_GOVERNMENT"}:
        raise HTTPException(status_code=403, detail="Unauthorized Module C source classification.")

    raw_cnt = db.query(WorkflowEvent).filter(WorkflowEvent.source_classification == sc).count()
    if raw_cnt > 0:
        journeys = _load_or_compute_journeys(db, source_classification=sc)
        baselines = compute_comparable_stage_baselines(journeys)
        bn_res = detect_stage_bottlenecks_and_anomalies(journeys, baselines)
        heatmaps = build_workflow_heatmaps(journeys)
        stage_heatmap = []
        for cell in heatmaps.get("service_x_stage", []):
            if cell["is_suppressed"]:
                continue
            stage_heatmap.append({
                "stage": f"{cell['service_name'] if 'service_name' in cell else cell['dimension']} · {cell['stage_id']}",
                "occurrences": cell["sample_size"],
                "median_dwell_days": cell["median_dwell_days"],
                "max_dwell_days": cell["p90_dwell_days"] or cell["median_dwell_days"],
                "expected_days": 0,
                "deviation_days": cell["p90_dwell_days"] or cell["median_dwell_days"],
                "is_discretionary": False,
            })
        stage_heatmap.sort(key=lambda x: x["deviation_days"] or 0, reverse=True)
        recs = [
            r.finding_summary
            for r in db.query(WorkflowRecommendation).filter(WorkflowRecommendation.source_classification == sc).limit(6).all()
        ]
        bottlenecks_formatted = [
            {
                "application_number": o["file_ref_pseudo"],
                "service_name": o["service_name"],
                "office_name": o["office_name"],
                "district": "Karnataka",
                "anomaly_type": "P90_STAGE_OUTLIER" if o["p90_outlier"] else "IQR_STAGE_OUTLIER",
                "elapsed_days": o["dwell_days"],
                "sla_days": o["expected_days"] or o["baseline_median"] or 0,
                "flagged_stages": [{
                    "stage": o["stage_id"],
                    "dwell_days": o["dwell_days"],
                    "expected_days": o["expected_days"] or 0,
                    "status": "HOLD" if o["is_hold"] else ("REWORK" if o["is_rework"] else "BOTTLENECK"),
                }],
                "is_demo_data": (sc == "SYNTHETIC_DEMONSTRATION"),
            }
            for o in bn_res.get("individual_stage_outliers", [])[:25]
        ]
        return {
            "data_source_label": f"raw_workflow_events_{sc.lower()}",
            "count": len(bn_res.get("stage_bottlenecks", [])) + len(bn_res.get("office_bottlenecks", [])),
            "bottlenecks": bottlenecks_formatted,
            "stage_bottlenecks": bn_res.get("stage_bottlenecks", []),
            "office_bottlenecks": bn_res.get("office_bottlenecks", []),
            "stage_heatmap": stage_heatmap[:24],
            "process_recommendations": recs or [
                "Prioritize FIFO queue allocation for verification stages exceeding comparable peer medians.",
            ],
        }

    rows = db.query(FileAnalyticsRecord).all()
    bottlenecks = []
    stage_dwell_buckets: Dict[str, List[int]] = {}
    stage_expected_buckets: Dict[str, int] = {}
    stage_discretionary_flags: Dict[str, bool] = {}

    for r in rows:
        try:
            stages = json.loads(r.stage_sequence_json)
        except Exception:
            stages = []
        for s in stages:
            st_name = s.get("stage", "UNKNOWN")
            stage_dwell_buckets.setdefault(st_name, []).append(int(s.get("dwell_days", 0)))
            stage_expected_buckets[st_name] = int(s.get("expected_days", 0))
            if s.get("is_discretionary"):
                stage_discretionary_flags[st_name] = True

        slow_stages = [
            s for s in stages
            if s.get("dwell_days", 0) > s.get("expected_days", 0)
            or s.get("status") in ("BOTTLENECK", "HOLD", "SKIPPED", "REORDERED")
        ]
        if slow_stages or r.anomaly_type:
            bottlenecks.append({
                "application_number": r.application_number,
                "service_name": r.service_name,
                "office_name": r.office_name,
                "district": r.district,
                "anomaly_type": r.anomaly_type,
                "elapsed_days": r.elapsed_days,
                "sla_days": r.sla_days,
                "flagged_stages": slow_stages,
                "is_demo_data": bool(r.is_demo_data),
            })

    heatmap = []
    for st_name, dwells in stage_dwell_buckets.items():
        sorted_d = sorted(dwells)
        mid = len(sorted_d) // 2
        median_d = sorted_d[mid] if len(sorted_d) % 2 == 1 else round((sorted_d[mid - 1] + sorted_d[mid]) / 2.0, 1)
        exp_d = stage_expected_buckets.get(st_name, 0)
        heatmap.append({
            "stage": st_name,
            "occurrences": len(dwells),
            "median_dwell_days": median_d,
            "max_dwell_days": max(sorted_d),
            "expected_days": exp_d,
            "deviation_days": round(max(sorted_d) - exp_d, 1),
            "is_discretionary": stage_discretionary_flags.get(st_name, False),
        })
    heatmap.sort(key=lambda x: x["deviation_days"], reverse=True)

    return {
        "data_source_label": "legacy_historical_demonstration_fixture",
        "count": len(bottlenecks),
        "bottlenecks": bottlenecks,
        "stage_heatmap": heatmap,
        "process_recommendations": [
            "Implement First-In-First-Out (FIFO) automated queue allocation across verification desks.",
            "Replace discretionary field holds with time-bound digital escalation alerts.",
            "Adopt faceless supervisor allocation for routine Revenue & BBMP certificates.",
        ],
    }


@router.post("/query", response_model=NLQueryResponse)
def execute_natural_language_query(
    req: NLQueryRequest,
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
):
    """Oversight Officer Natural Language Analytics Query."""
    has_file_clearance = bool(officer.file_analytics_authorized)
    file_rows = db.query(FileAnalyticsRecord).all() if has_file_clearance else []

    if file_rows:
        records_list = [
            {
                "id": r.record_id,
                "service_name_en": r.service_name,
                "application_number": r.application_number,
                "stage": r.current_stage,
                "status": r.status,
                "start_date": r.created_at.isoformat() if r.created_at else None,
                "end_date": None,
                "district": r.district,
                "office_name": r.office_name,
                "elapsed_days": r.elapsed_days,
                "sla_days": r.sla_days,
                "anomaly_type": r.anomaly_type,
            }
            for r in file_rows
        ]
        source_label = "authorized_demonstration_dataset"
    else:
        records = db.query(TransparencyIndex).all()
        records_list = [
            {
                "id": r.index_id,
                "service_name_en": r.service_name,
                "application_number": f"KA-OFFICE-{r.index_id:04d}",
                "stage": "AGGREGATE_INDEX",
                "status": "DELAYED" if r.breach_rate > 20.0 else "ON_TIME",
                "start_date": "2026-06-01T00:00:00",
                "end_date": None,
                "district": r.office_name,
                "office_name": r.office_name,
                "elapsed_days": int(r.breach_rate * 1.5),
            }
            for r in records
        ]
        source_label = "sample_demonstration_data"

    ai_response = janadrishti_ai.process_nl_query(req.query, records_list)

    return NLQueryResponse(
        answer_en=ai_response.get("answer_en", "Could not analyze query."),
        answer_kn=ai_response.get("answer_kn", "ಪ್ರಶ್ನೆಯನ್ನು ವಿಶ್ಲೇಷಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ."),
        results=ai_response.get("results", []),
        data_source_label="Source: Authorized Demonstration Dataset" if source_label == "authorized_demonstration_dataset" else "Source: Demonstration Dataset",
    )
