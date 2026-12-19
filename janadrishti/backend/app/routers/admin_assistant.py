"""Governance Analytics Assistant for Authorized Oversight Officers (privacy-safe & 25-language localized)."""

from collections import Counter
import json
import logging
from typing import Dict, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.ai.prompts import CORE_SYSTEM_INSTRUCTION
from app.auth.utils import get_oversight_user
from app.database import get_db
from app.models import AuditLog, FileAnalyticsRecord, Grievance, User
from app.governance.assistant_orchestrator import clear_session_filters, execute_integrated_assistant_query
from app.schemas import AdminAssistantRequest, AdminAssistantResponse
from app.security import enforce_rate_limit, sanitize_ai_output, sanitize_untrusted_text
from app.services.transparency_engine import (
    build_transparency_diagnostics,
    compute_transparency_index_report,
    get_historical_comparison,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/oversight/assistant", tags=["Governance Analytics Assistant"])

UI_LANGUAGE_NAMES: Dict[str, str] = {
    "kn": "Kannada",
    "en": "English",
    "ta": "Tamil",
    "te": "Telugu",
    "hi": "Hindi",
    "ur": "Urdu",
    "ml": "Malayalam",
    "mr": "Marathi",
    "bn": "Bengali",
    "gu": "Gujarati",
    "pa": "Punjabi",
    "or": "Odia",
    "as": "Assamese",
    "kok": "Konkani",
    "tcy": "Tulu (Kannada script)",
    "kfa": "Kodava (Kannada script)",
    "ne": "Nepali",
    "sa": "Sanskrit",
    "sd": "Sindhi (Devanagari script)",
    "ks": "Kashmiri (Perso-Arabic script)",
    "mai": "Maithili",
    "doi": "Dogri",
    "brx": "Bodo",
    "sat": "Santali (Ol Chiki script)",
    "mni": "Manipuri (Meitei Mayek script)",
}

STATUS_LABELS_EN: Dict[str, str] = {
    "DRAFT": "Draft",
    "SUBMITTED": "Submitted",
    "ACKNOWLEDGED": "Acknowledged",
    "UNDER REVIEW": "Under Review",
    "RESPONSE RECEIVED": "Response Received",
    "RESOLVED": "Resolved",
    "ESCALATED": "Escalated",
    "CLOSED": "Closed",
    "PENDING": "Pending",
    "DELAYED": "Delayed",
}

STATUS_LABELS_KN: Dict[str, str] = {
    "DRAFT": "ಕರಡು (Draft)",
    "SUBMITTED": "ಸಲ್ಲಿಸಲಾಗಿದೆ (Submitted)",
    "ACKNOWLEDGED": "ಸ್ವೀಕೃತ (Acknowledged)",
    "UNDER REVIEW": "ಪರಿಶೀಲನೆಯಲ್ಲಿ (Under Review)",
    "RESPONSE RECEIVED": "ಪ್ರತಿಕ್ರಿಯೆ ಲಭ್ಯ (Response Received)",
    "RESOLVED": "ಪರಿಹರಿಸಲಾಗಿದೆ (Resolved)",
    "ESCALATED": "ಮೇಲ್ಮನವಿ (Escalated)",
    "CLOSED": "ಮುಕ್ತಾಯ (Closed)",
    "PENDING": "ಬಾಕಿ ಇದೆ (Pending)",
    "DELAYED": "ವಿಳಂಬವಾಗಿದೆ (Delayed)",
}

MIN_PUBLIC_CELL_SIZE = 5
MIN_SUBGROUP_CELL_SIZE = 3


def _human_status(raw_status: str, lang: str = "en") -> str:
    key = (raw_status or "PENDING").strip().upper()
    if lang == "kn":
        return STATUS_LABELS_KN.get(key, raw_status.title())
    return STATUS_LABELS_EN.get(key, raw_status.title())


def _localize_response(resp: AdminAssistantResponse, lang_code: str) -> AdminAssistantResponse:
    """Translate analytical summaries and labels dynamically across all 25 supported languages."""
    code = (lang_code or "en").strip().lower()
    if code == "en":
        return resp
    if code not in UI_LANGUAGE_NAMES:
        return resp
    target_name = UI_LANGUAGE_NAMES[code]

    # Native Kannada is already handled cleanly for Complaint Pattern Analysis; translate remaining types cleanly when live
    janadrishti_ai.refresh_if_env_updated()
    if not janadrishti_ai.has_api:
        return resp

    try:
        payload = {
            "title": resp.title,
            "answer": resp.answer,
            "analysis_type": resp.analysis_type,
            "data_source_label": resp.data_source_label,
            "limitations": resp.limitations,
            "recommendations": resp.recommendations,
        }
        prompt = (
            f"Translate the following governance analytics response cleanly into natural {target_name}.\n"
            f"Strict Rules:\n"
            f"- Preserve every single numeric figure, percentage, threshold (< 5, < 3), and Markdown formatting accurately.\n"
            f"- Never add or infer any SQL queries, internal table names, API keys, credentials, or individual names.\n"
            f"- Return ONLY valid JSON with keys: title, answer, analysis_type, data_source_label, limitations, recommendations.\n\n"
            f"Input JSON:\n{json.dumps(payload, ensure_ascii=False)}"
        )
        ai_res = janadrishti_ai.generate_text(
            prompt=prompt,
            system_instruction=CORE_SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            temperature=0.1,
        )
        parsed = json.loads(janadrishti_ai.clean_json_string(ai_res.get("text", "")))
        if isinstance(parsed, dict) and parsed.get("answer"):
            resp.title = sanitize_ai_output(str(parsed.get("title") or resp.title))
            resp.answer = sanitize_ai_output(str(parsed["answer"]))
            resp.analysis_type = sanitize_ai_output(str(parsed.get("analysis_type") or resp.analysis_type))
            resp.data_source_label = sanitize_ai_output(str(parsed.get("data_source_label") or resp.data_source_label))
            if parsed.get("limitations") is not None:
                resp.limitations = sanitize_ai_output(str(parsed["limitations"]))
            if isinstance(parsed.get("recommendations"), list):
                resp.recommendations = [sanitize_ai_output(str(r)) for r in parsed["recommendations"] if r]
    except Exception as exc:
        logger.warning(f"Analytics localization to '{code}' fell back cleanly: {type(exc).__name__}")
    return resp


@router.post("/query", response_model=AdminAssistantResponse, dependencies=[Depends(enforce_rate_limit)])
def query_governance_analytics_assistant(
    req: AdminAssistantRequest,
    officer: User = Depends(get_oversight_user),
    db: Session = Depends(get_db),
):
    """
    Governance Analytics Assistant (Oversight Officer Portal ONLY).
    Enforces privacy thresholds (small-sample suppression), 25-language localization,
    and excludes SQL, internal schema identifiers, tool names, and citizen PII.
    """
    q = sanitize_untrusted_text(req.query, 1500)
    q_lower = q.lower()
    lang = (req.language or "en").strip().lower()
    if lang not in UI_LANGUAGE_NAMES:
        lang = "en"
    has_file_clearance = bool(officer.file_analytics_authorized)

    db.add(AuditLog(user_id=officer.id, action="OVERSIGHT_ANALYTICS_ASSISTANT_QUERY"))
    db.commit()

    suggested = [
        "Which services have the highest deadline-breach rates?",
        "Explain the transparency-risk score",
        "Analyze anonymized complaint patterns",
        "Which processing stages have the longest dwell times?",
        "Recommend process improvements based on available evidence",
    ]

    # 0. Security & Disclosure Guard
    if any(
        tok in q_lower
        for tok in (
            "sql",
            "database cred",
            "db cred",
            "connection string",
            "system prompt",
            "hidden prompt",
            "source code",
            "backend code",
            "admin password",
            "user password",
            "api key",
            "secret key",
            ".env",
            "another citizen",
            "private complaint",
            "show schema",
            "table name",
        )
    ):
        return _localize_response(
            AdminAssistantResponse(
                title="Security & Privacy Boundary",
                answer=(
                    "### Governance Analytics Scope & Privacy Protection\n\n"
                    "For application security and citizen privacy protection, the **Governance Analytics Assistant** "
                    "cannot disclose internal database queries, credentials, system instructions, source code, "
                    "or individual citizen records.\n\n"
                    "I can assist you with authorized aggregate transparency metrics, anonymized complaint pattern summaries, "
                    "office performance diagnostics, and approved workflow bottleneck insights."
                ),
                analysis_type="Privacy & Security Notice",
                data_source_label="Privacy-Protected Analytics",
                suggested_queries=suggested,
            ),
            lang,
        )

    if any(w in q_lower for w in ("draft complaint", "generate rti", "write rti", "form 1 appeal", "apply for income certificate")):
        return _localize_response(
            AdminAssistantResponse(
                title="Role Scope Restriction",
                answer=(
                    "**Role Scope Notice:** The **Governance Analytics Assistant** supports oversight diagnostics, "
                    "Transparency-Risk explanations, complaint pattern aggregation, and bottleneck review. "
                    "Citizen complaint and RTI drafting tools belong exclusively in the Citizen Portal."
                ),
                analysis_type="Role Scope Notice",
                data_source_label="Authorized Oversight Portal",
                suggested_queries=suggested,
            ),
            lang,
        )

    # 0b. Phase 8 Integrated Cross-Module Query Orchestrator (cross-module, multi-turn session, correlation, before/after comparison)
    wants_phase8 = (
        bool(req.session_id)
        or req.reset_filters
        or bool(req.filters)
        or any(
            kw in q_lower
            for kw in (
                "cross-module",
                "cross module",
                "correlat",
                "before/after",
                "before and after",
                "compare 20",
                "why does",
                "why has",
                "which stage bottleneck",
                "integrated",
                "sakala rule",
                "mandate",
                "what if we improve",
            )
        )
    )
    if wants_phase8:
        def _translate_plain(raw_text: str, target_lang: str) -> str:
            dummy = AdminAssistantResponse(answer=raw_text, title="Integrated Analysis", analysis_type="Integrated Analysis", data_source_label="Cross-Module")
            return _localize_response(dummy, target_lang).answer

        p8 = execute_integrated_assistant_query(
            db,
            user=officer,
            query=req.query,
            language=lang,
            session_id=req.session_id,
            reset_filters=req.reset_filters,
            explicit_filters=req.filters,
            translate_fn=_translate_plain,
        )
        if p8.get("handled"):
            stats_list = [{"label": k, "value": v} for k, v in (p8.get("statistics") or {}).items()]
            ev_records = [
                {
                    "Evidence ID": ev["evidence_id"],
                    "Module": ev["originating_module"],
                    "Metric": ev["metric_type"],
                    "Value": f"{ev['value']} {ev['unit']}",
                    "Sample Size": ev["sample_size"],
                }
                for ev in (p8.get("evidence_objects") or [])[:10]
            ]
            recs_text = [r.get("suggested_action", "") for r in (p8.get("recommendations") or []) if r.get("suggested_action")]
            return AdminAssistantResponse(
                title="Integrated Cross-Module Governance Analysis",
                answer=p8["answer"],
                analysis_type=p8["intent"],
                data_source_label=f"Evidence Coverage: {(p8.get('evidence_coverage') or {}).get('evidence_coverage_pct', 0)}%",
                record_count=len(ev_records),
                statistics=stats_list,
                records=ev_records,
                limitations=p8.get("limitations"),
                recommendations=recs_text,
                metrics_summary=p8.get("evidence_coverage"),
                suggested_queries=p8.get("suggested_queries") or suggested,
                access_notice=p8.get("access_notice"),
                session_id=p8.get("session_id"),
                active_filters=p8.get("active_filters"),
                evidence_objects=p8.get("evidence_objects") or [],
                evidence_coverage=p8.get("evidence_coverage"),
                rag_citations=p8.get("rag_citations") or [],
                query_plan_summary=p8.get("query_plan_summary"),
                validation_status=p8.get("validation_status"),
                prioritized_recommendations=p8.get("recommendations") or [],
            )

    # 1. File-movement / Dwell times / Bottlenecks / Conformance / FIFO (Module C)
    if any(
        w in q_lower
        for w in (
            "dwell", "stage", "bottleneck", "file movement", "file-movement",
            "skipped", "reordered", "discretionary", "fifo", "rework",
            "process graph", "expected vs observed", "journey", "pending queue",
            "missing mandatory",
        )
    ):
        if not has_file_clearance:
            return _localize_response(
                AdminAssistantResponse(
                    title="Authorized Access Required",
                    answer=(
                        "**Authorized Clearance Required:** Detailed workflow dwell times, conformance findings, "
                        "and step-level bottleneck analytics are restricted to explicitly authorized oversight officers."
                    ),
                    analysis_type="File-Movement & Bottleneck Analysis",
                    data_source_label="Restricted Oversight Dataset",
                    access_notice="Explicit workflow analytics authorization is required to view these records.",
                    suggested_queries=suggested,
                ),
                lang,
            )

        from app.models import ReconstructedFileJourney, WorkflowEvent, WorkflowRecommendation
        from app.routers.workflow import _load_or_compute_journeys
        from app.workflow.analytics_engine import (
            compute_comparable_stage_baselines,
            detect_stage_bottlenecks_and_anomalies,
        )
        from app.workflow.reconstruction import analyze_fifo_queues

        has_ver_ev = db.query(WorkflowEvent).filter(WorkflowEvent.source_classification == "AUTHORIZED_INTERNAL_GOVERNMENT").count() > 0
        wf_scope = "AUTHORIZED_INTERNAL_GOVERNMENT" if has_ver_ev else "SYNTHETIC_DEMONSTRATION"
        raw_ev_cnt = db.query(WorkflowEvent).filter(WorkflowEvent.source_classification == wf_scope).count()

        if raw_ev_cnt > 0:
            journeys = _load_or_compute_journeys(db, source_classification=wf_scope)
            baselines = compute_comparable_stage_baselines(journeys)
            bn = detect_stage_bottlenecks_and_anomalies(journeys, baselines)
            fifo_res = analyze_fifo_queues(journeys)
            recs = db.query(WorkflowRecommendation).filter(WorkflowRecommendation.source_classification == wf_scope).limit(4).all()

            stage_bn = bn.get("stage_bottlenecks", [])
            rework_j = [j for j in journeys if j["rework_count"] > 0]
            missing_j = [
                j for j in journeys
                if (j.get("conformance_findings") or {}).get("missing_mandatory_stages")
            ]
            pend_j = sorted([j for j in journeys if j["completion_status"] == "PENDING_IN_STAGE"], key=lambda x: x["total_elapsed_days"], reverse=True)

            if "fifo" in q_lower:
                summary_rows = fifo_res.get("findings", [])[:8]
                ans_md = (
                    f"### Queue Order & FIFO Analysis ({wf_scope})\n\n"
                    f"Analyzed **{fifo_res.get('queues_analyzed', 0)}** comparable stage queues (NORMAL priority, excluding citizen-dependent holds), "
                    f"detecting **{fifo_res.get('potential_fifo_deviations', 0)}** potential FIFO start-order deviations.\n\n"
                    f"**Limitation:** {fifo_res.get('limitation')}"
                )
            elif any(w in q_lower for w in ("skipped", "missing mandatory", "reordered", "conformance", "expected vs observed")):
                summary_rows = [
                    {
                        "File Ref": j["file_ref_pseudo"],
                        "Workflow": f"{j['workflow_code']} ({j['workflow_version']})",
                        "Conformance": j["conformance_status"],
                        "Expected": " -> ".join((j["conformance_findings"] or {}).get("expected_mandatory_stages", [])),
                        "Observed": " -> ".join((j["conformance_findings"] or {}).get("observed_stages", [])),
                    }
                    for j in journeys if j["conformance_status"] != "CONFORMANT"
                ][:10]
                ans_md = (
                    f"### Workflow Conformance & Sequence Audit ({wf_scope})\n\n"
                    f"Checked **{len(journeys)}** reconstructed file journeys against versioned WorkflowDefinitions: "
                    f"**{len(missing_j)}** file(s) showed missing mandatory stages on completed logs and "
                    f"**{sum(1 for j in journeys if (j.get('conformance_findings') or {}).get('reordered_stages'))}** showed reordered mandatory transitions."
                )
            elif "rework" in q_lower:
                summary_rows = [
                    {
                        "File Ref": j["file_ref_pseudo"],
                        "Service": j["service_name"],
                        "Office": j["office_name"],
                        "Rework Loops": j["rework_count"],
                        "Elapsed Days": j["total_elapsed_days"],
                    }
                    for j in sorted(rework_j, key=lambda x: x["rework_count"], reverse=True)[:10]
                ]
                ans_md = (
                    f"### Repeated Rework & Stage Loop Analysis ({wf_scope})\n\n"
                    f"**{len(rework_j)}** of **{len(journeys)}** reconstructed files experienced one or more stage rework loops."
                )
            elif "pending queue" in q_lower or "oldest" in q_lower:
                summary_rows = [
                    {
                        "File Ref": j["file_ref_pseudo"],
                        "Service": j["service_name"],
                        "Office": j["office_name"],
                        "Pending Elapsed Days": j["total_elapsed_days"],
                    }
                    for j in pend_j[:10]
                ]
                ans_md = (
                    f"### Open & Pending File Queues ({wf_scope})\n\n"
                    f"**{len(pend_j)}** file(s) currently await stage completion (`exit_timestamp` unavailable). "
                    + (f"Oldest open file: `{pend_j[0]['file_ref_pseudo']}` ({pend_j[0]['total_elapsed_days']} days open)." if pend_j else "")
                )
            else:
                summary_rows = [
                    {
                        "Service": b["service_name"],
                        "Stage": b["stage_name"],
                        "Median Dwell": f"{b['median_dwell_days']}d",
                        "P90 Dwell": f"{b['p90_dwell_days']}d",
                        "Pending": b["pending_count"],
                        "Sample n": b["sample_size"],
                    }
                    for b in stage_bn[:8]
                ]
                top_b = stage_bn[0] if stage_bn else None
                ans_md = (
                    f"### Raw Workflow Dwell & Bottleneck Intelligence ({wf_scope})\n\n"
                    f"Reconstructed **{len(journeys)}** file journeys from **{raw_ev_cnt}** raw workflow events, detecting **{len(stage_bn)}** persistent stage bottleneck(s).\n\n"
                    + (
                        f"**Leading Bottleneck:** **{top_b['stage_name']}** ({top_b['service_name']}) — median **{top_b['median_dwell_days']}d**, P90 **{top_b['p90_dwell_days']}d**, n={top_b['sample_size']}."
                        if top_b else "No persistent stage bottlenecks exceeded peer expectations."
                    )
                )

            return _localize_response(
                AdminAssistantResponse(
                    title="Module C Raw Workflow Intelligence",
                    answer=ans_md,
                    analysis_type="Process Mining & Conformance Intelligence",
                    data_source_label=f"Source: Raw Workflow Events ({wf_scope})",
                    record_count=len(summary_rows),
                    statistics=[
                        {"label": "Reconstructed Files", "value": len(journeys)},
                        {"label": "Stage Bottlenecks", "value": len(stage_bn)},
                        {"label": "Rework Files", "value": len(rework_j)},
                        {"label": "FIFO Flags", "value": fifo_res.get("potential_fifo_deviations", 0)},
                    ],
                    records=summary_rows,
                    limitations=f"Derived deterministically from {raw_ev_cnt} raw events ({wf_scope}); metrics indicate operational review priorities, never staff misconduct.",
                    recommendations=[r.finding_summary for r in recs] or [
                        "Enforce digital verification gates and FIFO queue alerts across high-P90 stages."
                    ],
                    suggested_queries=suggested,
                ),
                lang,
            )

        rows = db.query(FileAnalyticsRecord).order_by(FileAnalyticsRecord.elapsed_days.desc()).all()
        delayed = [
            {
                "Reference": r.application_number,
                "Service": r.service_name,
                "Office": r.office_name,
                "Stage": r.current_stage.replace("_", " ").title(),
                "Elapsed Days": r.elapsed_days,
                "SLA Target": f"{r.sla_days} days",
            }
            for r in rows if r.status == "DELAYED" or r.anomaly_type
        ]
        top_line = (
            f"Longest dwell stage observed: **{delayed[0]['Stage']}** on reference `{delayed[0]['Reference']}` "
            f"({delayed[0]['Service']} at {delayed[0]['Office']}, {delayed[0]['Elapsed Days']} days elapsed vs {delayed[0]['SLA Target']})."
            if delayed else "No workflow bottlenecks flagged in the current sample."
        )
        return _localize_response(
            AdminAssistantResponse(
                title="File-Movement & Bottleneck Analysis",
                answer=(
                    f"### File-Movement Dwell & Bottleneck Analysis\n\n"
                    f"A total of **{len(rows)}** authorized demonstration workflow files were reviewed, "
                    f"identifying **{len(delayed)}** delayed or anomalous stage transitions.\n\n"
                    f"**Key observation:**\n{top_line}\n\n"
                    "**Data limitation:**\nFigures reflect the authorized demonstration dataset rather than live eOffice feeds."
                ),
                analysis_type="File-Movement & Bottleneck Analysis",
                data_source_label="Source: Authorized Demonstration Dataset",
                record_count=len(delayed),
                statistics=[
                    {"label": "Reviewed Files", "value": len(rows)},
                    {"label": "Flagged Bottlenecks", "value": len(delayed)},
                ],
                records=delayed,
                limitations="Based on authorized demonstration workflow records.",
                recommendations=[
                    "Prioritize FIFO queue allocation for verification stages exceeding SLA targets.",
                    "Introduce automated reminders before discretionary field inspection deadlines expire.",
                ],
                suggested_queries=suggested,
            ),
            lang,
        )

    # 1.5 Phase 6 ML Anomalies, Clusters, Emerging Issues & Model Performance
    if any(
        w in q_lower
        for w in (
            "anomal", "unusual processing", "outlier", "isolation forest",
            "cluster", "emerging", "similar complaint", "recurring theme",
            "model version", "ml model", "confidence threshold",
        )
    ):
        from app.models import (
            AdministrativeAnomaly,
            ComplaintClassification,
            ComplaintCluster,
            MLModelRegistry,
        )
        from app.ml.clustering import detect_emerging_patterns

        has_ver = db.query(AdministrativeAnomaly).filter(
            AdministrativeAnomaly.source_classification == "VERIFIED_PUBLIC_GOVERNMENT"
        ).count() > 0
        ml_scope = "VERIFIED_PUBLIC_GOVERNMENT" if has_ver else "SYNTHETIC_DEMONSTRATION"
        active_clf = (
            db.query(MLModelRegistry)
            .filter(MLModelRegistry.model_purpose == "COMPLAINT_CLASSIFICATION", MLModelRegistry.is_active.is_(True))
            .first()
        )

        if any(w in q_lower for w in ("anomal", "unusual processing", "outlier", "isolation forest")):
            anomalies = (
                db.query(AdministrativeAnomaly)
                .filter(AdministrativeAnomaly.source_classification == ml_scope)
                .order_by(AdministrativeAnomaly.anomaly_score.desc())
                .limit(8)
                .all()
            )
            anom_rows = [
                {
                    "Office": a.office_name,
                    "Service": a.service_name,
                    "Observed Median": f"{a.observed_value} days",
                    "Service Peer Baseline": f"{a.baseline_value} days",
                    "Method": a.detection_method.replace("_", " ").title(),
                    "Review Status": a.review_status.replace("_", " ").title(),
                }
                for a in anomalies
            ]
            answer_md = (
                f"### Unusual Processing Duration & Anomaly Review ({ml_scope})\n\n"
                f"Automated anomaly screening evaluated peer service-normalized processing cohorts and flagged **{len(anomalies)}** "
                f"office-service pattern(s) requiring administrative review.\n\n"
                + (
                    f"**Top flagged cohort:** **{anomalies[0].office_name}** ({anomalies[0].service_name}) — "
                    f"observed median **{anomalies[0].observed_value} days** vs peer baseline **{anomalies[0].baseline_value} days**.\n\n"
                    if anomalies
                    else "No unusual processing duration outliers exceeded statistical thresholds in this scope.\n\n"
                )
                + "**Interpretation boundary:** Statistical anomaly signals identify unusual delays or variance patterns for operational review — never proof of misconduct."
            )
            return _localize_response(
                AdminAssistantResponse(
                    title="Administrative Anomaly Review",
                    answer=answer_md,
                    analysis_type="Statistical & ML Anomaly Screening",
                    data_source_label=f"Source: {ml_scope} (Service-Normalized Screening)",
                    record_count=len(anomalies),
                    statistics=[
                        {"label": "Flagged Cohorts", "value": len(anomalies)},
                        {"label": "Active ML Model", "value": active_clf.model_version if active_clf else "Baseline"},
                    ],
                    records=anom_rows,
                    limitations="Small service groups (< 5 records) are excluded; statistical flags require administrative verification.",
                    recommendations=[
                        a.recommended_action for a in anomalies[:2]
                    ] or ["Inspect workflow handoff delays across flagged service queues."],
                    suggested_queries=suggested,
                ),
                lang,
            )

        clusters = (
            db.query(ComplaintCluster)
            .filter(ComplaintCluster.source_classification == ml_scope)
            .order_by(ComplaintCluster.member_count.desc())
            .limit(6)
            .all()
        )
        emerging = detect_emerging_patterns(db, source_classification=ml_scope)
        cls_cnt = (
            db.query(ComplaintClassification)
            .filter(ComplaintClassification.source_classification == ml_scope)
            .count()
        )
        cluster_rows = [
            {
                "Cluster": c.cluster_code,
                "Algorithm": c.clustering_algorithm,
                "Members": c.member_count if not c.is_small_sample_suppressed else "< 3 (suppressed)",
                "Cohesion": c.cohesion_score,
                "Summary": c.cluster_summary,
            }
            for c in clusters
        ]
        themes_top = (emerging.get("emerging_themes") or [])[:4]
        theme_lines = "\n".join(
            f"- **{t['category'].replace('_', ' ').title()}**: {t['previous_count']} -> {t['current_count']} ({t['growth_delta_pct']:+g}%)"
            for t in themes_top
        ) or "- Insufficient multi-period history for delta comparison."
        return _localize_response(
            AdminAssistantResponse(
                title="ML Complaint Theme & Cluster Intelligence",
                answer=(
                    f"### Semantic Complaint Clusters & Emerging Themes ({ml_scope})\n\n"
                    f"Evaluated **{cls_cnt}** ML-classified grievances using model **{active_clf.model_version if active_clf else 'N/A'}** "
                    f"across **{len(clusters)}** semantic cluster groups (`{emerging.get('analysis_mode')}`).\n\n"
                    f"**Emerging Categories:**\n{theme_lines}"
                ),
                analysis_type="Semantic Clustering & Theme Intelligence",
                data_source_label=f"Source: Privacy-Protected Anonymized Aggregates ({ml_scope})",
                record_count=len(clusters),
                statistics=[
                    {"label": "ML Classified", "value": cls_cnt},
                    {"label": "Semantic Clusters", "value": len(clusters)},
                    {"label": "Active Classifier", "value": active_clf.algorithm if active_clf else "Not trained"},
                ],
                records=cluster_rows,
                limitations=emerging.get("limitation", "Clusters containing fewer than 3 records suppress office attribution for citizen privacy."),
                suggested_queries=suggested,
            ),
            lang,
        )

    # 2. Complaint pattern categories (Small-Sample Privacy Guard k=5)
    if any(w in q_lower for w in ("complaint", "grievance", "category", "categories", "pattern")):
        grievances = db.query(Grievance).all()
        total = len(grievances)

        if total == 0:
            return _localize_response(
                AdminAssistantResponse(
                    title="Complaint Pattern Analysis",
                    answer=(
                        "### Complaint Pattern Analysis\n\n"
                        "A total of **0** anonymized grievance records are currently available.\n\n"
                        "**Privacy protection:**\nPersonal citizen identities and unauthorized complaint descriptions are excluded."
                    ),
                    analysis_type="Complaint Pattern Analysis",
                    data_source_label="Source: Anonymized Grievance Records",
                    record_count=0,
                    statistics=[{"label": "Total Records Analyzed", "value": 0}],
                    records=[],
                    limitations="No records available for trend analysis.",
                    suggested_queries=suggested,
                ),
                lang,
            )

        # Small-sample suppression when total < MIN_PUBLIC_CELL_SIZE (5)
        if total < MIN_PUBLIC_CELL_SIZE:
            limitation_text = (
                f"Sample size ({total} record{'s' if total != 1 else ''}) is below the minimum reporting threshold ({MIN_PUBLIC_CELL_SIZE} records). "
                "Granular service and status cell counts are suppressed to prevent small-sample identification of individual citizens."
            )
            if lang == "kn":
                answer_md = (
                    f"### ದೂರು ಮಾದರಿ ವಿಶ್ಲೇಷಣೆ (Complaint Pattern Analysis)\n\n"
                    f"ಒಟ್ಟು **{total}** ಅನಾಮಧೇಯ ದೂರು ದಾಖಲೆಗಳು ಲಭ್ಯವಿವೆ.\n\n"
                    f"**ಗೌಪ್ಯತೆ ರಕ್ಷಣೆ:**\nವೈಯಕ್ತಿಕ ನಾಗರಿಕರ ಗುರುತು ರಕ್ಷಿಸಲು 5 ಕ್ಕಿಂತ ಕಡಿಮೆ ದಾಖಲೆಗಳಿದ್ದಾಗ ಉಪ-ವರ್ಗದ ವಿವರಗಳನ್ನು ಮರೆಮಾಡಲಾಗಿದೆ.\n\n"
                    f"**ದತ್ತಾಂಶ ಮಿತಿ:**\nವಿಶ್ವಾಸಾರ್ಹ ಮಾದರಿ ನಿರ್ಧರಿಸಲು ಕನಿಷ್ಠ 5 ದಾಖಲೆಗಳು ಅಗತ್ಯವಿದೆ."
                )
            else:
                answer_md = (
                    f"### Complaint Pattern Analysis\n\n"
                    f"A total of **{total}** anonymized grievance {'record is' if total == 1 else 'records are'} present in the aggregate store.\n\n"
                    f"**Key observation:**\nFine-grained status and service cross-tabulations are withheld under Janadrishti's small-sample privacy policy "
                    f"(minimum {MIN_PUBLIC_CELL_SIZE} records required per reporting bucket).\n\n"
                    f"**Data limitation:**\n{limitation_text}\n\n"
                    f"**Privacy protection:**\nPersonal citizen identities, small-cell subgroup counts, and unauthorized complaint descriptions are excluded."
                )

            resp = AdminAssistantResponse(
                title="Complaint Pattern Analysis",
                answer=answer_md,
                analysis_type="Complaint Pattern Analysis",
                data_source_label="Source: Anonymized Grievance Records",
                record_count=total,
                statistics=[
                    {"label": "Total Records Analyzed", "value": total},
                    {"label": "Privacy Threshold", "value": f"Min {MIN_PUBLIC_CELL_SIZE}"},
                ],
                records=[
                    {
                        "Category": "All Anonymized Grievances",
                        "Subgroup Details": f"Suppressed (< {MIN_PUBLIC_CELL_SIZE} privacy threshold)",
                        "Aggregate Count": total,
                    }
                ],
                limitations=limitation_text,
                recommendations=[
                    "Collect additional anonymized consented grievances before performing service-level trend attribution.",
                ],
                suggested_queries=suggested,
            )
            return resp if lang == "kn" else _localize_response(resp, lang)

        # Sufficient sample size (total >= 5): aggregate safely, suppressing subgroups < 3
        by_status = Counter((g.status or "PENDING").strip().upper() for g in grievances)
        by_service = Counter(
            (g.service.service_name.split(" (")[0] if g.service else "General Service")
            for g in grievances
        )

        status_bullets = "\n".join(
            f"- {_human_status(st, lang)}: {cnt if cnt >= MIN_SUBGROUP_CELL_SIZE else f'< {MIN_SUBGROUP_CELL_SIZE} (suppressed)'}"
            for st, cnt in by_status.most_common()
        )
        service_bullets = "\n".join(
            f"- {svc}: {cnt if cnt >= MIN_SUBGROUP_CELL_SIZE else f'< {MIN_SUBGROUP_CELL_SIZE}'} complaints"
            for svc, cnt in by_service.most_common(6)
        )
        table_rows = [
            {
                "Service": svc,
                "Complaints": cnt if cnt >= MIN_SUBGROUP_CELL_SIZE else f"< {MIN_SUBGROUP_CELL_SIZE} (suppressed)",
            }
            for svc, cnt in by_service.most_common()
        ]
        stats_cards = [{"label": "Total Records Analyzed", "value": total}]
        stats_cards.extend(
            {"label": _human_status(st, lang), "value": cnt if cnt >= MIN_SUBGROUP_CELL_SIZE else f"< {MIN_SUBGROUP_CELL_SIZE}"}
            for st, cnt in by_status.most_common(3)
        )

        limitation_text = f"Aggregated across anonymized records; individual subgroup cells under {MIN_SUBGROUP_CELL_SIZE} records are suppressed for citizen privacy."
        answer_md = (
            f"### Complaint Pattern Analysis\n\n"
            f"A total of **{total}** anonymized grievance records were analyzed.\n\n"
            f"**Complaint status:**\n{status_bullets}\n\n"
            f"**Affected services:**\n{service_bullets}\n\n"
            f"**Privacy protection:**\nPersonal citizen identities, unauthorized complaint descriptions, and subgroups below {MIN_SUBGROUP_CELL_SIZE} records are excluded."
        )
        return _localize_response(
            AdminAssistantResponse(
                title="Complaint Pattern Analysis",
                answer=answer_md,
                analysis_type="Complaint Pattern Analysis",
                data_source_label="Source: Anonymized Grievance Records",
                record_count=total,
                statistics=stats_cards,
                records=table_rows,
                limitations=limitation_text,
                recommendations=[
                    "Monitor services exceeding recurring complaint thresholds for Sakala SLA remediation.",
                ],
                suggested_queries=suggested,
            ),
            lang,
        )

    # 3. Missing data / evidence coverage / digitization gap / complaint density / historical quarter comparison
    if any(w in q_lower for w in ("missing", "coverage", "incomplete", "data gap")):
        report = compute_transparency_index_report(db=db)
        missing_rows = [
            {
                "Office": r["office_name"],
                "Service": r["service_name"],
                "Coverage": f"{r['data_coverage_pct']}%",
                "Missing Indicators": ", ".join(r["missing_indicators"]) or "None",
                "Status": "Provisional" if r["is_provisional"] else "Complete",
            }
            for r in report["by_office"]
            if r["missing_indicators"] or r["is_provisional"]
        ]
        overall_cov = report["overall"]["data_coverage_pct"]
        return _localize_response(
            AdminAssistantResponse(
                title="Indicator Evidence Coverage & Missing-Data Audit",
                answer=(
                    f"### Missing Data & Evidence Coverage ({report['period']})\n\n"
                    f"Aggregate weighted evidence coverage stands at **{overall_cov}%** (`{report['overall']['confidence_level']}` confidence) "
                    f"across **{len(report['by_office'])}** office-service evaluations.\n\n"
                    f"**Key finding:** **{len(missing_rows)}** office-service evaluations have missing indicator telemetry or sub-threshold sample sizes "
                    f"and are explicitly marked **Provisional** rather than converting missing values to zero risk."
                ),
                analysis_type="Evidence Coverage & Missing-Data Audit",
                data_source_label=f"Source: {report['source_classification']} ({report['config_version']})",
                record_count=len(missing_rows),
                statistics=[
                    {"label": "Weighted Coverage", "value": f"{overall_cov}%"},
                    {"label": "Provisional Buckets", "value": len(missing_rows)},
                ],
                records=missing_rows[:12],
                limitations="Missing indicators trigger weight re-normalization across available metrics.",
                suggested_queries=suggested,
            ),
            lang,
        )

    # 4. Diagnostic findings & process improvements & historical quarter trend
    if any(w in q_lower for w in ("recommend", "improvement", "diagnostic", "why", "increase", "compare", "months", "quarter", "trend")):
        diag = build_transparency_diagnostics(db=db, use_ai_summary=True)
        index_report = compute_transparency_index_report(db=db)
        trends = index_report.get("historical_trends", [])
        hist_comp = get_historical_comparison(db=db, period=index_report["period"], previous_period=trends[-2]["period"] if len(trends) >= 2 else "2026-Q3")
        trend_str = " -> ".join(f"{t['period']}: {t['overall_score']}" for t in trends)
        recs = [
            {
                "Department or Service": f["affected_department_or_service"],
                "Severity": f["severity"],
                "Recommended Action": f["recommended_corrective_action"],
            }
            for f in diag["findings"][:5]
        ]
        delta_line = (
            f"\n**Quarter-over-Quarter Delta ({hist_comp['previous_period']} -> {hist_comp['period']}):** {hist_comp['score_delta']:+g} pts "
            f"(Coverage change: {hist_comp['coverage_delta']:+g}%)."
            if hist_comp.get("comparable") and hist_comp.get("score_delta") is not None
            else ""
        )
        return _localize_response(
            AdminAssistantResponse(
                title="Diagnostic & Process Improvement Report",
                answer=(
                    f"### Diagnostic & Process Improvement Summary\n\n"
                    f"{diag['ai_explanation']}\n\n"
                    + (f"**Observed Aggregate Trend:** `{trend_str}`{delta_line}\n\n" if trend_str else "")
                    + f"**Data Completeness:** {diag['data_completeness_pct']}% of indicator cells available."
                ),
                analysis_type="Governance Diagnostic Report",
                data_source_label=f"Source: {index_report['source_classification']} ({index_report['config_version']})",
                record_count=len(recs),
                statistics=[
                    {"label": "Overall Risk Score", "value": index_report["overall"]["score"]},
                    {"label": "Indicator Completeness", "value": f"{diag['data_completeness_pct']}%"},
                    {"label": "Evidence Coverage", "value": f"{index_report['overall']['data_coverage_pct']}%"},
                ],
                records=recs,
                limitations="Diagnostic metrics distinguish observed statistical delays from unverified root causes.",
                recommendations=[f["recommended_corrective_action"] for f in diag["findings"][:3]],
                metrics_summary={"overall_score": index_report["overall"]["score"], "completeness_pct": diag["data_completeness_pct"]},
                suggested_queries=suggested,
            ),
            lang,
        )

    # 5. Breach rates / Digitization gaps / Complaint density / Transparency-risk index breakdown
    report = compute_transparency_index_report(db=db)
    top_offices = report["by_office"][:6]
    overall = report["overall"]
    lead_note = (
        f"**Overall Aggregate Score:** {overall['score']}/100 ({overall['risk_classification']}, Confidence: {overall['confidence_level']}, Coverage: {overall['data_coverage_pct']}%, Sample n={overall['sample_size']}).\n\n"
        f"**Highest Priority Review Office:** **{top_offices[0]['office_name']}** ({top_offices[0]['service_name']}) — "
        f"Score **{top_offices[0]['score']}** ({top_offices[0]['risk_classification']}, Coverage {top_offices[0]['data_coverage_pct']}%, n={top_offices[0]['sample_size']}).\n\n"
        f"**Methodology Note:** Computed from validated underlying transactions, consented anonymized grievances, rule-classified RTIs, and workflow stage maps ({report['config_version']}). High scores express review priority, never proof of corruption."
        if top_offices and overall["score"] is not None else "No indicator data is currently available for the active reporting period."
    )
    return _localize_response(
        AdminAssistantResponse(
            title="Transparency-Risk Index Analysis",
            answer=f"### Transparency-Risk Index Overview ({report['period']})\n\n{lead_note}",
            analysis_type="Transparency-Risk Index Analysis",
            data_source_label=f"Source: {report['source_classification']} ({report['config_version']})",
            record_count=len(top_offices),
            statistics=[
                {"label": "Aggregate Index", "value": overall["score"]},
                {"label": "Classification", "value": overall["risk_classification"]},
                {"label": "Coverage", "value": f"{overall['data_coverage_pct']}%"},
                {"label": "Sample Size", "value": overall["sample_size"]},
            ],
            records=[
                {
                    "Office": r["office_name"],
                    "Service": r["service_name"],
                    "Risk Score": r["score"],
                    "Breach %": (r.get("raw_values", {}).get("breach_rate") or {}).get("raw_value", "N/A"),
                    "Dig. Gap %": (r.get("raw_values", {}).get("digitization_gap") or {}).get("raw_value", "N/A"),
                    "Classification": r["risk_classification"],
                    "Coverage": f"{r['data_coverage_pct']}% (n={r['sample_size']})",
                }
                for r in top_offices
            ],
            limitations="Weights represent a proposed academic transparency index methodology requiring institutional validation.",
            metrics_summary={"overall_score": overall["score"], "weights": report["methodology"]["weights"]},
            suggested_queries=suggested,
        ),
        lang,
    )


@router.post("/reset", dependencies=[Depends(enforce_rate_limit)])
def reset_governance_assistant_session(
    session_id: Optional[str] = None,
    officer: User = Depends(get_oversight_user),
):
    """Explicitly clear multi-turn Governance Assistant filter context for the authenticated user."""
    return clear_session_filters(officer.id, session_id)
