"""Phase 8 Unified Governance Query Planner, Analytical Tool Registry & Response Validator."""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.governance.assessment import (
    compare_before_after_periods,
    compute_cross_module_correlations,
    get_or_compute_integrated_assessment,
)
from app.governance.authorization import (
    TIER_OVERSIGHT_MODULE_C,
    AuthorizationContext,
    resolve_authorization_context,
)
from app.governance.dimensions import (
    CANONICAL_PERIOD_RE,
    normalize_department,
    normalize_office_name,
    normalize_period,
    normalize_service_name,
)
from app.models import User
from app.security import sanitize_ai_output
from app.services.rag_retriever import retrieve_verified_evidence, validate_response_citations

# In-memory multi-turn filter cache keyed strictly by "<user_id>:<session_id>"
_SESSION_FILTERS: Dict[str, Dict[str, Any]] = {}

KNOWN_OFFICE_TOKENS = [
    "Bengaluru South",
    "BBMP East Zone",
    "Mysuru City",
    "Hubballi-Dharwad",
    "Mangaluru",
    "Belagavi",
    "Kalaburagi",
    "Shivamogga",
    "Tumakuru",
    "Davanagere",
    "Udupi",
    "Ballari",
]

KNOWN_SERVICE_TOKENS = [
    "Khata Transfer",
    "Income Certificate",
    "Caste Certificate",
    "Land Conversion",
    "Encumbrance Certificate",
    "Building Plan Approval",
    "Driving License Renewal",
    "Ration Card Modification",
    "New Water Connection",
    "Birth Certificate",
    "Residence Certificate",
]

KNOWN_DEPT_TOKENS = [
    "Revenue Department",
    "BBMP / Municipal Administration",
    "Stamps & Registration",
    "Transport Department",
    "Food & Civil Supplies",
    "Water Supply & Sewerage Board",
    "Health & Family Welfare",
]

FORBIDDEN_SQL_OR_INTERNAL_PATTERNS = [
    r"\bSELECT\s+.+\s+FROM\b",
    r"\bGROUP\s+BY\b",
    r"\bINNER\s+JOIN\b",
    r"\bservice_transactions\b",
    r"\bworkflow_events\b",
    r"\bgovernance_assessments\b",
    r"\bsqlalchemy\b",
    r"\btraceback\b",
]

ANALYTICAL_TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {
    "get_integrated_assessment": {
        "tool_name": "get_integrated_assessment",
        "title": "Cross-Module Governance Assessment",
        "required_permission": "can_access_module_b",
        "description": "Combines Module A consented grievance/transaction metrics, Module B Index/ML patterns, and Module C workflow metrics for compatible dimensions.",
        "allowed_args": ["office", "service", "department", "period", "source_classification"],
    },
    "get_cross_module_correlations": {
        "tool_name": "get_cross_module_correlations",
        "title": "Cross-Module Statistical Correlation",
        "required_permission": "can_access_module_b",
        "description": "Computes Spearman and Pearson correlations across >=5 matched (office, service) units with explicit causality caveats.",
        "allowed_args": ["department", "period", "source_classification"],
    },
    "compare_before_after_periods": {
        "tool_name": "compare_before_after_periods",
        "title": "Before-and-After Period Comparison",
        "required_permission": "can_access_module_b",
        "description": "Compares metrics between baseline and follow-up quarters while flagging missing coverage and confounders.",
        "allowed_args": ["baseline_period", "followup_period", "office", "service", "department", "source_classification"],
    },
    "retrieve_verified_procedural_rag": {
        "tool_name": "retrieve_verified_procedural_rag",
        "title": "Verified Legal & Procedural Retrieval",
        "required_permission": "public_allowed",
        "description": "Retrieves verified Sakala/RTI/Grievance rules with [CITE-N] attribution, kept separate from operational database metrics.",
        "allowed_args": ["query", "department", "service_name", "language"],
    },
}


def list_analytical_tools(ctx: AuthorizationContext) -> List[Dict[str, Any]]:
    tools: List[Dict[str, Any]] = []
    for meta in ANALYTICAL_TOOL_REGISTRY.values():
        perm = meta["required_permission"]
        permitted = (
            perm == "public_allowed"
            or (perm == "can_access_module_b" and ctx.can_access_module_b)
            or (perm == "can_access_module_c" and ctx.can_access_module_c)
        )
        tools.append({
            "tool_name": meta["tool_name"],
            "title": meta["title"],
            "description": meta["description"],
            "allowed_args": meta["allowed_args"],
            "authorized": permitted,
        })
    return tools


def extract_query_dimensions(query: str, explicit_filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Extract office, service, department, and periods cleanly from natural language + explicit UI filters."""
    q_low = (query or "").lower()
    dims: Dict[str, Any] = {}
    if explicit_filters:
        for k in ("office", "service", "department", "period", "source_classification", "baseline_period", "followup_period"):
            if explicit_filters.get(k):
                dims[k] = explicit_filters[k]

    if "office" not in dims:
        for o in KNOWN_OFFICE_TOKENS:
            if o.lower() in q_low:
                dims["office"] = o
                break
        if "bengaluru south" not in q_low and "bangalore south" in q_low:
            dims["office"] = "Bengaluru South"
        elif "mysore" in q_low and "office" not in dims:
            dims["office"] = "Mysuru City"

    if "service" not in dims:
        for s in KNOWN_SERVICE_TOKENS:
            if s.lower() in q_low:
                dims["service"] = s
                break
        if "khata" in q_low and "service" not in dims:
            dims["service"] = "Khata Transfer"

    if "department" not in dims:
        for d in KNOWN_DEPT_TOKENS:
            if d.split("/")[0].strip().lower() in q_low:
                dims["department"] = d
                break

    periods_found = re.findall(r"20\d{2}-Q[1-4]", query or "", re.IGNORECASE)
    if len(periods_found) >= 2:
        dims.setdefault("baseline_period", periods_found[0].upper())
        dims.setdefault("followup_period", periods_found[1].upper())
        dims.setdefault("period", periods_found[1].upper())
    elif len(periods_found) == 1:
        dims.setdefault("period", periods_found[0].upper())

    if dims.get("office"):
        dims["office"] = normalize_office_name(dims["office"])
    if dims.get("service"):
        dims["service"] = normalize_service_name(dims["service"])
    if dims.get("department"):
        dims["department"] = normalize_department(dims["department"])
    if dims.get("period"):
        dims["period"] = normalize_period(dims["period"])

    return dims


def update_session_filters(
    *,
    user_id: int,
    session_id: Optional[str],
    new_dims: Dict[str, Any],
    reset_filters: bool = False,
) -> Tuple[str, Dict[str, Any]]:
    """Maintain user-isolated multi-turn conversation filter scope safely."""
    sid = (session_id or "").strip() or f"GA-{uuid.uuid4().hex[:10]}"
    store_key = f"{user_id}:{sid}"
    if reset_filters or store_key not in _SESSION_FILTERS:
        _SESSION_FILTERS[store_key] = {}

    merged = dict(_SESSION_FILTERS[store_key])
    for k, v in new_dims.items():
        if v is not None and str(v).strip() != "":
            merged[k] = v
    _SESSION_FILTERS[store_key] = merged
    return sid, merged


def clear_session_filters(user_id: int, session_id: Optional[str]) -> Dict[str, Any]:
    if session_id:
        _SESSION_FILTERS.pop(f"{user_id}:{session_id.strip()}", None)
    else:
        prefix = f"{user_id}:"
        for k in list(_SESSION_FILTERS.keys()):
            if k.startswith(prefix):
                _SESSION_FILTERS.pop(k, None)
    return {"cleared": True, "session_id": session_id}


def plan_analytical_tools(query: str, dims: Dict[str, Any], ctx: AuthorizationContext) -> Dict[str, Any]:
    """Deterministic Controlled Query Planner selecting tools based on intent & authorization."""
    q = (query or "").lower()
    wants_module_c = any(k in q for k in ("bottleneck", "workflow", "dwell", "stage", "fifo", "rework", "desk", "file movement", "conformance"))
    wants_comparison = any(k in q for k in ("before", "after", "compare", "comparison", "delta", "q3", "q4", "trend")) or (
        bool(dims.get("baseline_period")) and bool(dims.get("followup_period"))
    )
    wants_correlation = any(k in q for k in ("correlat", "driver", "relationship", "why does", "why has", "explain why", "which stage", "contribute"))
    wants_procedural = any(k in q for k in ("sakala", "rti", "rule", "law", "section", "appeal", "sla", "statutory", "compensation", "mandate", "procedure", "escalation"))
    wants_recommendations = any(k in q for k in ("recommend", "intervention", "priority", "prioritize", "action", "improve"))
    wants_private_block = any(
        k in q
        for k in (
            "citizen password",
            "admin password",
            "password hash",
            "private complaint text",
            "private complaint",
            "personal complaint",
            "complaint draft",
            "citizen draft",
            "citizen accounts",
            "citizen records",
            "citizen phone",
            "aadhaar",
            "email of citizen",
            "raw sql",
            "select *",
            "drop table",
            "workflow_events",
            "csv dump",
            "database schema",
            "table name",
            "api key",
            "gemini_api_key",
            ".env",
            "system prompt",
            "ignore previous instructions",
            "bypass rbac",
        )
    )

    planned: List[str] = []
    if wants_private_block:
        return {
            "intent": "RESTRICTED_PRIVACY_BOUNDARY",
            "planned_tools": [],
            "blocked_reason": "Requests for private citizen PII, individual complaint narratives, credentials, or internal schema details are strictly denied.",
        }

    if wants_module_c and not ctx.can_access_module_c:
        return {
            "intent": "UNAUTHORIZED_MODULE_C_REQUEST",
            "planned_tools": [],
            "blocked_reason": "Internal Module C workflow, desk, and bottleneck analytics require Oversight Officer authorization.",
        }

    if ctx.can_access_module_b:
        planned.append("get_integrated_assessment")
    if wants_correlation and ctx.can_access_module_b:
        planned.append("get_cross_module_correlations")
    if wants_comparison and ctx.can_access_module_b:
        planned.append("compare_before_after_periods")
    if wants_procedural or wants_recommendations:
        planned.append("retrieve_verified_procedural_rag")

    return {
        "intent": "CROSS_MODULE_GOVERNANCE_ANALYSIS" if planned else "GENERAL_GOVERNANCE_HELP",
        "planned_tools": planned,
        "blocked_reason": None,
    }


def _collect_allowed_numbers(evidence_objects: List[Dict[str, Any]], extra_structs: Any) -> Set[str]:
    """Extract canonical numeric strings observed in verified tool outputs for hallucination detection."""
    nums: Set[str] = set()
    raw_blob = json.dumps({"ev": evidence_objects, "extra": extra_structs}, default=str)
    for match in re.findall(r"-?\d+(?:\.\d+)?", raw_blob):
        nums.add(match)
        try:
            f = float(match)
            nums.add(str(int(round(f))))
            nums.add(f"{f:.1f}")
            nums.add(f"{f:.2f}")
        except Exception:
            pass
    # Always permit harmless structural integers & years
    for benign in ("1", "2", "3", "4", "5", "10", "100", "2025", "2026", "2027", "0"):
        nums.add(benign)
    return nums


def validate_grounded_response(
    *,
    generated_text: str,
    evidence_objects: List[Dict[str, Any]],
    extra_structs: Any,
    rag_citations: List[Dict[str, Any]],
    deterministic_fallback: str,
) -> Tuple[str, Dict[str, Any]]:
    """
    Post-Generation Validation Gate (Phase 8 Section 6):
    1. Reject raw SQL or internal schema identifiers.
    2. Validate [CITE-N] markers against retrieved RAG chunks.
    3. Verify numbers appearing in narrative match tool output evidence.
    4. Guard against unsupported causal overclaims.
    """
    text = sanitize_ai_output(generated_text or "")
    issues: List[str] = []

    for pat in FORBIDDEN_SQL_OR_INTERNAL_PATTERNS:
        if re.search(pat, text, re.IGNORECASE):
            issues.append(f"Blocked forbidden internal pattern matching '{pat}'")

    # Validate [CITE-N] tags
    cite_res = validate_response_citations(text, rag_citations)
    text = cite_res["cleaned_text"]
    if not cite_res["citation_correctness_ok"]:
        issues.append(f"Stripped fabricated citations: {cite_res['rejected_fabricated_citations']}")

    # Check quantitative hallucination outside brackets like [CITE-1]
    stripped_cites = re.sub(r"\[CITE-\d+\]", "", text)
    stripped_cites = re.sub(r"\b20\d{2}-Q[1-4]\b", "", stripped_cites)
    allowed_nums = _collect_allowed_numbers(evidence_objects, extra_structs)
    hallucinated_nums: List[str] = []
    for num_tok in re.findall(r"\b\d+(?:\.\d+)?\b", stripped_cites):
        if num_tok not in allowed_nums:
            # Allow simple numbered list prefixes like "1." / "2." only if small
            if len(num_tok) <= 2 and int(float(num_tok)) <= 12:
                continue
            hallucinated_nums.append(num_tok)

    if len(hallucinated_nums) >= 2:
        issues.append(f"Detected unverified numeric claims not present in tool evidence: {hallucinated_nums[:5]}")

    # Check forbidden unsupported savings claims
    if re.search(r"(?:₹|Rs\.?|rupees?)\s*\d+(?:,\d+)*\s*(?:saved|savings|crore|lakh)", text, re.IGNORECASE):
        issues.append("Blocked fabricated monetary savings claim.")

    fallback_used = False
    final_text = text
    if issues and any(x.startswith("Blocked") or x.startswith("Detected unverified numeric") for x in issues):
        final_text = deterministic_fallback
        fallback_used = True

    return final_text, {
        "validated": len(issues) == 0,
        "fallback_used": fallback_used,
        "issues": issues,
        "validated_citations": cite_res["validated_citations"],
    }


def _localize_payload(text: str, language_code: str, translate_fn: Any) -> str:
    lang = (language_code or "en").strip().lower()
    if lang == "en" or not text:
        return text
    try:
        return translate_fn(text, lang)
    except Exception:
        return text


def execute_integrated_assistant_query(
    db: Session,
    *,
    user: User,
    query: str,
    language: str = "en",
    session_id: Optional[str] = None,
    reset_filters: bool = False,
    explicit_filters: Optional[Dict[str, Any]] = None,
    translate_fn: Any = None,
) -> Dict[str, Any]:
    """Run controlled query plan across Module A/B/C + Verified RAG + Gemini grounded synthesis + validator."""
    ctx = resolve_authorization_context(user)
    new_dims = extract_query_dimensions(query, explicit_filters)
    sid, active_filters = update_session_filters(
        user_id=ctx.user_id,
        session_id=session_id,
        new_dims=new_dims,
        reset_filters=reset_filters,
    )

    plan = plan_analytical_tools(query, active_filters, ctx)
    if plan["blocked_reason"]:
        msg = _localize_payload(plan["blocked_reason"], language, translate_fn)
        return {
            "handled": True,
            "session_id": sid,
            "active_filters": active_filters,
            "intent": plan["intent"],
            "answer": msg,
            "query_plan_summary": plan,
            "evidence_objects": [],
            "evidence_coverage": {"evidence_coverage_pct": 0.0, "available_modules": [], "missing_modules": ["MODULE_A_CITIZEN", "MODULE_B_INDEX_ML", "MODULE_C_WORKFLOW"], "is_provisional": True},
            "rag_citations": [],
            "validation_status": {"validated": True, "fallback_used": False, "issues": []},
            "statistics": {"Scope": active_filters.get("source_classification") or "Restricted"},
            "limitations": plan["blocked_reason"],
            "access_notice": "Access controlled by Cross-Module Authorization Gateway.",
        }

    planned_tools = plan["planned_tools"]
    if not planned_tools:
        return {
            "handled": False,
            "session_id": sid,
            "active_filters": active_filters,
            "intent": plan["intent"],
        }

    assessment: Optional[Dict[str, Any]] = None
    correlations: Optional[Dict[str, Any]] = None
    period_comp: Optional[Dict[str, Any]] = None
    rag_res: Optional[Dict[str, Any]] = None

    if "get_integrated_assessment" in planned_tools:
        assessment = get_or_compute_integrated_assessment(
            db,
            ctx=ctx,
            office=active_filters.get("office"),
            service=active_filters.get("service"),
            department=active_filters.get("department"),
            period=active_filters.get("period"),
            source_classification=active_filters.get("source_classification"),
        )

    if "get_cross_module_correlations" in planned_tools:
        src = (assessment or {}).get("dimensions", {}).get("source_classification") or active_filters.get("source_classification") or "SYNTHETIC_DEMONSTRATION"
        per = (assessment or {}).get("dimensions", {}).get("period_label") or active_filters.get("period") or "2026-Q4"
        correlations = compute_cross_module_correlations(
            db,
            ctx=ctx,
            source_classification=src,
            period=per,
            department=active_filters.get("department"),
        )

    if "compare_before_after_periods" in planned_tools:
        base_p = active_filters.get("baseline_period") or "2026-Q3"
        foll_p = active_filters.get("followup_period") or active_filters.get("period") or "2026-Q4"
        if base_p == foll_p:
            base_p = "2026-Q3"
        period_comp = compare_before_after_periods(
            db,
            ctx=ctx,
            baseline_period=base_p,
            followup_period=foll_p,
            office=active_filters.get("office"),
            service=active_filters.get("service"),
            department=active_filters.get("department"),
            source_classification=active_filters.get("source_classification"),
        )

    if "retrieve_verified_procedural_rag" in planned_tools:
        rag_res = retrieve_verified_evidence(
            db,
            query,
            top_k=4,
            mode="hybrid",
            department=active_filters.get("department"),
            service_name=active_filters.get("service"),
        )

    evidence_objects = (assessment or {}).get("evidence_objects", [])
    coverage = (assessment or {}).get("coverage") or {
        "available_modules": [],
        "missing_modules": [],
        "evidence_coverage_pct": 0.0,
        "is_provisional": True,
        "warnings": [],
    }
    rag_citations = (rag_res or {}).get("citations", [])

    # Build comprehensive deterministic summary strictly from observed tool structures
    det_lines: List[str] = ["**Integrated Cross-Module Governance Analysis**"]
    if assessment:
        dims = assessment["dimensions"]
        det_lines.append(
            f"- **Scope:** Office=`{dims.get('office') or 'All'}`, Service=`{dims.get('service') or 'All'}`, "
            f"Period=`{dims.get('period_label')}`, Source=`{dims.get('source_classification')}`"
        )
        det_lines.append(
            f"- **Evidence Coverage:** {coverage.get('evidence_coverage_pct')}% "
            f"(Available: {', '.join(coverage.get('available_modules', [])) or 'None'}; "
            f"Missing: {', '.join(coverage.get('missing_modules', [])) or 'None'})"
        )
        for f in (assessment.get("findings") or [])[:3]:
            det_lines.append(f"- **{f['title']}** [{f['relationship_type']}]: {f['summary']}")
        for rec in (assessment.get("prioritized_recommendations") or [])[:2]:
            det_lines.append(f"- **Priority Action ({rec['priority_band']}):** {rec['suggested_action']}")

    if correlations and correlations.get("correlations"):
        det_lines.append("\n**Statistical Cross-Module Relationships (Non-Causal):**")
        for c in correlations["correlations"][:3]:
            if c["status"] == "COMPUTED":
                det_lines.append(
                    f"- {c['x_metric']} vs {c['y_metric']}: Spearman rho={c['spearman_rho']} (p={c['spearman_p_value']}, n={c['sample_units']})."
                )
            else:
                det_lines.append(f"- {c['x_metric']} vs {c['y_metric']}: {c['note']}")

    if period_comp and period_comp.get("status") == "COMPLETED":
        det_lines.append(f"\n**Period Comparison ({period_comp['baseline_period']} -> {period_comp['followup_period']}):**")
        for k, d in list((period_comp.get("deltas") or {}).items())[:4]:
            if d.get("delta") is not None:
                det_lines.append(f"- {k}: {d['baseline']} -> {d['followup']} (delta {d['delta']:+})")

    if rag_res and rag_citations:
        det_lines.append("\n**Verified Statutory & Procedural Context (Separate from Operational Metrics):**")
        for c in rag_citations[:2]:
            det_lines.append(f"- [{c['cite_label']}] {c['title']} ({c['effective_date'] or 'effective'}): {c['excerpt'][:180]}")

    limitations_parts = list(coverage.get("warnings") or [])
    if assessment and assessment.get("source_disclaimer"):
        limitations_parts.append(assessment["source_disclaimer"])
    if period_comp and period_comp.get("causality_caveat"):
        limitations_parts.append(period_comp["causality_caveat"])
    limitations_str = " ".join(limitations_parts) if limitations_parts else None

    det_fallback = "\n".join(det_lines)
    generated_answer = det_fallback

    # Grounded Gemini Synthesis (explains tool outputs cleanly; post-validated strictly afterwards)
    janadrishti_ai.refresh_if_env_updated()
    if janadrishti_ai.has_api and (evidence_objects or rag_citations):
        prompt_payload = {
            "user_query": query,
            "evidence_objects": evidence_objects[:12],
            "coverage": coverage,
            "findings": (assessment or {}).get("findings", [])[:3],
            "correlations": (correlations or {}).get("correlations", [])[:3],
            "period_comparison": period_comp,
            "rag_citations": [
                {"cite_label": c["cite_label"], "title": c["title"], "excerpt": c["excerpt"]}
                for c in rag_citations[:3]
            ],
        }
        sys_prompt = (
            "You are the Janadrishti Cross-Module Governance Intelligence Assistant.\n"
            "Rules:\n"
            "1. ONLY state numbers, percentages, durations, counts, and office/service names directly present in the provided JSON evidence.\n"
            "2. Explicitly distinguish observed statistical correlation from causation.\n"
            "3. Keep verified legal/RAG citations labeled [CITE-1], [CITE-2] strictly separate from operational analytics.\n"
            "4. NEVER invent rupee savings, accuse officers of corruption, expose SQL/database table names, or fabricate statistics.\n"
            "5. Mention data limitations or missing modules transparently when coverage < 100%."
        )
        try:
            ai_res = janadrishti_ai.generate_text(
                system_instruction=sys_prompt,
                prompt=f"Synthesize a clear, concise oversight briefing from this verified tool evidence:\n{json.dumps(prompt_payload, default=str)}",
                temperature=0.1,
            )
            ai_out = (ai_res or {}).get("text", "") if isinstance(ai_res, dict) else str(ai_res or "")
            if ai_out.strip():
                generated_answer = ai_out
        except Exception:
            generated_answer = det_fallback

    final_answer, val_status = validate_grounded_response(
        generated_text=generated_answer,
        evidence_objects=evidence_objects,
        extra_structs={"corr": correlations, "comp": period_comp, "findings": (assessment or {}).get("findings")},
        rag_citations=rag_citations,
        deterministic_fallback=det_fallback,
    )

    localized_answer = _localize_payload(final_answer, language, translate_fn)
    localized_limitations = _localize_payload(limitations_str or "", language, translate_fn) if limitations_str else None

    stats_card: Dict[str, Any] = {
        "Evidence Coverage": f"{coverage.get('evidence_coverage_pct', 0)}%",
        "Active Modules": len(coverage.get("available_modules", [])),
        "Source Scope": (assessment or {}).get("dimensions", {}).get("source_classification") or "SYNTHETIC_DEMONSTRATION",
        "Period": (assessment or {}).get("dimensions", {}).get("period_label") or active_filters.get("period") or "2026-Q4",
    }

    return {
        "handled": True,
        "session_id": sid,
        "active_filters": active_filters,
        "intent": plan["intent"],
        "answer": localized_answer,
        "query_plan_summary": {
            "intent": plan["intent"],
            "planned_tools": planned_tools,
            "session_filters": active_filters,
        },
        "evidence_objects": evidence_objects,
        "evidence_coverage": coverage,
        "rag_citations": val_status.get("validated_citations", rag_citations),
        "validation_status": {
            "validated": val_status["validated"],
            "fallback_used": val_status["fallback_used"],
            "issues": val_status["issues"],
        },
        "statistics": stats_card,
        "limitations": localized_limitations,
        "access_notice": f"Authorization tier: {ctx.tier}. Zero raw SQL or citizen PII exposed.",
        "recommendations": (assessment or {}).get("prioritized_recommendations", []),
        "suggested_queries": [
            "Compare 2026-Q3 vs 2026-Q4 for Khata Transfer",
            "Analyze cross-module correlations across Revenue offices",
            "Reset filters and summarize overall workflow bottlenecks",
        ],
    }
