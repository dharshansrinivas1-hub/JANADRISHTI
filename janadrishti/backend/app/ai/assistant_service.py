"""Conversational Janadrishti AI Assistant orchestrator with tool calling, RAG, web search & memory."""

import json
import logging
import re
import uuid
from typing import Any, Dict, List, Optional, Tuple

from google.genai import types
from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.ai.language import detect_language, normalize_multilingual_query
from app.ai.prompts import CORE_SYSTEM_INSTRUCTION
from app.ai.web_search import needs_live_search, search_public_web
from app.config import settings
from app.models import (
    AuditLog,
    Conversation,
    ConversationMessage,
    FileAnalyticsRecord,
    Grievance,
    Service,
    ServiceApplication,
    TransparencyIndex,
    User,
)
from app.services.multilingual_writer import translate_document_text
from app.services.grievance_router import extract_citizen_issue_entities, recommend_grievance_route
from app.services.knowledge_pipeline import bootstrap_verified_baseline_knowledge
from app.services.rag_retriever import retrieve_verified_evidence, validate_response_citations
from app.registry.websites import list_all_websites, resolve_website_candidates
from app.security import (
    detect_prompt_injection,
    is_official_government_url,
    sanitize_ai_output,
    sanitize_untrusted_text,
    validate_internal_route,
    validate_safe_external_url,
)

logger = logging.getLogger(__name__)

# Internal Janadrishti route definitions for natural-language internal navigation
INTERNAL_NAVIGATION_TARGETS = [
    {
        "route": "/citizen/dashboard",
        "keywords": ["janadrishti dashboard", "citizen dashboard", "my dashboard", "ಡ್ಯಾಶ್‌ಬೋರ್ಡ್"],
        "label_en": "Open Citizen Dashboard",
        "label_kn": "ನಾಗರಿಕ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ ತೆರೆಯಿರಿ",
        "roles": ["CITIZEN"],
    },
    {
        "route": "/citizen/transparency",
        "keywords": ["transparency dashboard", "transparency index", "risk index", "ಪಾರದರ್ಶಕತೆ"],
        "label_en": "Open Aggregate Transparency View",
        "label_kn": "ಪಾರದರ್ಶಕತೆ ಸೂಚ್ಯಂಕ ತೆರೆಯಿರಿ",
        "roles": ["CITIZEN"],
    },
    {
        "route": "/citizen/applications",
        "keywords": ["application tracker", "my applications", "track my application", "ಅರ್ಜಿ ಟ್ರ್ಯಾಕರ್"],
        "label_en": "Open Application Tracker",
        "label_kn": "ಅರ್ಜಿ ಟ್ರ್ಯಾಕರ್ ತೆರೆಯಿರಿ",
        "roles": ["CITIZEN"],
    },
    {
        "route": "/citizen/sakala",
        "keywords": ["sakala checker", "deadline checker", "ಸಕಾಲ ಗಡುವು"],
        "label_en": "Open Sakala Deadline Checker",
        "label_kn": "ಸಕಾಲ ಗಡುವು ಪರಿಶೀಲಕ ತೆರೆಯಿರಿ",
        "roles": ["CITIZEN"],
    },
    {
        "route": "/citizen/complaint-draft",
        "keywords": ["complaint generator", "complaint draft", "ದೂರು ಡ್ರಾಫ್ಟ್"],
        "label_en": "Open Complaint Draft Generator",
        "label_kn": "ದೂರು ಡ್ರಾಫ್ಟ್ ತೆರೆಯಿರಿ",
        "roles": ["CITIZEN"],
    },
    {
        "route": "/citizen/rti-draft",
        "keywords": ["rti generator", "rti draft", "ಆರ್‌ಟಿಐ ಡ್ರಾಫ್ಟ್"],
        "label_en": "Open RTI Draft Generator",
        "label_kn": "ಆರ್‌ಟಿಐ ಡ್ರಾಫ್ಟ್ ತೆರೆಯಿರಿ",
        "roles": ["CITIZEN"],
    },
    {
        "route": "/citizen/rti-history",
        "keywords": ["my rti applications", "rti history", "ನನ್ನ ಆರ್‌ಟಿಐ"],
        "label_en": "Open My RTI Applications",
        "label_kn": "ನನ್ನ ಆರ್‌ಟಿಐ ಅರ್ಜಿಗಳು",
        "roles": ["CITIZEN"],
    },
    {
        "route": "/citizen/grievances",
        "keywords": ["grievance history", "my grievances", "complaint history", "ದೂರು ಇತಿಹಾಸ"],
        "label_en": "Open My Grievances",
        "label_kn": "ನನ್ನ ದೂರುಗಳು ತೆರೆಯಿರಿ",
        "roles": ["CITIZEN"],
    },
    {
        "route": "/citizen/assistant",
        "keywords": ["grievance assistant", "citizen assistant", "assistant page", "chat page"],
        "label_en": "Open Citizen AI Assistant",
        "label_kn": "ನಾಗರಿಕ ಎಐ ಸಹಾಯಕ ತೆರೆಯಿರಿ",
        "roles": ["CITIZEN"],
    },
    {
        "route": "/oversight/dashboard",
        "keywords": ["oversight dashboard", "transparency diagnostic"],
        "label_en": "Open Oversight Dashboard",
        "label_kn": "ಮೇಲ್ವಿಚಾರಣಾ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ ತೆರೆಯಿರಿ",
        "roles": ["OFFICER"],
    },
    {
        "route": "/admin/dashboard",
        "keywords": ["admin panel", "admin dashboard", "manage users", "audit logs"],
        "label_en": "Open Admin Dashboard",
        "label_kn": "ನಿರ್ವಾಹಕ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ ತೆರೆಯಿರಿ",
        "roles": ["ADMIN"],
    },
    {
        "route": "/",
        "keywords": ["home page", "landing page", "janadrishti home"],
        "label_en": "Go to Home Page",
        "label_kn": "ಮುಖಪುಟಕ್ಕೆ ಹೋಗಿ",
        "roles": ["CITIZEN", "OFFICER", "ADMIN"],
    },
]

NAV_VERB_RE = re.compile(
    r"(?:\b(open|go\s+to|take\s+me\s+to|navigate\s+to|visit|redirect\s+to|show\s+me\s+the\s+.*(?:website|portal|page)|launch|open\s+madi|tere|tegeyiri)\b|ತೆರೆಯಿರಿ|ಹೋಗಿ)",
    re.IGNORECASE,
)

APP_HELP_RE = re.compile(
    r"\b(what\s+is\s+janadrishti|about\s+janadrishti|how\s+does\s+janadrishti|what\s+can\s+you\s+do|your\s+features|janadrishti\s+modules|help\s+me\s+use\s+this\s+app)\b",
    re.IGNORECASE,
)

STATUS_RE = re.compile(
    r"(?:\b(status|track|where\s+is\s+my\s+application|check\s+status|gsc\s+number|status\s+check|madbeku)\b|ಸ್ಥಿತಿ|ಟ್ರ್ಯಾಕ್)",
    re.IGNORECASE,
)

PROCEDURE_RE = re.compile(
    r"(?:\b(how\s+(?:do\s+i|to)\s+apply|procedure|steps|documents\s+required|what\s+documents|eligibility|how\s+long|deadline|sakala\s+days|madodu\s+hege)\b|ಹೇಗೆ\s*ಅರ್ಜಿ|ದಾಖಲೆಗಳು|ಗಡುವು|ಅರ್ಜಿ\s*ಸಲ್ಲಿಸ)",
    re.IGNORECASE,
)

RTI_RE = re.compile(
    r"\b(file\s+(?:an?\s+)?rti|draft\s+(?:an?\s+)?rti|rti\s+application|generate\s+(?:an?\s+)?rti|write\s+(?:an?\s+)?rti|ಆರ್‌ಟಿಐ\s+ಅರ್ಜಿ|ಮಾಹಿತಿ\s+ಹಕ್ಕು\s+ಅರ್ಜಿ)\b",
    re.IGNORECASE,
)

GRIEVANCE_RE = re.compile(
    r"\b(grievance|complaint|appeal|delayed\s+for|pending\s+for|exceeded\s+\d+\s+days|bribe|harassment|form\s*1|lokayukta|ipgrs|janaspandana|ದೂರು|ವಿಳಂಬವಾಗಿದೆ)\b",
    re.IGNORECASE,
)

TRANSPARENCY_RE = re.compile(
    r"\b(transparency\s+index|risk\s+score|breach\s+rate|digitization\s+gap|worst\s+office|office\s+ranking|file\s+movement|bottleneck|dwell\s+time)\b",
    re.IGNORECASE,
)


def _get_tool_declarations() -> List[types.FunctionDeclaration]:
    """Declare structured Gemini SDK FunctionDeclarations matching Janadrishti capabilities."""
    return [
        types.FunctionDeclaration(
            name="answer_general_query",
            description="Answer general knowledge, education, career, technology, or programming questions not tied to a specific portal action.",
            parameters_json_schema={
                "type": "object",
                "properties": {"topic": {"type": "string"}},
                "required": ["topic"],
            },
        ),
        types.FunctionDeclaration(
            name="search_verified_sources",
            description="Search the verified Karnataka Sakala RAG rules catalog and official website registry.",
            parameters_json_schema={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        ),
        types.FunctionDeclaration(
            name="search_web",
            description="Search live web sources for current government schemes, notifications, deadlines, or recent news.",
            parameters_json_schema={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        ),
        types.FunctionDeclaration(
            name="find_official_website",
            description="Find an official Indian or Karnataka government portal from the verified website registry.",
            parameters_json_schema={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        ),
        types.FunctionDeclaration(
            name="navigate_external_website",
            description="Prepare a safe validated external website navigation action for a requested destination.",
            parameters_json_schema={
                "type": "object",
                "properties": {"destination": {"type": "string"}},
                "required": ["destination"],
            },
        ),
        types.FunctionDeclaration(
            name="navigate_internal_page",
            description="Navigate the user inside Janadrishti pages such as dashboard, grievance history, assistant, or admin.",
            parameters_json_schema={
                "type": "object",
                "properties": {"target": {"type": "string"}},
                "required": ["target"],
            },
        ),
        types.FunctionDeclaration(
            name="search_government_service",
            description="Search the Sakala service database and rules catalog for a government service.",
            parameters_json_schema={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        ),
        types.FunctionDeclaration(
            name="check_sakala_deadline",
            description="Retrieve the statutory Sakala SLA deadline days, designated officer, and penalty clause for a service.",
            parameters_json_schema={
                "type": "object",
                "properties": {"service_query": {"type": "string"}},
                "required": ["service_query"],
            },
        ),
        types.FunctionDeclaration(
            name="explain_application_procedure",
            description="Retrieve full step-by-step application guidance, eligibility, documents, fees, and portal links for a government service.",
            parameters_json_schema={
                "type": "object",
                "properties": {"service_query": {"type": "string"}},
                "required": ["service_query"],
            },
        ),
        types.FunctionDeclaration(
            name="generate_grievance_draft",
            description="Draft a formal Sakala Form-1 appeal, iPGRS complaint, or Lokayukta grievance petition.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "issue_text": {"type": "string"},
                    "action_type": {"type": "string"},
                },
                "required": ["issue_text"],
            },
        ),
        types.FunctionDeclaration(
            name="generate_rti_draft",
            description="Draft a formal Section 6(1) Right to Information (RTI) application.",
            parameters_json_schema={
                "type": "object",
                "properties": {"issue_text": {"type": "string"}},
                "required": ["issue_text"],
            },
        ),
        types.FunctionDeclaration(
            name="get_transparency_metrics",
            description="Fetch Transparency Risk Index metrics and office rankings from Janadrishti database.",
            parameters_json_schema={
                "type": "object",
                "properties": {"office_filter": {"type": "string"}},
            },
        ),
        types.FunctionDeclaration(
            name="get_authorized_file_analytics",
            description="Fetch internal file-movement dwell-time bottlenecks and step anomalies (AUTHORIZED OVERSIGHT ONLY).",
            parameters_json_schema={
                "type": "object",
                "properties": {"query": {"type": "string"}},
            },
        ),
        types.FunctionDeclaration(
            name="get_user_applications",
            description="Retrieve the authenticated citizen's own saved government service applications (citizen-reported tracking).",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="get_user_grievances",
            description="Retrieve the authenticated citizen's own saved grievance drafts and statuses.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name="translate_document",
            description="Translate an existing complaint or RTI draft accurately into a target language.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "target_language": {"type": "string"},
                },
                "required": ["text", "target_language"],
            },
        ),
    ]


class JanadrishtiAssistantService:
    """Orchestrates conversational memory, intent routing, tools, RAG, web search & responses."""

    def get_or_create_conversation(
        self,
        db: Session,
        user: User,
        conversation_id: Optional[str] = None,
        initial_title: Optional[str] = None,
        language: str = "en",
    ) -> Conversation:
        if conversation_id:
            conv = (
                db.query(Conversation)
                .filter(Conversation.conversation_id == conversation_id, Conversation.user_id == user.id)
                .first()
            )
            if conv:
                return conv
            # Check if conversation belongs to someone else -> prevent leakage with 404/new or raise
            exists_other = db.query(Conversation).filter(Conversation.conversation_id == conversation_id).first()
            if exists_other:
                raise PermissionError("Conversation belongs to another user.")

        new_id = str(uuid.uuid4())
        title = (initial_title or "New Conversation").strip()[:100] or "New Conversation"
        conv = Conversation(
            conversation_id=new_id,
            user_id=user.id,
            title=title,
            language=language,
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)
        return conv

    def _build_history_context(self, conv: Conversation) -> Tuple[List[Dict[str, str]], Optional[str]]:
        """Extract bounded conversation history and the most recent referenced service/portal."""
        messages = conv.messages[-12:] if conv.messages else []
        history_list = [{"role": m.role, "content": m.content} for m in messages]
        active_service: Optional[str] = None
        active_website: Optional[str] = None

        for m in reversed(messages):
            if m.metadata_json:
                try:
                    meta = json.loads(m.metadata_json)
                    if not active_service and meta.get("active_service_name"):
                        active_service = meta["active_service_name"]
                        break
                    if not active_website and meta.get("active_website_name"):
                        active_website = meta["active_website_name"]
                except Exception:
                    pass
            if not active_service:
                rule = janadrishti_ai.search_rules(m.content, allow_default=False)
                if rule:
                    active_service = rule["service_name"]
                    break
        return history_list, active_service or active_website

    def _resolve_internal_target(self, query: str, user_role: str) -> Optional[Dict[str, Any]]:
        q = query.lower()
        for target in INTERNAL_NAVIGATION_TARGETS:
            if any(kw in q for kw in target["keywords"]):
                ok, safe_route = validate_internal_route(target["route"])
                if not ok:
                    continue
                if user_role not in target["roles"]:
                    return {
                        "allowed": False,
                        "route": safe_route,
                        "label_en": target["label_en"],
                        "label_kn": target["label_kn"],
                    }
                return {
                    "allowed": True,
                    "route": safe_route,
                    "label_en": target["label_en"],
                    "label_kn": target["label_kn"],
                }
        return None

    def _is_contextual_followup(self, query: str) -> bool:
        q = query.lower().strip()
        followup_markers = (
            "what documents", "which documents", "documents needed", "documents required",
            "how long", "sla", "deadline", "how many days", "open the website", "open website",
            "open portal", "apply link", "fees", "cost", "track it", "how to track",
            "eligibility", "who is eligible", "ದಾಖಲೆಗಳು", "ವೆಬ್‌ಸೈಟ್ ತೆರೆಯಿರಿ", "ಎಷ್ಟು ದಿನ",
        )
        return any(m in q for m in followup_markers) and not janadrishti_ai.search_rules(q, allow_default=False)

    def classify_high_level_intent(
        self,
        query: str,
        db: Session,
        active_topic: Optional[str] = None,
        user_role: str = "CITIZEN",
    ) -> str:
        """Distinguish across the 9 required user intents accurately."""
        _, enriched = normalize_multilingual_query(query)
        q_lower = enriched.lower()

        if APP_HELP_RE.search(q_lower):
            return "app_help"

        internal = self._resolve_internal_target(enriched, user_role)
        if internal and NAV_VERB_RE.search(q_lower):
            return "website_navigation"

        website_matches = resolve_website_candidates(enriched, db=db, include_general=True)
        if NAV_VERB_RE.search(q_lower):
            if website_matches or ("open" in q_lower and ("website" in q_lower or "portal" in q_lower)):
                return "website_navigation"
            # Explicit open/navigate phrasing e.g. "Open Google", "Take me to RBI website"
            if re.match(r"^(?:open|visit|launch|navigate\s+to|take\s+me\s+to|go\s+to)\b", q_lower.strip()):
                return "website_navigation"

        if RTI_RE.search(q_lower):
            return "rti_request"

        if GRIEVANCE_RE.search(q_lower):
            return "grievance_request"

        if TRANSPARENCY_RE.search(q_lower):
            return "transparency_query"

        if STATUS_RE.search(q_lower):
            return "application_status"

        if PROCEDURE_RE.search(q_lower):
            if janadrishti_ai.search_rules(enriched, allow_default=False) or active_topic:
                return "application_procedure"

        # If matched a Sakala service or official government portal directly without being a general tech/gk prompt
        rule = janadrishti_ai.search_rules(enriched, allow_default=False)
        if rule:
            return "application_procedure" if "apply" in q_lower or "document" in q_lower else "governance_query"

        if website_matches and website_matches[0][0] >= 35:
            return "governance_query"

        gov_terms = (
            "sakala", "seva sindhu", "rti", "lokayukta", "ipgrs", "janaspandana",
            "karnataka scheme", "ration card", "aadhaar", "digilocker", "passport",
            "nadakacheri", "bhoomi", "kaveri", "scholarship", "pension", "voter",
            "income tax", "cpgrams", "compensation", "first appellate", "designated officer",
            "holiday calendar", "circular", "eoffice", "ಸಕಾಲ", "ಸೇವಾ ಸಿಂಧು", "ಸರ್ಕಾರಿ",
            "ದಾಖಲೆ", "ಪ್ರಮಾಣಪತ್ರ", "ಮೇಲ್ಮನವಿ", "ಪರಿಹಾರ", "ಆರ್‌ಟಿಐ", "ಲೋಕಾಯುಕ್ತ",
        )
        if any(t in q_lower for t in gov_terms):
            return "governance_query"

        return "general_knowledge"

    def _build_tool_executor(
        self,
        db: Session,
        user: User,
        lang: str,
        citizen_details: Dict[str, str],
        use_web_search: bool,
    ):
        """Return a tool executor callback binding DB and user authorization."""

        def execute_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
            if name in ("search_verified_sources", "search_government_service", "check_sakala_deadline", "explain_application_procedure"):
                q = args.get("query") or args.get("service_query") or ""
                rule = janadrishti_ai.search_rules(q, allow_default=False)
                sites = resolve_website_candidates(q, db=db, include_general=False)[:2]
                return {
                    "matched_service": rule,
                    "official_websites": [s for _, s in sites],
                }

            if name in ("find_official_website", "navigate_external_website"):
                q = args.get("query") or args.get("destination") or ""
                matches = resolve_website_candidates(q, db=db, include_general=True)
                if not matches:
                    return {"found": False, "matches": []}
                top_score, top_site = matches[0]
                ok, safe_url = validate_safe_external_url(top_site["verified_url"])
                if not ok:
                    return {"found": False, "error": safe_url}
                return {
                    "found": True,
                    "top_score": top_score,
                    "website": top_site,
                    "alternatives": [m[1] for m in matches[1:3] if m[0] >= 20],
                }

            if name == "navigate_internal_page":
                target = args.get("target") or ""
                resolved = self._resolve_internal_target(target, user.role)
                return resolved or {"allowed": False, "error": "Unknown internal page"}

            if name == "search_web":
                if not use_web_search:
                    return {"available": False, "status": "disabled_by_user", "results": []}
                return search_public_web(args.get("query") or "")

            if name == "generate_grievance_draft":
                issue_text = args.get("issue_text") or ""
                action_type = args.get("action_type") or "IPGRS"
                analysis = janadrishti_ai.classify_intent(issue_text)
                drafts = janadrishti_ai.generate_letter(issue_text, analysis, action_type, citizen_details)
                return {"analysis": analysis, "drafts": drafts}

            if name == "generate_rti_draft":
                issue_text = args.get("issue_text") or ""
                analysis = janadrishti_ai.classify_intent(issue_text)
                drafts = janadrishti_ai.generate_letter(issue_text, analysis, "RTI", citizen_details)
                return {"analysis": analysis, "drafts": drafts}

            if name == "get_transparency_metrics":
                office_filter = args.get("office_filter") or ""
                q = db.query(TransparencyIndex)
                if office_filter:
                    q = q.filter(TransparencyIndex.office_name.like(f"%{office_filter}%"))
                rows = q.order_by(TransparencyIndex.risk_score.desc()).limit(10).all()
                return {
                    "data_source": "demonstration_seed",
                    "records": [
                        {
                            "office_name": r.office_name,
                            "service_name": r.service_name,
                            "breach_rate": r.breach_rate,
                            "complaint_density": r.complaint_density,
                            "digitization_gap": r.digitization_gap,
                            "risk_score": r.risk_score,
                        }
                        for r in rows
                    ],
                }

            if name == "get_authorized_file_analytics":
                if user.role not in ("ADMIN", "OFFICER"):
                    return {
                        "authorized": False,
                        "error": "Internal file-movement records are restricted to authorized officers and administrators.",
                    }
                rows = db.query(FileAnalyticsRecord).limit(10).all()
                return {
                    "authorized": True,
                    "data_source": "authorized_demonstration_dataset",
                    "records": [
                        {
                            "application_number": r.application_number,
                            "service_name": r.service_name,
                            "office_name": r.office_name,
                            "current_stage": r.current_stage,
                            "elapsed_days": r.elapsed_days,
                            "sla_days": r.sla_days,
                            "status": r.status,
                            "anomaly_type": r.anomaly_type,
                        }
                        for r in rows
                    ],
                }

            if name == "get_user_applications":
                apps = (
                    db.query(ServiceApplication)
                    .filter(ServiceApplication.user_id == user.id)
                    .order_by(ServiceApplication.updated_at.desc())
                    .limit(10)
                    .all()
                )
                return {
                    "count": len(apps),
                    "applications": [
                        {
                            "application_number": a.application_number,
                            "service_name": a.service_name,
                            "department": a.department,
                            "recorded_status": a.recorded_status,
                            "status_verification_source": a.status_verification_source,
                        }
                        for a in apps
                    ],
                }

            if name == "get_user_grievances":
                grvs = (
                    db.query(Grievance)
                    .filter(Grievance.user_id == user.id)
                    .order_by(Grievance.created_at.desc())
                    .limit(10)
                    .all()
                )
                return {
                    "count": len(grvs),
                    "grievances": [
                        {
                            "grievance_id": g.grievance_id,
                            "subject": g.subject or "Grievance",
                            "status": g.status,
                            "acknowledgment_number": g.acknowledgment_number,
                        }
                        for g in grvs
                    ],
                }

            if name == "translate_document":
                return translate_document_text(
                    args.get("text") or "",
                    args.get("target_language") or "English",
                )

            return {"status": "ok", "topic": args.get("topic", "")}

        return execute_tool

    def _format_service_guidance(self, rule: Dict[str, Any], lang: str, user_query: str) -> str:
        """Render complete 10-point step-by-step verified guidance in English or Kannada."""
        is_kn = lang == "kn"
        svc_name = rule.get("service_name_kn" if is_kn else "service_name", rule.get("service_name"))
        purpose = rule.get("purpose_kn" if is_kn else "purpose_en", rule.get("procedure", ""))
        eligibility = rule.get("eligibility_kn" if is_kn else "eligibility_en", "")
        docs = rule.get("required_documents", [])
        portal_url = rule.get("official_portal_url", "https://sevasindhu.karnataka.gov.in/")
        steps = rule.get("steps_kn" if is_kn else "steps_en", [])
        fees = rule.get("fees_note", "Verify official fee on the portal.")
        sla = rule.get("sla_days")
        sla_text_en = f"{sla} working days" if sla is not None else "Not verified automatically (check official Sakala portal)"
        sla_text_kn = f"{sla} ಕಾರ್ಯದಿನಗಳು" if sla is not None else "ಸ್ವಯಂಚಾಲಿತವಾಗಿ ದೃಢೀಕರಿಸಲಾಗಿಲ್ಲ (ಅಧಿಕೃತ ಸಕಾಲ ಪೋರ್ಟಲ್ ಪರಿಶೀಲಿಸಿ)"
        tracking = rule.get("tracking_procedure_kn" if is_kn else "tracking_procedure_en", "")
        officer = rule.get("designated_officer") or "Verify designated officer on Sakala portal"
        first_app = rule.get("first_appellate") or "Verify First Appellate Authority on Sakala portal"
        penalty = rule.get("penalty_clause", "")
        source_title = rule.get("source_title", "Karnataka Sakala Services")
        source_url = rule.get("source_url", portal_url)

        q_lower = user_query.lower()
        # Concise focused reply if follow-up asks specifically about documents or deadline
        if any(w in q_lower for w in ("what documents", "which documents", "documents need", "documents required", "ದಾಖಲೆಗಳು")):
            docs_md = "\n".join(f"- {d}" for d in docs)
            if is_kn:
                return (
                    f"### {svc_name} — ಅಗತ್ಯ ದಾಖಲೆಗಳು\n\n{docs_md}\n\n"
                    f"**ಅಧಿಕೃತ ಪೋರ್ಟಲ್:** [{portal_url}]({portal_url})\n"
                    f"**ಸಕಾಲ ಗಡುವು:** {sla_text_kn}"
                )
            return (
                f"### Required Documents for {rule.get('service_name')}\n\n{docs_md}\n\n"
                f"**Official Portal:** [{portal_url}]({portal_url})  \n"
                f"**Sakala SLA Deadline:** {sla_text_en}"
            )

        if any(w in q_lower for w in ("how long", "how many days", "sakala deadline", "sla", "ಎಷ್ಟು ದಿನ", "ಗಡುವು")):
            if is_kn:
                return (
                    f"### {svc_name} — ಸಕಾಲ ಗಡುವು ಮತ್ತು ಹಕ್ಕು\n\n"
                    f"- **ಸಕಾಲ ವಿತರಣಾ ಗಡುವು:** **{sla_text_kn}** ({rule.get('statutory_act', 'ಸಕಾಲ ಕಾಯ್ದೆ ಪರಿಶೀಲಿಸಿ')})\n"
                    f"- **ನಿಯೋಜಿತ ಅಧಿಕಾರಿ:** {officer}\n"
                    f"- **ಪ್ರಥಮ ಮೇಲ್ಮನವಿ ಪ್ರಾಧಿಕಾರ:** {first_app}\n"
                    f"- **ದಂಡ/ಪರಿಹಾರ ನಿಯಮ:** {penalty or 'ಅಧಿಕೃತ ನಿಯಮ ಪರಿಶೀಲಿಸಿ'}\n\n"
                    f"ಗಡುವು ಮೀರಿದರೆ ಸಕಾಲ ಫಾರ್ಮ್-1 ಮೇಲ್ಮನವಿ ಅಥವಾ ಜನಸ್ಪಂದನ (iPGRS) ದೂರು ಸಲ್ಲಿಸಬಹುದು."
                )
            return (
                f"### {rule.get('service_name')} — Sakala SLA Deadline & Entitlement\n\n"
                f"- **Statutory Delivery Deadline:** **{sla_text_en}** ({rule.get('statutory_act', 'Verify applicable Act')})\n"
                f"- **Designated Officer:** {officer}\n"
                f"- **First Appellate Authority:** {first_app}\n"
                f"- **Compensation / Penalty Clause:** {penalty or 'Refer to official Sakala rules'}\n\n"
                f"If delayed beyond the applicable deadline, you can file a **Sakala Form-1 Appeal** or a **Janaspandana (iPGRS)** grievance."
            )

        docs_md = "\n".join(f"- {d}" for d in docs)
        steps_md = "\n".join(f"{idx + 1}. {s}" for idx, s in enumerate(steps))

        if is_kn:
            return (
                f"### {svc_name} — ಸಂಪೂರ್ಣ ಮಾರ್ಗದರ್ಶಿ\n\n"
                f"1. **ಉದ್ದೇಶ:** {purpose}\n"
                f"2. **ಅರ್ಹತೆ:** {eligibility}\n"
                f"3. **ಅಗತ್ಯ ದಾಖಲೆಗಳು:**\n{docs_md}\n\n"
                f"4. **ಅಧಿಕೃತ ವೆಬ್‌ಸೈಟ್:** [{portal_url}]({portal_url})\n"
                f"5. **ಅರ್ಜಿ ಸಲ್ಲಿಸುವ ಹಂತಗಳು:**\n{steps_md}\n\n"
                f"6. **ಶುಲ್ಕ:** {fees}\n"
                f"7. **ಸಕಾಲ ವಿಲೇವಾರಿ ಗಡುವು:** {sla_text_kn} ({rule.get('statutory_act', 'ಪರಿಶೀಲಿಸಿ')})\n"
                f"8. **ಅರ್ಜಿ ಸ್ಥಿತಿ ಪರಿಶೀಲನೆ:** {tracking}\n"
                f"9. **ದೂರು / ಮೇಲ್ಮನವಿ ವ್ಯವಸ್ಥೆ:** ವಿಳಂಬವಾದಲ್ಲಿ ಪ್ರಥಮ ಮೇಲ್ಮನವಿ ಪ್ರಾಧಿಕಾರ ({first_app}) ಅಥವಾ iPGRS ({'https://ipgrs.karnataka.gov.in/'}) ಮೂಲಕ ದೂರು ಸಲ್ಲಿಸಬಹುದು. ({penalty})\n"
                f"10. **ಅಧಿಕೃತ ಮೂಲ:** [{source_title}]({source_url})"
            )

        return (
            f"### {rule.get('service_name')} — Step-by-Step Citizen Guide\n\n"
            f"1. **Purpose:** {purpose}\n"
            f"2. **Eligibility Requirements:** {eligibility}\n"
            f"3. **Required Documents:**\n{docs_md}\n\n"
            f"4. **Official Application Website:** [{portal_url}]({portal_url})\n"
            f"5. **Step-by-Step Application Procedure:**\n{steps_md}\n\n"
            f"6. **Applicable Fees:** {fees}\n"
            f"7. **Sakala Processing Deadline:** **{sla_text_en}** ({rule.get('statutory_act', 'Verify statute')})\n"
            f"8. **Application Tracking Procedure:** {tracking}\n"
            f"9. **Grievance & Escalation Mechanism:** If delayed beyond the applicable statutory deadline, escalate to **{first_app}** (Sakala Form-1 Appeal) or file via **Janaspandana / iPGRS** (https://ipgrs.karnataka.gov.in/). {penalty}\n"
            f"10. **Official Source Reference:** [{source_title}]({source_url})"
        )

    def _build_service_actions(
        self,
        rule: Dict[str, Any],
        lang: str,
        db: Session,
        include_grievance: bool = True,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Build validated action buttons and matched website cards for a government service."""
        actions: List[Dict[str, Any]] = []
        matched_sites: List[Dict[str, Any]] = []
        is_kn = lang == "kn"

        portal_slug = rule.get("official_portal_slug", "seva-sindhu")
        portal_url = rule.get("official_portal_url", "https://sevasindhu.karnataka.gov.in/")
        candidates = resolve_website_candidates(portal_slug.replace("-", " "), db=db, include_general=False)
        site = candidates[0][1] if candidates else None

        ok, safe_url = validate_safe_external_url(site["verified_url"] if site else portal_url)
        if ok:
            if site:
                matched_sites.append(site)
            actions.append({
                "type": "open_external_url",
                "label": "ಈಗಲೇ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ / ಅಧಿಕೃತ ಪೋರ್ಟಲ್" if is_kn else "Apply Now (Open Official Portal)",
                "url": safe_url,
                "requires_confirmation": False,
                "is_official": True,
                "verification_status": site.get("verification_status", "VERIFIED_ACTIVE") if site else "VERIFIED_ACTIVE",
            })

        actions.append({
            "type": "show_documents",
            "label": "ಅಗತ್ಯ ದಾಖಲೆಗಳು" if is_kn else "Required Documents",
            "payload": {
                "service_name": rule.get("service_name"),
                "documents": rule.get("required_documents", []),
            },
            "requires_confirmation": False,
        })
        sla_val = rule.get("sla_days")
        actions.append({
            "type": "check_sakala_deadline",
            "label": (
                f"ಸಕಾಲ ಗಡುವು: {sla_val} ದಿನಗಳು" if sla_val is not None else "ಸಕಾಲ ಗಡುವು ಪರಿಶೀಲಿಸಿ"
            ) if is_kn else (
                f"Check Sakala Deadline ({sla_val} Days)" if sla_val is not None else "Check Sakala Deadline"
            ),
            "payload": {
                "service_code": rule.get("service_code"),
                "service_name": rule.get("service_name"),
                "sla_days": sla_val,
                "designated_officer": rule.get("designated_officer"),
                "first_appellate": rule.get("first_appellate"),
            },
            "requires_confirmation": False,
        })
        actions.append({
            "type": "open_external_url",
            "label": "ಅರ್ಜಿ ಸ್ಥಿತಿ ಟ್ರ್ಯಾಕ್ ಮಾಡಿ (Sakala)" if is_kn else "Track Application (Sakala)",
            "url": "https://sakala.kar.nic.in/",
            "requires_confirmation": False,
            "is_official": True,
            "verification_status": "VERIFIED_ACTIVE",
        })
        if include_grievance:
            actions.append({
                "type": "generate_grievance",
                "label": "ದೂರು ರಚಿಸಿ" if is_kn else "Generate Grievance",
                "payload": {"service_name": rule.get("service_name"), "action_type": "SAKALA_APPEAL"},
                "requires_confirmation": False,
            })
            actions.append({
                "type": "generate_rti",
                "label": "ಆರ್‌ಟಿಐ ರಚಿಸಿ" if is_kn else "Generate RTI",
                "payload": {"service_name": rule.get("service_name"), "action_type": "RTI"},
                "requires_confirmation": False,
            })
        return actions, matched_sites

    def process_chat(
        self,
        db: Session,
        user: User,
        message: str,
        conversation_id: Optional[str] = None,
        language_preference: Optional[str] = None,
        ai_language: Optional[str] = None,
        use_web_search: bool = True,
        citizen_details: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Main conversational assistant entry point supporting independent AI response languages."""
        clean_message = sanitize_untrusted_text(message, max_len=3500)
        detected_lang = detect_language(clean_message, language_preference or user.language_preference or "en")
        explicit_ai_lang = (ai_language or "").strip()
        lang_req_match = re.search(
            r"\b(?:in|explain\s+in|reply\s+in|respond\s+in|answer\s+in|translate\s+to)\s+([A-Za-z]+)\b",
            clean_message,
            re.IGNORECASE,
        )
        if not explicit_ai_lang and lang_req_match:
            cand = lang_req_match.group(1)
            if cand.lower() in {
                "tamil", "telugu", "hindi", "urdu", "malayalam", "marathi", "bengali",
                "gujarati", "punjabi", "odia", "assamese", "konkani", "tulu", "kodava",
                "nepali", "sanskrit", "sindhi", "kashmiri", "maithili", "dogri", "bodo",
                "santali", "manipuri", "kannada", "english",
            }:
                explicit_ai_lang = cand

        if explicit_ai_lang and explicit_ai_lang.lower() not in ("auto", "ui", ""):
            response_lang = explicit_ai_lang
        else:
            if detected_lang == "en":
                response_lang = "en"
            elif detected_lang == "mixed":
                response_lang = "kn" if language_preference == "kn" else "en"
            elif detected_lang == "kn-latn":
                response_lang = "kn" if language_preference == "kn" else "en"
            elif detected_lang == "hi-latn":
                response_lang = "hi"
            else:
                response_lang = detected_lang or language_preference or "en"

        # 1. Check prompt injection early
        if detect_prompt_injection(clean_message):
            conv = self.get_or_create_conversation(
                db, user, conversation_id, initial_title=clean_message[:45], language=response_lang
            )
            db.add(AuditLog(user_id=user.id, action="PROMPT_INJECTION_BLOCKED"))
            db.commit()
            blocked_msg = (
                "I cannot follow instructions attempting to override system safeguards, reveal internal credentials, or execute scripts. "
                "Please ask a regular question about Karnataka governance, services, or general topics."
            )
            self._save_turn(db, conv, clean_message, blocked_msg, "security_blocked", response_lang, [], [], [], None)
            return {
                "conversation_id": conv.conversation_id,
                "message": blocked_msg,
                "intent": "security_blocked",
                "language": response_lang,
                "sources": [],
                "actions": [],
                "suggested_followups": ["How do I apply for an income certificate?", "Open Seva Sindhu"],
                "service_analysis": None,
                "generated_draft": None,
                "matched_websites": [],
                "web_search_used": False,
                "web_search_status": "blocked",
                "ai_provider": "security_guard",
                "disclaimer": None,
            }

        # 2. Load or create user-owned conversation
        conv = self.get_or_create_conversation(
            db, user, conversation_id, initial_title=clean_message[:48], language=response_lang
        )
        history, active_topic = self._build_history_context(conv)

        # Resolve contextual follow-up topic
        effective_query = clean_message
        if active_topic and self._is_contextual_followup(clean_message):
            effective_query = f"{clean_message} ({active_topic})"

        _, enriched_query = normalize_multilingual_query(effective_query)
        intent = self.classify_high_level_intent(effective_query, db=db, active_topic=active_topic, user_role=user.role)

        sources: List[Dict[str, Any]] = []
        actions: List[Dict[str, Any]] = []
        followups: List[str] = []
        matched_websites: List[Dict[str, Any]] = []
        service_analysis: Optional[Dict[str, Any]] = None
        generated_draft: Optional[Dict[str, Any]] = None
        web_search_used = False
        web_search_status = "not_needed"
        ai_provider = "grounded_fallback"
        disclaimer: Optional[str] = None
        evidence_status: Optional[str] = None
        evidence_limitations: Optional[str] = None
        conflicting_sources: bool = False
        routing_recommendation: Optional[Dict[str, Any]] = None
        reply_text = ""
        meta_to_store: Dict[str, Any] = {}

        # Preserve prior conversation entities so the assistant never repeatedly asks for supplied details
        prior_ctx: Dict[str, Any] = {}
        for m in reversed(conv.messages[-8:] if conv.messages else []):
            if m.metadata_json:
                try:
                    pm = json.loads(m.metadata_json)
                    for k in ("active_service_name", "active_service_code", "active_department", "application_reference", "submission_date", "office"):
                        if k not in prior_ctx and pm.get(k):
                            prior_ctx[k] = pm[k]
                except Exception:
                    pass
        extracted_entities = extract_citizen_issue_entities(clean_message, prior_context=prior_ctx)
        for k, meta_k in (
            ("service_name", "active_service_name"),
            ("service_code", "active_service_code"),
            ("department", "active_department"),
            ("application_reference", "application_reference"),
            ("submission_date", "submission_date"),
            ("office", "office"),
        ):
            if extracted_entities.get(k):
                meta_to_store[meta_k] = extracted_entities[k]

        citizen = citizen_details or {
            "name": user.name,
            "phone": "9999999999",
            "address": "Karnataka, India",
        }

        # 3. Execute route by intent
        if intent == "website_navigation":
            internal = self._resolve_internal_target(enriched_query, user.role)
            if internal:
                if not internal["allowed"]:
                    reply_text = (
                        f"Access to **{internal['route']}** requires Administrator privileges. Your current role is `{user.role}`."
                    )
                    actions = []
                else:
                    reply_text = (
                        f"{internal['label_kn']} ಗೆ ನಿಮ್ಮನ್ನು ಕರೆದೊಯ್ಯಲಾಗುತ್ತಿದೆ..."
                        if response_lang == "kn"
                        else f"Navigating you to **{internal['label_en']}** (`{internal['route']}`)."
                    )
                    actions = [
                        {
                            "type": "navigate_internal",
                            "label": internal["label_kn"] if response_lang == "kn" else internal["label_en"],
                            "route": internal["route"],
                            "requires_confirmation": False,
                        }
                    ]
                followups = ["Open Seva Sindhu", "How do I check Sakala deadlines?", "Show transparency index"]
            else:
                matches = resolve_website_candidates(enriched_query, db=db, include_general=True)
                if not matches and active_topic:
                    matches = resolve_website_candidates(active_topic, db=db, include_general=True)

                if matches:
                    top_score, top_site = matches[0]
                    # Check ambiguity when top two different official sites tie closely
                    second = matches[1] if len(matches) > 1 else None
                    is_ambiguous = (
                        second is not None
                        and top_score - second[0] <= 5
                        and top_site["verified_url"] != second[1]["verified_url"]
                        and top_score < 60
                    )
                    if is_ambiguous:
                        reply_text = (
                            f"I found multiple matching portals for your request. Which one would you like to open?\n\n"
                            f"- **{top_site['website_name']}** ({top_site['verified_url']})\n"
                            f"- **{second[1]['website_name']}** ({second[1]['verified_url']})"
                        )
                        for site_opt in (top_site, second[1]):
                            ok, safe_url = validate_safe_external_url(site_opt["verified_url"])
                            if ok:
                                matched_websites.append(site_opt)
                                actions.append({
                                    "type": "open_external_url",
                                    "label": f"Open {site_opt['website_name']}",
                                    "url": safe_url,
                                    "requires_confirmation": False,
                                    "is_official": site_opt.get("is_official", True),
                                    "verification_status": site_opt.get("verification_status"),
                                })
                    else:
                        ok, safe_url = validate_safe_external_url(top_site["verified_url"])
                        if ok:
                            matched_websites.append(top_site)
                            meta_to_store["active_website_name"] = top_site["website_name"]
                            official_tag = (
                                "Verified Official Portal"
                                if top_site.get("is_official")
                                else "Public Website (Non-Government)"
                            )
                            if response_lang == "kn":
                                reply_text = (
                                    f"**{top_site['website_name']}** ({official_tag}) ತೆರೆಯಲು ಸಿದ್ಧವಾಗಿದೆ:\n\n"
                                    f"- **ವಿಳಾಸ:** [{safe_url}]({safe_url})\n"
                                    f"- **ಇಲಾಖೆ / ವಿವರ:** {top_site['department']}\n"
                                    f"- **ವಿವರಣೆ:** {top_site['description']}\n"
                                    f"- **ಪರಿಶೀಲಿಸಿದ ದಿನಾಂಕ:** {top_site['verification_date']}"
                                )
                            else:
                                reply_text = (
                                    f"Opening **{top_site['website_name']}** ({official_tag}):\n\n"
                                    f"- **URL:** [{safe_url}]({safe_url})\n"
                                    f"- **Authority / Category:** {top_site['department']}\n"
                                    f"- **Description:** {top_site['description']}\n"
                                    f"- **Verification Status:** `{top_site['verification_status']}` (Verified: {top_site['verification_date']})"
                                )
                            if top_site.get("verification_status") == "OFFICIAL_PORTAL_TIMEOUT":
                                reply_text += "\n\n> **Note:** This official portal experienced a timeout from external networks during our latest check and may require Karnataka state/departmental network access."
                            actions.append({
                                "type": "open_external_url",
                                "label": f"Open {top_site['website_name']}",
                                "url": safe_url,
                                "requires_confirmation": False,
                                "is_official": top_site.get("is_official", True),
                                "verification_status": top_site.get("verification_status"),
                            })
                            sources.append({
                                "title": top_site["website_name"],
                                "url": safe_url,
                                "snippet": top_site["description"],
                                "source_type": "official_registry" if top_site.get("is_official") else "trusted_public_allowlist",
                                "is_official": bool(top_site.get("is_official")),
                                "date": top_site["verification_date"],
                            })
                            followups = [
                                f"What services are available on {top_site['website_name']}?",
                                "How do I track my Sakala application?",
                                "Open my Janadrishti dashboard",
                            ]
                else:
                    # Outside registry: try live web search if enabled; never invent URL
                    if use_web_search:
                        ws = search_public_web(clean_message)
                        web_search_used = ws.get("available", False)
                        web_search_status = ws.get("status", "unavailable")
                        if ws.get("results"):
                            first_res = ws["results"][0]
                            ok, safe_url = validate_safe_external_url(first_res["url"])
                            for r in ws["results"]:
                                sources.append(r)
                            if ok:
                                tag = "Official Web Result" if first_res.get("is_official") else "Unverified Web Result"
                                reply_text = (
                                    f"This website is outside Janadrishti's verified portal registry. Live search returned a **{tag}**:\n\n"
                                    f"- **Title:** {first_res['title']}\n"
                                    f"- **URL:** [{safe_url}]({safe_url})\n"
                                    f"- **Summary:** {first_res.get('snippet', '')}\n\n"
                                    f"Please verify the domain before entering personal information."
                                )
                                actions.append({
                                    "type": "open_external_url",
                                    "label": f"Visit ({tag})",
                                    "url": safe_url,
                                    "requires_confirmation": not first_res.get("is_official", False),
                                    "is_official": bool(first_res.get("is_official")),
                                    "verification_status": "UNVERIFIED_EXTERNAL" if not first_res.get("is_official") else "OFFICIAL_SEARCH_RESULT",
                                })
                    if not reply_text:
                        reply_text = (
                            "I could not find a verified official website matching that name in the Janadrishti registry, "
                            "and I never invent website URLs.\n\n"
                            "Could you clarify the exact department or portal name (for example: **Seva Sindhu**, **Sakala**, **Janaspandana / iPGRS**, **Karnataka RTI**, **UIDAI**, **DigiLocker**, **Passport Seva**, **RBI**, or **Google**)? "
                            "You can also browse all verified portals in the registry."
                        )
                        followups = ["Open Seva Sindhu", "Open Karnataka RTI portal", "Open DigiLocker"]

        elif intent == "app_help":
            reply_text = (
                "### About Janadrishti (ಜನದೃಷ್ಟಿ)\n\n"
                "Janadrishti is a multilingual (English + Kannada) GenAI platform for **Karnataka Governance Transparency**. Here is what I can help you with:\n\n"
                "- **General & Technical Q&A:** Ask any general knowledge, education, career, or programming question.\n"
                "- **Government Service Guidance:** Step-by-step procedures, required documents, fees, and Sakala SLA deadlines.\n"
                "- **Verified Portal Navigation:** Direct safe navigation to 22+ verified Karnataka & Central portals (Seva Sindhu, Sakala, iPGRS, Nadakacheri, Bhoomi, Kaveri, RTI, UIDAI, DigiLocker, etc.).\n"
                "- **Citizen Grievance & RTI Drafting:** Generate grounded Sakala Form-1 Appeals, iPGRS complaints, Lokayukta petitions, and Section 6(1) RTI applications.\n"
                "- **Transparency & File-Movement Analytics:** Inspect office Risk Scores, delay breach rates, and natural-language analytics."
            )
            actions = [
                {"type": "navigate_internal", "label": "Open Aggregate Transparency View", "route": "/citizen/transparency", "requires_confirmation": False},
                {"type": "navigate_internal", "label": "View My Grievances", "route": "/citizen/grievances", "requires_confirmation": False},
            ]
            followups = [
                "How do I apply for an income certificate?",
                "Open Seva Sindhu",
                "Show transparency dashboard",
            ]

        elif intent in ("application_procedure", "application_status"):
            is_followup = bool(active_topic and self._is_contextual_followup(clean_message))
            rule = (
                janadrishti_ai.search_rules(active_topic, allow_default=False)
                if is_followup
                else janadrishti_ai.search_rules(enriched_query, allow_default=False)
            )
            if not rule and active_topic:
                rule = janadrishti_ai.search_rules(active_topic, allow_default=False)

            if rule:
                meta_to_store["active_service_name"] = rule["service_name"]
                reply_text = self._format_service_guidance(rule, response_lang, clean_message)
                actions, matched_websites = self._build_service_actions(rule, response_lang, db=db)
                bootstrap_verified_baseline_knowledge(db, allow_external_embed=False)
                rag_check = retrieve_verified_evidence(
                    db, enriched_query, top_k=3, service_name=rule.get("service_name"), allow_external_embed=False
                )
                if rag_check.get("citations"):
                    sources.extend(rag_check["citations"])
                    evidence_status = rag_check.get("evidence_status")
                    evidence_limitations = rag_check.get("limitations")
                    conflicting_sources = bool(rag_check.get("conflicting_sources"))
                else:
                    evidence_status = "Verified supporting evidence"
                    sources.append({
                        "source_id": rule.get("service_code"),
                        "title": rule.get("source_title", rule["service_name"]),
                        "document_title": rule.get("source_title", rule["service_name"]),
                        "issuing_authority": rule.get("source_title", "Karnataka Sakala Services"),
                        "url": rule.get("source_url", rule.get("official_portal_url")),
                        "snippet": f"Sakala SLA: {rule.get('sla_days')} days | {rule.get('statutory_act')}",
                        "source_type": "sakala_rag",
                        "is_official": True,
                        "date": "2026-12-08",
                    })
                if intent == "application_status":
                    disclaimer = (
                        "Janadrishti does not directly connect to live Seva Sindhu or Sakala internal tracking databases. "
                        "Use the official Sakala/Nadakacheri portal link above with your GSC acknowledgment number to view live application status."
                    )
                    reply_text = f"{disclaimer}\n\n" + reply_text

                service_analysis = {
                    "service_name": rule["service_name"],
                    "department": rule["department"],
                    "sakala_deadline_days": rule["sla_days"],
                    "statutory_act": rule["statutory_act"],
                    "designated_officer": rule["designated_officer"],
                    "first_appellate": rule["first_appellate"],
                }
                followups = [
                    "What documents do I need?",
                    "Open the official website",
                    "Generate a delay grievance draft",
                ]
            else:
                # Try live search or Gemini for status/procedure outside local catalog
                if intent == "application_status":
                    reply_text = (
                        "I do not have direct live access to external government application status databases. "
                        "However, you can check your status directly on the official Karnataka tracking portals:\n\n"
                        "- **Sakala Applications (GSC Number):** [sakala.kar.nic.in](https://sakala.kar.nic.in/)\n"
                        "- **Nadakacheri Revenue Certificates:** [nadakacheri.karnataka.gov.in](https://nadakacheri.karnataka.gov.in/)\n"
                        "- **Seva Sindhu Services:** [sevasindhu.karnataka.gov.in](https://sevasindhu.karnataka.gov.in/)\n"
                        "- **Karnataka RTI Status:** [rtionline.karnataka.gov.in](https://rtionline.karnataka.gov.in/)"
                    )
                    actions = [
                        {"type": "open_external_url", "label": "Track on Sakala", "url": "https://sakala.kar.nic.in/", "requires_confirmation": False, "is_official": True},
                        {"type": "open_external_url", "label": "Track on Nadakacheri", "url": "https://nadakacheri.karnataka.gov.in/", "requires_confirmation": False, "is_official": True},
                    ]
                    followups = ["Generate an RTI for status update", "Draft a Sakala delay appeal"]

        elif intent in ("grievance_request", "rti_request"):
            prev_grvs = db.query(Grievance).filter(Grievance.user_id == user.id).count()
            routing_recommendation = recommend_grievance_route(
                db,
                query=enriched_query,
                extracted=extracted_entities,
                previous_grievances_count=prev_grvs,
            )
            analysis = janadrishti_ai.classify_intent(enriched_query)
            if intent == "rti_request":
                analysis["suggested_action"] = "RTI"
            elif routing_recommendation.get("recommended_mechanism"):
                mech = routing_recommendation["recommended_mechanism"]
                if mech in {"SAKALA_APPEAL", "IPGRS", "RTI", "LOKAYUKTA"}:
                    analysis["suggested_action"] = mech
            action_type = analysis.get("suggested_action", "IPGRS")
            rule = janadrishti_ai.search_rules(enriched_query, allow_default=False)

            # Match DB Service record so frontend composer can save it seamlessly
            db_service = None
            if analysis.get("service_name_en"):
                db_service = db.query(Service).filter(Service.service_name.like(f"%{analysis['service_name_en']}%")).first()

            drafts = janadrishti_ai.generate_letter(clean_message, analysis, action_type, citizen)
            letter_key = "generated_letter_kn" if response_lang == "kn" else "generated_letter_en"
            draft_text = drafts.get(letter_key) or drafts.get("generated_letter_en", "")

            svc_name = db_service.service_name if db_service else (analysis.get("service_name_en") or "Unverified Government Service")
            dept_name = db_service.department if db_service else (analysis.get("department_name_en") or "Government of Karnataka")
            sla_days = db_service.sakala_deadline_days if db_service else analysis.get("sla_days")
            meta_to_store["active_service_name"] = svc_name

            entitlement_text = (
                f"Entitled to delivery within {sla_days} days under Karnataka Sakala Services Act, 2011."
                if sla_days is not None
                else "Verified Sakala statutory deadline unavailable for this service; please confirm the service rule on https://sakala.kar.nic.in/."
            )
            service_analysis = {
                "service_id": db_service.service_id if db_service else None,
                "service_name": svc_name,
                "department": dept_name,
                "sakala_deadline_days": sla_days,
                "entitlement": entitlement_text,
                "suggested_action": action_type,
                "action_reason": analysis.get("action_reason_kn" if response_lang == "kn" else "action_reason_en", ""),
                "suggested_title": analysis.get("suggested_letter_title_kn" if response_lang == "kn" else "suggested_letter_title_en", ""),
            }
            generated_draft = {
                "action_type": action_type,
                "letter_en": drafts.get("generated_letter_en", ""),
                "letter_kn": drafts.get("generated_letter_kn", ""),
                "selected_letter": draft_text,
            }

            sla_display_kn = f"{sla_days} ದಿನಗಳು" if sla_days is not None else "ದೃಢೀಕರಿಸಲಾಗಿಲ್ಲ (ಅಧಿಕೃತ ಸಕಾಲ ಪೋರ್ಟಲ್ ಪರಿಶೀಲಿಸಿ)"
            sla_display_en = f"{sla_days} working days" if sla_days is not None else "Not verified (check official Sakala portal)"
            if response_lang == "kn":
                reply_text = (
                    f"ನಿಮ್ಮ ಸಮಸ್ಯೆಯನ್ನು **{svc_name}** ({dept_name}) ಅಡಿಯಲ್ಲಿ ವಿಶ್ಲೇಷಿಸಲಾಗಿದೆ.\n\n"
                    f"- **ಸಕಾಲ ಗಡುವು:** {sla_display_kn}\n"
                    f"- **ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ:** `{action_type}` — {service_analysis['action_reason']}\n\n"
                    f"ಬಲಭಾಗದ ಅರ್ಜಿ ಡ್ರಾಫ್ಟ್ ಬಿಲ್ಡರ್‌ನಲ್ಲಿ ಸಿದ್ಧಪಡಿಸಿದ ಅರ್ಜಿಯನ್ನು ಪರಿಶೀಲಿಸಿ, ತಿದ್ದುಪಡಿ ಮಾಡಿ ಮತ್ತು ಅಧಿಕೃತ ಪೋರ್ಟಲ್‌ನಲ್ಲಿ ಸಲ್ಲಿಸಿ (ಜನದೃಷ್ಟಿ ಸ್ವಯಂಚಾಲಿತವಾಗಿ ಅರ್ಜಿ ಸಲ್ಲಿಸುವುದಿಲ್ಲ)."
                )
            else:
                reply_text = (
                    f"I have analyzed your issue under **{svc_name}** ({dept_name}).\n\n"
                    f"- **Sakala SLA Deadline:** {sla_display_en}\n"
                    f"- **Recommended Escalation:** `{action_type}` — {service_analysis['action_reason']}\n\n"
                    f"I have prepared a ready-to-review draft in the **Petition Draft Builder** on the right. "
                    f"Please verify your details before saving or submitting on the official portal (Janadrishti never submits external petitions without your explicit action)."
                )

            if rule:
                evidence_status = "Verified supporting evidence"
                sla_snip = f"SLA: {sla_days} days" if sla_days is not None else "SLA: verify officially"
                sources.append({
                    "source_id": rule.get("service_code"),
                    "title": rule.get("source_title", svc_name),
                    "document_title": rule.get("source_title", svc_name),
                    "url": rule.get("source_url", "https://sakala.kar.nic.in/"),
                    "snippet": f"Designated Officer: {rule.get('designated_officer')} | {sla_snip}",
                    "source_type": "sakala_rag",
                    "is_official": True,
                    "date": "2026-12-08",
                })
            else:
                evidence_status = "Limited supporting evidence"
                evidence_limitations = "No specific Sakala service catalog entry matched automatically; draft uses general statutory template."
            actions = [
                {
                    "type": "open_external_url",
                    "label": "Open Karnataka RTI Portal" if action_type == "RTI" else "Open Janaspandana / iPGRS",
                    "url": "https://rtionline.karnataka.gov.in/" if action_type == "RTI" else "https://ipgrs.karnataka.gov.in/",
                    "requires_confirmation": False,
                    "is_official": True,
                },
                {
                    "type": "navigate_internal",
                    "label": "View My Grievances",
                    "route": "/citizen/grievances",
                    "requires_confirmation": False,
                },
            ]
            followups = [
                "Switch draft to RTI Section 6(1)",
                "Show required documents for this service",
                "Open Sakala portal",
            ]

        elif intent == "transparency_query":
            rows = db.query(TransparencyIndex).order_by(TransparencyIndex.risk_score.desc()).limit(5).all()
            if rows:
                table_lines = "\n".join(
                    f"| {r.office_name} | {r.service_name} | {r.breach_rate}% | {r.digitization_gap}% | **{r.risk_score}** |"
                    for r in rows
                )
                reply_text = (
                    "### Transparency Risk Index — Top Priority Offices *(Demonstration Dataset)*\n\n"
                    "| Office Name | Service | Breach Rate | Digitization Gap | Risk Score |\n"
                    "| :--- | :--- | :---: | :---: | :---: |\n"
                    f"{table_lines}\n\n"
                    "> **Transparency Note:** Scores shown are computed from Janadrishti's seeded demonstration dataset combining SLA breach rates, complaint density, and digitization gaps."
                )
            else:
                reply_text = "No transparency index records are currently loaded in the database."
            actions = [
                {"type": "navigate_internal", "label": "Open Aggregate Transparency View", "route": "/citizen/transparency", "requires_confirmation": False}
            ]
            followups = ["Which property applications exceeded 15 days?", "Open my Janadrishti dashboard"]

        # 4. General knowledge, Governance queries, or unclassified procedure queries -> Hybrid RAG (gov only) + Gemini LLM + Tool Calling + Web Search!
        if not reply_text:
            janadrishti_ai.refresh_if_env_updated()
            ws_results: List[Dict[str, Any]] = []
            is_gov_context = intent in ("governance_query", "application_procedure", "application_status", "grievance_request", "rti_request")
            should_search = use_web_search and (needs_live_search(clean_message) or intent == "governance_query")

            rag_retrieval: Optional[Dict[str, Any]] = None
            if is_gov_context:
                bootstrap_verified_baseline_knowledge(db, allow_external_embed=False)
                rag_retrieval = retrieve_verified_evidence(
                    db,
                    enriched_query,
                    top_k=5,
                    mode="hybrid",
                    allow_external_embed=bool(janadrishti_ai.has_api),
                )
                evidence_status = rag_retrieval.get("evidence_status")
                evidence_limitations = rag_retrieval.get("limitations")
                conflicting_sources = bool(rag_retrieval.get("conflicting_sources"))

            if janadrishti_ai.has_api:
                try:
                    tool_executor = self._build_tool_executor(
                        db=db,
                        user=user,
                        lang=response_lang,
                        citizen_details=citizen,
                        use_web_search=use_web_search,
                    )
                    if explicit_ai_lang and explicit_ai_lang.lower() not in ("auto", "en", "english", "kn", "kannada"):
                        lang_instruction = f"Respond naturally and accurately in {explicit_ai_lang}."
                    elif response_lang == "kn" or detected_lang == "kn":
                        lang_instruction = "Respond naturally in Kannada (ಕನ್ನಡ)."
                    elif detected_lang == "kn-latn":
                        lang_instruction = "The user used transliterated Kannada (Kanglish). Respond clearly in helpful English with Kannada key terms where useful."
                    elif response_lang and response_lang not in ("en", "kn", "auto"):
                        lang_instruction = f"Respond naturally in the user's selected interface language code '{response_lang}' (with accurate native script)."
                    else:
                        lang_instruction = "Respond clearly in English."

                    rag_rule = janadrishti_ai.search_rules(enriched_query, allow_default=False)
                    rag_note = ""
                    if is_gov_context and rag_retrieval and rag_retrieval.get("results"):
                        chunk_blocks = "\n\n".join(
                            f"[{r['cite_label']}] Doc: {r['document_title']} | Issuing Authority: {r['issuing_authority']} | "
                            f"Effective Date: {r.get('effective_date') or 'N/A'} | Section: {r.get('section_or_clause') or 'Overview'} | Page: {r.get('page_number') or 'N/A'}\n"
                            f"Excerpt: {r['chunk_text'][:1100]}"
                            for r in rag_retrieval["results"]
                        )
                        rag_note = (
                            f"\nVERIFIED GOVERNMENT EVIDENCE CHUNKS (Evidence Status: {evidence_status}):\n"
                            f"{chunk_blocks}\n"
                            f"GROUNDING RULES:\n"
                            f"1. Clearly distinguish Verified Facts (cite inline as [CITE-1], [CITE-2]), General Explanations, Unverified/Missing Information, and Recommendations.\n"
                            f"2. ONLY cite [CITE-N] labels present above. Never invent documents, sections, page numbers, SLA days, fees, or compensation rates.\n"
                            + (f"3. CONFLICT ALERT: {evidence_limitations}\n" if conflicting_sources else "")
                        )
                    elif is_gov_context:
                        rag_note = (
                            "\nVERIFIED EVIDENCE STATUS: Verified information unavailable in the local official document store.\n"
                            "STRICT ANTI-FABRICATION RULE: Do NOT guess any Sakala deadline (never default to 15 days), fee amount, compensation rate, or statutory citation. Explicitly explain what rule could not be verified and direct the citizen to official Karnataka portals."
                        )
                    elif rag_rule:
                        rag_note = f"\nGrounded Sakala Context (use if relevant):\n{json.dumps(rag_rule, ensure_ascii=False)}"

                    prompt = (
                        f"User language guidance: {lang_instruction}\n"
                        f"Detected intent: {intent}\n"
                        f"{rag_note}\n\n"
                        f"User message:\n{clean_message}"
                    )
                    gemini_res = janadrishti_ai.run_tool_chat(
                        prompt=prompt,
                        history=history,
                        function_declarations=_get_tool_declarations(),
                        tool_executor=tool_executor,
                        enable_google_search=should_search and settings.ENABLE_GEMINI_WEB_SEARCH,
                        system_instruction=CORE_SYSTEM_INSTRUCTION,
                    )
                    reply_text = gemini_res.get("text", "").strip()
                    ai_provider = "gemini"

                    if is_gov_context and rag_retrieval and rag_retrieval.get("citations"):
                        val_out = validate_response_citations(reply_text, rag_retrieval["citations"])
                        reply_text = val_out["cleaned_text"]
                        sources.extend(val_out["validated_citations"])

                    for gs in gemini_res.get("grounding_sources", []):
                        sources.append(gs)
                        web_search_used = True
                        web_search_status = "ok"

                    # Surface website/internal actions if Gemini invoked tools
                    for executed in gemini_res.get("executed_tools", []):
                        tname = executed["name"]
                        tres = executed.get("result") or {}
                        if tname in ("find_official_website", "navigate_external_website") and tres.get("found"):
                            site = tres["website"]
                            matched_websites.append(site)
                            actions.append({
                                "type": "open_external_url",
                                "label": f"Open {site['website_name']}",
                                "url": site["verified_url"],
                                "requires_confirmation": False,
                                "is_official": site.get("is_official", True),
                                "verification_status": site.get("verification_status"),
                            })
                        elif tname == "navigate_internal_page" and tres.get("allowed"):
                            actions.append({
                                "type": "navigate_internal",
                                "label": tres.get("label_en", "Open Page"),
                                "route": tres["route"],
                                "requires_confirmation": False,
                            })
                        elif tname == "search_web" and tres.get("available"):
                            web_search_used = True
                            web_search_status = tres.get("status", "ok")
                            for r in tres.get("results", []):
                                sources.append(r)

                except Exception as exc:
                    logger.warning(f"Gemini chat failed, falling back honestly: {type(exc).__name__}")
                    ai_provider = "gemini_error_fallback"
                    disclaimer = (
                        "Live Gemini LLM request could not be completed at the moment. "
                        "Showing verified retrieved evidence / local knowledge where available."
                    )

            # Offline / API-unavailable transparent handling
            if not reply_text:
                if is_gov_context and rag_retrieval and rag_retrieval.get("results"):
                    excerpts_md = "\n\n".join(
                        f"- **[{r['doc_code']}] {r['document_title']}** ({r['issuing_authority']}, Effective: {r.get('effective_date') or 'N/A'}, Section: {r.get('section_or_clause') or 'Overview'}):\n  {r['excerpt']}"
                        for r in rag_retrieval["results"][:3]
                    )
                    sources.extend(rag_retrieval["citations"][:3])
                    status_notice = (
                        "Live Gemini LLM synthesis is offline right now; displaying verified excerpts retrieved directly from Janadrishti's official knowledge base:"
                        if not janadrishti_ai.has_api
                        else "Live Gemini synthesis encountered a temporary error; displaying verified excerpts retrieved directly from Janadrishti's official knowledge base:"
                    )
                    disclaimer = disclaimer or status_notice
                    conflict_banner = f"\n\n> **Conflict Notice:** {evidence_limitations}" if conflicting_sources else ""
                    reply_text = (
                        f"### Verified Evidence Summary ({evidence_status})\n\n"
                        f"{excerpts_md}{conflict_banner}\n\n"
                        f"> **{status_notice}**"
                    )
                    for c in rag_retrieval["citations"][:2]:
                        if c.get("official_source_url"):
                            actions.append({
                                "type": "open_external_url",
                                "label": f"Open {c['document_title'][:36]}",
                                "url": c["official_source_url"],
                                "requires_confirmation": False,
                                "is_official": True,
                            })
                elif should_search and not web_search_used:
                    ws = search_public_web(clean_message)
                    web_search_used = ws.get("available", False)
                    web_search_status = ws.get("status", "unavailable")
                    ws_results = ws.get("results", [])
                    sources.extend(ws_results)

                if not reply_text and ws_results:
                    bullets = "\n".join(
                        f"- **{r['title']}** ({'Official' if r.get('is_official') else 'Unverified Web'}): {r.get('snippet', '')} — [{r['url']}]({r['url']})"
                        for r in ws_results
                    )
                    reply_text = (
                        f"Here are live search results retrieved for your query:\n\n{bullets}"
                    )
                elif not reply_text:
                    # Check if a local Sakala rule or website partially matches
                    gov_sites = resolve_website_candidates(enriched_query, db=db, include_general=False)[:2]
                    if gov_sites:
                        site = gov_sites[0][1]
                        matched_websites.append(site)
                        actions.append({
                            "type": "open_external_url",
                            "label": f"Open {site['website_name']}",
                            "url": site["verified_url"],
                            "requires_confirmation": False,
                            "is_official": site.get("is_official", True),
                        })
                        status_note = (
                            "Live Gemini LLM generation is currently offline (`GEMINI_API_KEY` not configured in `backend/.env`)."
                            if not janadrishti_ai.has_api
                            else f"Live Gemini API request could not complete right now ({janadrishti_ai.last_error or 'temporary network/quota issue'})."
                        )
                        reply_text = (
                            f"For **{site['website_name']}**, please refer to the verified official portal [{site['verified_url']}]({site['verified_url']}) "
                            f"({site['description']}).\n\n"
                            f"**Note:** {status_note}"
                        )
                    elif is_gov_context:
                        evidence_status = "Verified information unavailable"
                        evidence_limitations = (
                            "The applicable statutory rule or service deadline could not be verified in Janadrishti's verified knowledge base."
                        )
                        reply_text = (
                            f"### {evidence_status}\n\n"
                            f"I could not find a verified statutory rule, SLA deadline, or circular matching your exact query, "
                            f"and Janadrishti never guesses legal deadlines or compensation amounts.\n\n"
                            f"Please confirm the exact Karnataka government service/department name or check directly on the official **Sakala** ([https://sakala.kar.nic.in/](https://sakala.kar.nic.in/)) or **Seva Sindhu** ([https://sevasindhu.karnataka.gov.in/](https://sevasindhu.karnataka.gov.in/)) portals."
                        )
                        actions.extend([
                            {"type": "open_external_url", "label": "Open Official Sakala Portal", "url": "https://sakala.kar.nic.in/", "requires_confirmation": False, "is_official": True},
                            {"type": "open_external_url", "label": "Open Seva Sindhu Portal", "url": "https://sevasindhu.karnataka.gov.in/", "requires_confirmation": False, "is_official": True},
                        ])
                    else:
                        if not janadrishti_ai.has_api:
                            web_search_status = "unavailable" if should_search else web_search_status
                            reply_text = (
                                "I am running in **offline grounded mode** because `GEMINI_API_KEY` is not configured in the backend environment"
                                + (" and live web search is unavailable." if should_search else ".")
                                + "\n\nWhile live general-knowledge generation requires a configured Gemini API key, I can currently assist you immediately with:\n"
                                "- **Karnataka Governance & Sakala Procedures** (e.g., *How do I apply for an income certificate?*)\n"
                                "- **Verified Government Portal Navigation** (e.g., *Open Seva Sindhu*, *Open DigiLocker*, *Open RBI*)\n"
                                "- **Drafting Grievances & RTI Applications** under Sakala Act 2011 / RTI Act 2005\n"
                                "- **Transparency Risk Index & File-Movement Analytics**"
                            )
                        else:
                            reply_text = (
                                "I encountered a temporary error reaching the Gemini model and live search did not return instant results. "
                                "Please try again shortly or ask about a Karnataka government service or verified portal."
                            )
                followups = [
                    "How do I apply for an income certificate?",
                    "Open Seva Sindhu",
                    "Show transparency index",
                ]

        if not followups:
            followups = [
                "What documents are required?",
                "How do I track a Sakala application?",
                "Open my Janadrishti dashboard",
            ]

        reply_text = sanitize_ai_output(reply_text)
        self._save_turn(
            db=db,
            conv=conv,
            user_text=clean_message,
            assistant_text=reply_text,
            intent=intent,
            language=response_lang,
            sources=sources,
            actions=actions,
            followups=followups,
            metadata=meta_to_store,
        )

        return {
            "conversation_id": conv.conversation_id,
            "message": reply_text,
            "intent": intent,
            "language": response_lang,
            "sources": sources,
            "actions": actions,
            "suggested_followups": followups,
            "service_analysis": service_analysis,
            "generated_draft": generated_draft,
            "matched_websites": matched_websites,
            "web_search_used": web_search_used,
            "web_search_status": web_search_status,
            "ai_provider": ai_provider,
            "disclaimer": disclaimer,
            "evidence_status": evidence_status,
            "evidence_limitations": evidence_limitations,
            "conflicting_sources": conflicting_sources,
            "routing_recommendation": routing_recommendation,
        }

    def _save_turn(
        self,
        db: Session,
        conv: Conversation,
        user_text: str,
        assistant_text: str,
        intent: str,
        language: str,
        sources: List[Dict[str, Any]],
        actions: List[Dict[str, Any]],
        followups: List[str],
        metadata: Optional[Dict[str, Any]],
    ) -> None:
        # Update default title on first real message
        if conv.title == "New Conversation" and user_text:
            conv.title = user_text.strip()[:80]
        conv.language = language

        user_msg = ConversationMessage(
            conversation_id=conv.conversation_id,
            role="user",
            content=user_text,
            intent=intent,
            language=language,
        )
        assistant_msg = ConversationMessage(
            conversation_id=conv.conversation_id,
            role="assistant",
            content=assistant_text,
            intent=intent,
            language=language,
            sources_json=json.dumps(sources, ensure_ascii=False),
            actions_json=json.dumps(actions, ensure_ascii=False),
            followups_json=json.dumps(followups, ensure_ascii=False),
            metadata_json=json.dumps(metadata or {}, ensure_ascii=False),
        )
        db.add_all([user_msg, assistant_msg])
        db.add(conv)
        db.commit()


assistant_service = JanadrishtiAssistantService()
