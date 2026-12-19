"""Phase 9 Privacy, Multilingual PII Redaction, DPDP Consent Propagation, Retention & Disclosure Guard."""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.governance.assessment import invalidate_cross_module_cache
from app.models import (
    AuditLog,
    ConsentRecord,
    Conversation,
    ConversationMessage,
    GovernanceReportRecord,
    Grievance,
    KnowledgeDocument,
    MLModelRegistry,
    PrivacyRequest,
    RetentionPolicy,
    RevokedToken,
    RtiRequest,
    SecurityIncidentRecord,
    ServiceApplication,
    User,
)

SMALL_SAMPLE_MIN_COHORT = 5

CONSENT_PURPOSES: Dict[str, Dict[str, Any]] = {
    "MODULE_B_ANONYMIZED_ANALYTICS": {
        "purpose": "MODULE_B_ANONYMIZED_ANALYTICS",
        "title": "Anonymized Governance Analytics",
        "description": "Allow anonymized statistical inclusion of your grievance categories and delay patterns in aggregate transparency analytics. Personal identifiers and raw narratives are excluded.",
        "optional": True,
        "required_for_core_service": False,
        "version": "v1.1",
    },
    "ML_MODEL_TRAINING": {
        "purpose": "ML_MODEL_TRAINING",
        "title": "ML Classifier Training Contribution",
        "description": "Allow PII-redacted grievance text to improve supervised complaint categorization models. Withdrawing consent excludes future training; previously trained models are flagged for administrative impact review.",
        "optional": True,
        "required_for_core_service": False,
        "version": "v1.1",
    },
    "OPTIONAL_VOICE_PROCESSING": {
        "purpose": "OPTIONAL_VOICE_PROCESSING",
        "title": "Optional Browser Voice Assistance",
        "description": "Enable browser-native microphone speech recognition (processed by your browser's speech engine; raw audio is never stored by Janadrishti). Text input remains fully available without this consent.",
        "optional": True,
        "required_for_core_service": False,
        "version": "v1.0",
    },
    "OPTIONAL_EXTERNAL_AI": {
        "purpose": "OPTIONAL_EXTERNAL_AI",
        "title": "External Gemini AI Synthesis",
        "description": "Allow PII-minimized prompts to be processed by Google Gemini for general conversational synthesis. Core Sakala deadline checks, portal registry, and deterministic drafting remain usable offline.",
        "optional": True,
        "required_for_core_service": False,
        "version": "v1.0",
    },
}

DEFAULT_RETENTION_POLICIES: List[Dict[str, Any]] = [
    {
        "category_code": "PRIVATE_DRAFTS",
        "category_name": "Unsubmitted Citizen Grievance & RTI Drafts",
        "retention_days": 180,
        "deletion_method": "CITIZEN_DELETE_OR_EXPIRE_DRAFT",
        "policy_basis": "Internal prototype minimization policy; citizens may delete drafts at any time.",
    },
    {
        "category_code": "CONVERSATION_HISTORY",
        "category_name": "Citizen AI Assistant Conversations",
        "retention_days": 90,
        "deletion_method": "CASCADE_DELETE_MESSAGES",
        "policy_basis": "Minimization of conversational logs; citizen-initiated deletion supported immediately.",
    },
    {
        "category_code": "TEMP_UPLOADS",
        "category_name": "Staged Dataset & Document Uploads",
        "retention_days": 14,
        "deletion_method": "PURGE_STAGED_FILES",
        "policy_basis": "Short-lived staging buffer before admin confirmation or rejection.",
    },
    {
        "category_code": "VOICE_RECORDINGS",
        "category_name": "Raw Voice Audio Recordings",
        "retention_days": 0,
        "deletion_method": "NOT_STORED_EPHEMERAL_MEMORY",
        "policy_basis": "Zero server-side raw audio retention by default; browser-only transient speech capture.",
    },
    {
        "category_code": "GENERATED_REPORTS",
        "category_name": "Exported Governance Report Metadata",
        "retention_days": 365,
        "deletion_method": "METADATA_ARCHIVE",
        "policy_basis": "Auditability of oversight exports; previously downloaded local copies cannot be recalled.",
    },
    {
        "category_code": "EXPIRED_SESSIONS",
        "category_name": "Expired In-Memory Assistant Filter Sessions",
        "retention_days": 1,
        "deletion_method": "MEMORY_EVICTION",
        "policy_basis": "Ephemeral session state cleared on reset or process restart.",
    },
    {
        "category_code": "REVOKED_TOKENS",
        "category_name": "Revoked JWT Blocklist Entries",
        "retention_days": 7,
        "deletion_method": "PURGE_PAST_JWT_EXPIRY",
        "policy_basis": "Retained only until original token expiration window lapses.",
    },
    {
        "category_code": "AUDIT_LOGS",
        "category_name": "Security & Administrative Audit Logs",
        "retention_days": 365,
        "deletion_method": "ARCHIVE_NO_PII",
        "policy_basis": "Security accountability without storing passwords, tokens, or raw citizen narratives.",
    },
    {
        "category_code": "SYNTHETIC_DATASETS",
        "category_name": "Synthetic Demonstration & Benchmark Datasets",
        "retention_days": 365,
        "deletion_method": "ADMIN_EXPLICIT_RESET",
        "policy_basis": "Reproducible academic evaluation baseline; clearly separated from live data.",
    },
    {
        "category_code": "SUPERSEDED_KB_DOCS",
        "category_name": "Superseded / Archived Knowledge Base Documents",
        "retention_days": 730,
        "deletion_method": "ARCHIVE_EXCLUDED_FROM_RAG",
        "policy_basis": "Retained for historical legal traceability while excluded from active RAG retrieval.",
    },
    {
        "category_code": "DATABASE_BACKUPS",
        "category_name": "Local Pre-Migration SQLite Backups",
        "retention_days": 90,
        "deletion_method": "MANUAL_OPERATOR_ROTATION",
        "policy_basis": "Recovery checkpoints created prior to schema upgrades; restricted filesystem access.",
    },
]

# Multilingual PII redaction patterns (preserves statutory numbers like "Section 6(1)" and "2011")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
_AADHAAR_RE = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_GSC_REF_RE = re.compile(r"\b(?:GSC|SAK|RTI|APP|ACK)[-/]?(?=[A-Z0-9-]*\d)[A-Z0-9-]{4,20}\b", re.IGNORECASE)
_LABELED_NAME_RE = re.compile(
    r"(?:Applicant\s*Name|Citizen\s*Name|My\s*name\s*is|ಹೆಸರು|नाम)\s*[:\-]?\s*([^\n,;]{2,45})",
    re.IGNORECASE,
)
_LABELED_ADDR_RE = re.compile(
    r"(?:Address|Residence|ವಿಳಾಸ|पता)\s*[:\-]?\s*([^\n]{5,120})",
    re.IGNORECASE,
)


def redact_multilingual_pii(text: str, *, pseudonymize_refs: bool = True) -> Tuple[str, Dict[str, int]]:
    """
    Redact or pseudonymize personal identifiers across English & Indian scripts.
    NOTE: Pseudonymized identifiers are NOT fully anonymous and retain residual re-identification risk.
    """
    if not text:
        return "", {"total_redactions": 0}

    counts: Dict[str, int] = {
        "emails": 0,
        "phones": 0,
        "aadhaar_like": 0,
        "pan_like": 0,
        "application_refs": 0,
        "names": 0,
        "addresses": 0,
    }
    out = text

    def _sub_count(pattern: re.Pattern, repl_str: str, key: str, s: str) -> str:
        n = 0
        def _fn(m):
            nonlocal n
            n += 1
            if pseudonymize_refs and key == "application_refs":
                tok = hashlib.sha256(m.group(0).encode("utf-8")).hexdigest()[:8].upper()
                return f"[PSEUDO_REF_{tok}]"
            return repl_str
        res = pattern.sub(_fn, s)
        counts[key] += n
        return res

    out = _sub_count(_EMAIL_RE, "[REDACTED_EMAIL]", "emails", out)
    out = _sub_count(_AADHAAR_RE, "[REDACTED_ID_12]", "aadhaar_like", out)
    out = _sub_count(_PHONE_RE, "[REDACTED_PHONE]", "phones", out)
    out = _sub_count(_PAN_RE, "[REDACTED_PAN]", "pan_like", out)
    out = _sub_count(_GSC_REF_RE, "[REDACTED_REF]", "application_refs", out)

    def _name_repl(m):
        counts["names"] += 1
        prefix = m.group(0).split(m.group(1))[0]
        return f"{prefix}[REDACTED_NAME]"

    def _addr_repl(m):
        counts["addresses"] += 1
        prefix = m.group(0).split(m.group(1))[0]
        return f"{prefix}[REDACTED_ADDRESS]"

    out = _LABELED_NAME_RE.sub(_name_repl, out)
    out = _LABELED_ADDR_RE.sub(_addr_repl, out)
    counts["total_redactions"] = sum(counts.values())
    return out, counts


def apply_small_sample_disclosure_guard(
    cell_counts: Dict[str, int],
    *,
    min_threshold: int = SMALL_SAMPLE_MIN_COHORT,
    include_total: bool = True,
) -> Dict[str, Any]:
    """
    Centralized small-sample disclosure protection with complementary suppression:
    If exactly ONE non-zero cell is suppressed (< min_threshold) and total is published,
    an attacker could recover it via differencing (total - sum(visible)).
    Therefore, apply secondary (complementary) suppression on the next smallest non-zero cell.
    """
    suppressed_keys: List[str] = []
    visible_non_zero: List[Tuple[str, int]] = []
    sanitized: Dict[str, Any] = {}

    for k, v in cell_counts.items():
        iv = int(v or 0)
        if 0 < iv < min_threshold:
            suppressed_keys.append(k)
            sanitized[k] = f"<{min_threshold} (suppressed)"
        else:
            sanitized[k] = iv
            if iv >= min_threshold:
                visible_non_zero.append((k, iv))

    complementary_suppressed: List[str] = []
    if include_total and len(suppressed_keys) == 1 and visible_non_zero:
        # Secondary suppression prevents single-cell differencing against published total
        visible_non_zero.sort(key=lambda pair: pair[1])
        sec_key = visible_non_zero[0][0]
        sanitized[sec_key] = "Suppressed (complementary)"
        complementary_suppressed.append(sec_key)

    total_val = sum(int(v or 0) for v in cell_counts.values())
    return {
        "cells": sanitized,
        "total": total_val if (include_total and (total_val == 0 or total_val >= min_threshold)) else f"<{min_threshold} (suppressed)",
        "min_threshold": min_threshold,
        "primary_suppressed": suppressed_keys,
        "complementary_suppressed": complementary_suppressed,
        "differencing_protected": True,
    }


def sanitize_external_ai_payload(
    text: str,
    *,
    source_classification: Optional[str] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Enforce external AI provider privacy boundary (Phase 9 Section 37):
    - Blocks AUTHORIZED_INTERNAL_GOVERNMENT confidential records from outbound external LLM calls.
    - Applies multilingual PII redaction before transmission.
    """
    src = (source_classification or "").strip().upper()
    if src == "AUTHORIZED_INTERNAL_GOVERNMENT":
        return (
            False,
            "",
            {
                "blocked": True,
                "reason": "Confidential AUTHORIZED_INTERNAL_GOVERNMENT records must not be transmitted to external AI providers.",
            },
        )
    cleaned, counts = redact_multilingual_pii(text or "")
    return True, cleaned, {"blocked": False, "redactions": counts}


def propagate_consent_withdrawal(
    db: Session,
    *,
    user_id: int,
    purpose: str,
) -> Dict[str, Any]:
    """
    Propagate citizen consent withdrawal across linked records, cross-module caches, and ML model impact registry.
    Honestly flags previously trained ML models for review instead of falsely claiming unlearning.
    """
    affected_grievances = 0
    if purpose in ("MODULE_B_ANONYMIZED_ANALYTICS", "ML_MODEL_TRAINING"):
        affected_grievances = (
            db.query(Grievance)
            .filter(Grievance.user_id == user_id)
            .update({"is_anonymized_consented": False, "consent_id": None})
        )

    invalidated_assessments = invalidate_cross_module_cache(
        db, reason=f"Citizen consent withdrawn ({purpose})", actor_id=user_id
    )

    impacted_models: List[str] = []
    if purpose == "ML_MODEL_TRAINING":
        active_models = (
            db.query(MLModelRegistry)
            .filter(
                MLModelRegistry.is_active == True,  # noqa: E712
                MLModelRegistry.source_classification == "CONSENTED_CITIZEN_DATA",
            )
            .all()
        )
        for m in active_models:
            m.consent_policy_note = (
                f"CONSENT_WITHDRAWAL_REVIEW_REQUIRED ({datetime.now(timezone.utc).isoformat()}): "
                f"Source withdrawal recorded; retrain or retire model — deleting rows does not unlearn existing weights."
            )
            impacted_models.append(m.model_code)

    db.add(AuditLog(user_id=user_id, action=f"CONSENT_WITHDRAWAL_PROPAGATED:{purpose}:G={affected_grievances}:M={len(impacted_models)}"))
    db.commit()
    return {
        "purpose": purpose,
        "grievances_excluded": affected_grievances,
        "assessments_invalidated": invalidated_assessments,
        "impacted_ml_models_flagged": impacted_models,
        "unlearning_disclaimer": (
            "Withdrawing consent immediately excludes your records from future aggregations, assessments, and training datasets. "
            "Previously trained ML weights and previously downloaded local reports cannot be retroactively unlearned or recalled; "
            "flagged models are queued for administrative retraining/retirement review."
        ),
    }


def export_citizen_personal_data(db: Session, user: User) -> Dict[str, Any]:
    """Export all stored personal data belonging exclusively to the authenticated citizen."""
    apps = db.query(ServiceApplication).filter(ServiceApplication.user_id == user.id).all()
    grievances = db.query(Grievance).filter(Grievance.user_id == user.id).all()
    rtis = db.query(RtiRequest).filter(RtiRequest.user_id == user.id).all()
    consents = db.query(ConsentRecord).filter(ConsentRecord.user_id == user.id).all()
    convs = db.query(Conversation).filter(Conversation.user_id == user.id).all()
    reqs = db.query(PrivacyRequest).filter(PrivacyRequest.user_id == user.id).all()

    db.add(AuditLog(user_id=user.id, action="CITIZEN_PERSONAL_DATA_EXPORTED"))
    db.commit()

    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "notice": "Personal data export for your authenticated Janadrishti account. Password hashes and internal tokens are excluded.",
        "profile": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "language_preference": user.language_preference,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        },
        "consents": [
            {
                "consent_id": c.consent_id,
                "purpose": c.purpose,
                "consent_version": c.consent_version,
                "granted": c.granted,
                "granted_at": c.granted_at.isoformat() if c.granted_at else None,
                "withdrawn_at": c.withdrawn_at.isoformat() if c.withdrawn_at else None,
            }
            for c in consents
        ],
        "service_applications_count": len(apps),
        "service_applications": [
            {
                "application_id": a.application_id,
                "application_number": a.application_number,
                "service_name": a.service_name,
                "department": a.department,
                "submission_date": a.submission_date,
                "recorded_status": a.recorded_status,
            }
            for a in apps
        ],
        "grievances_count": len(grievances),
        "grievances": [
            {
                "grievance_id": g.grievance_id,
                "subject": g.subject,
                "department": g.department,
                "status": g.status,
                "is_anonymized_consented": g.is_anonymized_consented,
                "created_at": g.created_at.isoformat() if g.created_at else None,
            }
            for g in grievances
        ],
        "rti_requests_count": len(rtis),
        "rti_requests": [
            {
                "rti_id": r.rti_id,
                "subject": r.subject,
                "department": r.department,
                "status": r.status,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rtis
        ],
        "conversations_count": len(convs),
        "privacy_requests": [
            {
                "request_uuid": p.request_uuid,
                "request_type": p.request_type,
                "status": p.status,
                "requested_at": p.requested_at.isoformat() if p.requested_at else None,
            }
            for p in reqs
        ],
    }


def create_privacy_request(
    db: Session,
    *,
    user: User,
    request_type: str,
    reason: Optional[str] = None,
) -> Dict[str, Any]:
    req_type = (request_type or "").strip().upper()
    if req_type not in {"DATA_EXPORT", "ACCOUNT_DELETION", "DATA_CORRECTION"}:
        raise ValueError("Invalid request_type. Allowed: DATA_EXPORT, ACCOUNT_DELETION, DATA_CORRECTION.")

    req_uuid = f"PRV-{uuid.uuid4().hex[:10].upper()}"
    row = PrivacyRequest(
        request_uuid=req_uuid,
        user_id=user.id,
        request_type=req_type,
        status="COMPLETED" if req_type == "DATA_EXPORT" else "UNDER_REVIEW",
        details_json=json.dumps({"reason": reason or "", "initiated_by": "CITIZEN_SELF_SERVICE"}),
        resolved_at=datetime.now(timezone.utc) if req_type == "DATA_EXPORT" else None,
    )
    db.add(row)
    db.add(AuditLog(user_id=user.id, action=f"PRIVACY_REQUEST_CREATED:{req_type}:{req_uuid}"))
    db.commit()
    db.refresh(row)
    return {
        "request_id": row.request_id,
        "request_uuid": row.request_uuid,
        "request_type": row.request_type,
        "status": row.status,
        "requested_at": row.requested_at.isoformat() if row.requested_at else None,
        "resolution_note": (
            "Immediate export available via Citizen Privacy Dashboard."
            if req_type == "DATA_EXPORT"
            else "Account deletion / correction logged for verified review; required audit log integrity records are retained without personal narratives."
        ),
    }


def ensure_default_retention_policies(db: Session) -> List[RetentionPolicy]:
    existing = {p.category_code: p for p in db.query(RetentionPolicy).all()}
    added = False
    for spec in DEFAULT_RETENTION_POLICIES:
        if spec["category_code"] not in existing:
            db.add(RetentionPolicy(**spec, auto_delete_enabled=False))
            added = True
    if added:
        db.commit()
    return db.query(RetentionPolicy).order_by(RetentionPolicy.policy_id.asc()).all()


def run_retention_dry_run(db: Session, actor_id: Optional[int] = None) -> Dict[str, Any]:
    """Generate a non-destructive dry-run retention report across configured policies."""
    policies = ensure_default_retention_policies(db)
    now = datetime.now(timezone.utc)
    report_items: List[Dict[str, Any]] = []

    for p in policies:
        cutoff = now - timedelta(days=int(p.retention_days))
        eligible = 0
        if p.category_code == "PRIVATE_DRAFTS":
            eligible = db.query(Grievance).filter(Grievance.status == "Draft", Grievance.created_at < cutoff).count()
        elif p.category_code == "CONVERSATION_HISTORY":
            eligible = db.query(Conversation).filter(Conversation.updated_at < cutoff).count()
        elif p.category_code == "REVOKED_TOKENS":
            eligible = db.query(RevokedToken).filter(RevokedToken.revoked_at < cutoff).count()
        elif p.category_code == "GENERATED_REPORTS":
            eligible = db.query(GovernanceReportRecord).filter(GovernanceReportRecord.generated_at < cutoff).count()
        elif p.category_code == "SUPERSEDED_KB_DOCS":
            eligible = db.query(KnowledgeDocument).filter(
                KnowledgeDocument.verification_status.in_(["SUPERSEDED", "ARCHIVED"])
            ).count()
        elif p.category_code == "AUDIT_LOGS":
            eligible = db.query(AuditLog).filter(AuditLog.timestamp < cutoff).count()

        p.last_dry_run_at = now
        report_items.append({
            "category_code": p.category_code,
            "category_name": p.category_name,
            "retention_days": p.retention_days,
            "deletion_method": p.deletion_method,
            "eligible_records_for_action": eligible,
            "auto_delete_enabled": bool(p.auto_delete_enabled),
            "policy_basis": p.policy_basis,
        })

    if actor_id:
        db.add(AuditLog(user_id=actor_id, action="ADMIN_RETENTION_DRY_RUN_EXECUTED"))
    db.commit()
    return {
        "dry_run": True,
        "executed_at": now.isoformat(),
        "destructive_actions_performed": 0,
        "policies": report_items,
    }
