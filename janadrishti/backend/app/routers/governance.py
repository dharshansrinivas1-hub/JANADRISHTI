"""Phase 8 Integrated GenAI Governance Intelligence & Cross-Module Analytics Router."""
from __future__ import annotations

import json
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.utils import get_admin_or_oversight_user, get_admin_user, get_current_user, get_oversight_user
from app.database import get_db
from app.governance.assessment import (
    compare_before_after_periods,
    compute_cross_module_correlations,
    create_intervention,
    get_admin_system_monitoring,
    get_or_compute_integrated_assessment,
    invalidate_cross_module_cache,
    list_interventions,
    update_intervention_status,
)
from app.governance.assistant_orchestrator import list_analytical_tools
from app.governance.authorization import resolve_authorization_context
from app.models import AuditLog, GovernanceReportRecord, User
from app.security import enforce_rate_limit
from app.services.document_exporter import export_document_docx, export_document_pdf

router = APIRouter(prefix="/governance", tags=["Integrated Governance Intelligence"])


class InterventionCreateRequest(BaseModel):
    recommendation_ref: Optional[str] = None
    associated_findings: str = Field(..., min_length=3, max_length=1500)
    proposed_intervention: str = Field(..., min_length=5, max_length=2000)
    affected_office: Optional[str] = None
    affected_service: Optional[str] = None
    responsible_role: Optional[str] = "District Nodal Officer"
    target_review_date: Optional[str] = None
    baseline_period: Optional[str] = "2026-Q3"
    review_notes: Optional[str] = None
    source_classification: Optional[str] = "SYNTHETIC_DEMONSTRATION"


class InterventionUpdateRequest(BaseModel):
    review_status: str = Field(..., min_length=3, max_length=40)
    review_notes: Optional[str] = None
    followup_period: Optional[str] = None


class ReportExportRequest(BaseModel):
    title: Optional[str] = "Janadrishti Integrated Governance Intelligence Report"
    report_type: str = Field("EXECUTIVE_TECHNICAL", pattern="^(EXECUTIVE_TECHNICAL|OFFICE_SERVICE_PROFILE|INTERVENTION_REVIEW)$")
    format: str = Field("pdf", pattern="^(pdf|docx)$")
    office: Optional[str] = None
    service: Optional[str] = None
    department: Optional[str] = None
    period: Optional[str] = "2026-Q4"
    baseline_period: Optional[str] = "2026-Q3"
    followup_period: Optional[str] = "2026-Q4"
    source_classification: Optional[str] = "SYNTHETIC_DEMONSTRATION"
    language: str = "English"


def _log_audit(db: Session, user_id: int, action: str) -> None:
    db.add(AuditLog(user_id=user_id, action=action[:250]))
    db.commit()


@router.get("/assessment", dependencies=[Depends(enforce_rate_limit)])
def get_integrated_assessment(
    office: Optional[str] = Query(None),
    service: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    period: Optional[str] = Query("2026-Q4"),
    source_classification: Optional[str] = Query(None),
    force_recompute: bool = Query(False),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
):
    """Unified Module A + Module B + Module C assessment with strict authorization & compatibility checks."""
    ctx = resolve_authorization_context(officer, source_classification)
    try:
        return get_or_compute_integrated_assessment(
            db,
            ctx=ctx,
            office=office,
            service=service,
            department=department,
            period=period,
            source_classification=source_classification,
            force_recompute=force_recompute,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.get("/office-service-profile", dependencies=[Depends(enforce_rate_limit)])
def get_office_service_profile(
    office: Optional[str] = Query(None),
    service: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    period: Optional[str] = Query("2026-Q4"),
    source_classification: Optional[str] = Query("SYNTHETIC_DEMONSTRATION"),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
):
    """Unified Office-Service Intelligence Profile integrating Index indicators, ML patterns, and Module C stages."""
    ctx = resolve_authorization_context(officer, source_classification)
    try:
        asm = get_or_compute_integrated_assessment(
            db,
            ctx=ctx,
            office=office,
            service=service,
            department=department,
            period=period,
            source_classification=source_classification,
        )
        comp = compare_before_after_periods(
            db,
            ctx=ctx,
            baseline_period="2026-Q3" if period != "2026-Q3" else "2026-Q2",
            followup_period=period or "2026-Q4",
            office=office,
            service=service,
            department=department,
            source_classification=source_classification,
        )
        return {
            "profile_scope": {
                "office": office or "All Covered Offices",
                "service": service or "All Covered Services",
                "department": department,
                "period": period,
                "source_classification": asm["dimensions"]["source_classification"],
            },
            "assessment": asm,
            "period_comparison": comp,
        }
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.get("/correlations", dependencies=[Depends(enforce_rate_limit)])
def get_correlations(
    department: Optional[str] = Query(None),
    period: str = Query("2026-Q4"),
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
):
    ctx = resolve_authorization_context(officer, source_classification)
    return compute_cross_module_correlations(
        db,
        ctx=ctx,
        source_classification=source_classification,
        period=period,
        department=department,
    )


@router.get("/compare", dependencies=[Depends(enforce_rate_limit)])
def compare_periods_endpoint(
    baseline_period: str = Query("2026-Q3"),
    followup_period: str = Query("2026-Q4"),
    office: Optional[str] = Query(None),
    service: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    source_classification: Optional[str] = Query("SYNTHETIC_DEMONSTRATION"),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
):
    ctx = resolve_authorization_context(officer, source_classification)
    return compare_before_after_periods(
        db,
        ctx=ctx,
        baseline_period=baseline_period,
        followup_period=followup_period,
        office=office,
        service=service,
        department=department,
        source_classification=source_classification,
    )


@router.get("/tools", dependencies=[Depends(enforce_rate_limit)])
def list_tools_endpoint(
    current_user: User = Depends(get_current_user),
):
    ctx = resolve_authorization_context(current_user)
    return {"authorization_tier": ctx.tier, "tools": list_analytical_tools(ctx)}


@router.get("/interventions", dependencies=[Depends(enforce_rate_limit)])
def get_interventions_endpoint(
    source_classification: Optional[str] = Query(None),
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
):
    return {"interventions": list_interventions(db, source_classification=source_classification)}


@router.post("/interventions", dependencies=[Depends(enforce_rate_limit)])
def create_intervention_endpoint(
    payload: InterventionCreateRequest,
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
):
    ctx = resolve_authorization_context(officer, payload.source_classification)
    try:
        res = create_intervention(db, ctx=ctx, payload=payload.model_dump())
        _log_audit(db, officer.id, f"GOV_INTERVENTION_CREATED:{res['intervention_code']}")
        return res
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.patch("/interventions/{intervention_id}", dependencies=[Depends(enforce_rate_limit)])
def update_intervention_endpoint(
    intervention_id: int,
    payload: InterventionUpdateRequest,
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
):
    ctx = resolve_authorization_context(officer)
    try:
        res = update_intervention_status(
            db,
            ctx=ctx,
            intervention_id=intervention_id,
            new_status=payload.review_status,
            review_notes=payload.review_notes,
            followup_period=payload.followup_period,
        )
        _log_audit(db, officer.id, f"GOV_INTERVENTION_UPDATED:{res['intervention_code']}->{res['review_status']}")
        return res
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/reports/export", dependencies=[Depends(enforce_rate_limit)])
def export_governance_report(
    req: ReportExportRequest,
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
):
    """Export evidence-backed executive & technical Governance Intelligence report in PDF or DOCX."""
    ctx = resolve_authorization_context(officer, req.source_classification)
    asm = get_or_compute_integrated_assessment(
        db,
        ctx=ctx,
        office=req.office,
        service=req.service,
        department=req.department,
        period=req.period,
        source_classification=req.source_classification,
    )
    comp = compare_before_after_periods(
        db,
        ctx=ctx,
        baseline_period=req.baseline_period or "2026-Q3",
        followup_period=req.followup_period or (req.period or "2026-Q4"),
        office=req.office,
        service=req.service,
        department=req.department,
        source_classification=req.source_classification,
    )
    interventions = list_interventions(db, source_classification=asm["dimensions"]["source_classification"])

    lines = [
        req.title or "Janadrishti Integrated Governance Intelligence Report",
        "=" * 64,
        f"Report Type: {req.report_type}",
        f"Reporting Period: {asm['dimensions']['period_label']} | Source Scope: {asm['dimensions']['source_classification']}",
        f"Office Filter: {asm['dimensions']['office'] or 'All Covered Offices'} | Service Filter: {asm['dimensions']['service'] or 'All Covered Services'}",
        f"Authorization Scope: {ctx.tier} | Assessment Ref: {asm['assessment_uuid']}",
        f"Evidence Coverage: {asm['coverage']['evidence_coverage_pct']}% | Available Modules: {', '.join(asm['coverage']['available_modules'])}",
        f"Disclaimer: {asm['source_disclaimer']}",
        "",
        "1. STANDARDIZED CROSS-MODULE EVIDENCE SNAPSHOT",
        "-" * 48,
    ]
    for ev in asm["evidence_objects"][:15]:
        lines.append(
            f"- [{ev['evidence_id']}] {ev['originating_module']} | {ev['metric_type']}: {ev['value']} {ev['unit']} "
            f"(n={ev['sample_size']}, source={ev['source_reference']})"
        )

    lines.extend(["", "2. CROSS-MODULE FINDINGS", "-" * 48])
    for f in asm.get("findings") or []:
        lines.append(f"- {f['title']} [{f['relationship_type']}]: {f['summary']}")
        lines.append(f"  Caveat: {f['confidence_note']}")

    lines.extend(["", "3. PRIORITIZED OVERSIGHT REVIEW ACTIONS", "-" * 48])
    for rec in asm.get("prioritized_recommendations") or []:
        lines.append(
            f"- [{rec['recommendation_ref']}] Priority #{rec['priority_rank']} ({rec['priority_band']}) "
            f"{rec['affected_office']} / {rec['affected_service']}: {rec['suggested_action']}"
        )

    if comp.get("status") == "COMPLETED":
        lines.extend([
            "",
            f"4. BEFORE/AFTER COMPARISON ({comp['baseline_period']} vs {comp['followup_period']})",
            "-" * 48,
        ])
        for k, d in (comp.get("deltas") or {}).items():
            lines.append(f"- {k}: baseline={d['baseline']} | followup={d['followup']} | delta={d['delta']} ({d['direction']})")
        lines.append(f"Confounder & Causality Caveat: {comp['causality_caveat']}")

    if interventions:
        lines.extend(["", "5. REGISTERED GOVERNANCE INTERVENTIONS", "-" * 48])
        for iv in interventions[:8]:
            lines.append(
                f"- {iv['intervention_code']} [{iv['review_status']}]: {iv['proposed_intervention']} "
                f"(Owner: {iv['responsible_role']})"
            )

    if asm["coverage"].get("warnings"):
        lines.extend(["", "6. DATA QUALITY & COVERAGE LIMITATIONS", "-" * 48])
        for w in asm["coverage"]["warnings"]:
            lines.append(f"- {w}")

    body_text = "\n".join(lines)
    report_uuid = f"RPT-{uuid.uuid4().hex[:10].upper()}"
    db.add(GovernanceReportRecord(
        report_uuid=report_uuid,
        report_type=req.report_type,
        title=req.title or "Janadrishti Governance Report",
        period_label=asm["dimensions"]["period_label"],
        filters_json=json.dumps(asm["dimensions"]),
        source_classification=asm["dimensions"]["source_classification"],
        file_format=req.format.upper(),
        authorization_scope=ctx.tier,
        generated_by=officer.id,
    ))
    db.commit()
    _log_audit(db, officer.id, f"GOV_REPORT_EXPORTED:{report_uuid}:{req.format.upper()}")

    if req.format == "docx":
        raw_bytes = export_document_docx(req.title or "Governance Intelligence Report", body_text, req.language)
        return Response(
            content=raw_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="janadrishti_governance_{report_uuid}.docx"'},
        )

    raw_bytes = export_document_pdf(req.title or "Governance Intelligence Report", body_text, req.language)
    return Response(
        content=raw_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="janadrishti_governance_{report_uuid}.pdf"'},
    )


@router.post("/cache/invalidate", dependencies=[Depends(enforce_rate_limit)])
def invalidate_cache_endpoint(
    reason: str = Query("Manual oversight/admin refresh"),
    actor: User = Depends(get_admin_or_oversight_user),
    db: Session = Depends(get_db),
):
    count = invalidate_cross_module_cache(db, reason=reason, actor_id=actor.id)
    _log_audit(db, actor.id, f"GOV_CACHE_INVALIDATED:{count}")
    return {"invalidated_assessments": count, "reason": reason}


@router.get("/admin-monitoring", dependencies=[Depends(enforce_rate_limit)])
def admin_system_monitoring_endpoint(
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    """System monitoring for Admin Portal — job runs, dataset freshness, reports; zero Module C internal steps."""
    return get_admin_system_monitoring(db)


@router.get("/citizen-public-summary", dependencies=[Depends(enforce_rate_limit)])
def citizen_public_transparency_summary(
    office: Optional[str] = Query(None),
    service: Optional[str] = Query(None),
    period: Optional[str] = Query("2026-Q4"),
    source_classification: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Verified public aggregate Transparency summary for Citizen Portal (blocks Module C & unconsented data)."""
    if source_classification and source_classification.strip().upper() in {
        "AUTHORIZED_INTERNAL_GOVERNMENT",
        "CONSENTED_CITIZEN_DATA",
    }:
        raise HTTPException(status_code=403, detail="Citizen Portal public summary cannot access internal or confidential datasets.")

    # Force lowest-privilege public citizen context even if tested by citizen user
    ctx = resolve_authorization_context(current_user)
    if ctx.role == "citizen":
        asm = get_or_compute_integrated_assessment(
            db,
            ctx=ctx,
            office=office,
            service=service,
            period=period,
            source_classification="VERIFIED_PUBLIC_GOVERNMENT",
        )
        return {
            "scope": "PUBLIC_VERIFIED_TRANSPARENCY_SUMMARY",
            "dimensions": asm["dimensions"],
            "evidence_objects": asm["evidence_objects"],
            "public_rankings": (asm["module_summaries"]["module_b"] or {}).get("office_rankings", []),
            "privacy_notice": "Only verified public service aggregates are shown; internal file movements, desk logs, private grievances, and small cohorts (<5) are excluded.",
        }

    # If Oversight/Admin previews public view, strictly apply PUBLIC_CITIZEN filter anyway
    pub_ctx = resolve_authorization_context(None)
    asm = get_or_compute_integrated_assessment(
        db,
        ctx=pub_ctx,
        office=office,
        service=service,
        period=period,
        source_classification="VERIFIED_PUBLIC_GOVERNMENT",
    )
    return {
        "scope": "PUBLIC_VERIFIED_TRANSPARENCY_SUMMARY",
        "dimensions": asm["dimensions"],
        "evidence_objects": asm["evidence_objects"],
        "public_rankings": (asm["module_summaries"]["module_b"] or {}).get("office_rankings", []),
        "privacy_notice": "Only verified public service aggregates are shown; internal file movements, desk logs, private grievances, and small cohorts (<5) are excluded.",
    }
