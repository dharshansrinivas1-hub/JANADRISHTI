"""Phase 9 Language Capability Matrix, Citizen Privacy Dashboard, Retention & Incident Readiness Router."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.ai.language import get_language_capabilities
from app.auth.utils import get_admin_user, get_citizen_user
from app.database import get_db
from app.models import AuditLog, ConsentRecord, Conversation, PrivacyRequest, SecurityIncidentRecord, User
from app.privacy.privacy_service import (
    CONSENT_PURPOSES,
    create_privacy_request,
    ensure_default_retention_policies,
    export_citizen_personal_data,
    propagate_consent_withdrawal,
    run_retention_dry_run,
)
from app.security import enforce_rate_limit

router = APIRouter(tags=["Language Capabilities & Privacy Governance"])


class PrivacyRequestCreate(BaseModel):
    request_type: str = Field(..., pattern="^(DATA_EXPORT|ACCOUNT_DELETION|DATA_CORRECTION)$")
    reason: Optional[str] = Field(None, max_length=1000)


class SecurityIncidentCreate(BaseModel):
    severity: str = Field("MEDIUM", pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    category: str = Field(..., min_length=3, max_length=80)
    summary: str = Field(..., min_length=5, max_length=2000)
    affected_scope: str = Field(..., min_length=3, max_length=200)
    containment_actions: Optional[str] = Field(None, max_length=2000)


@router.get("/languages/capabilities")
def list_language_capabilities(code: Optional[str] = Query(None)):
    """Public 25-language capability registry distinguishing implemented, provider-dependent, experimental & unavailable features."""
    res = get_language_capabilities(code)
    if code and res is None:
        raise HTTPException(status_code=404, detail=f"Language '{code}' is not in the 25-language registry.")
    return {
        "total_languages": 25 if not code else 1,
        "primary_jurisdiction_language": "kn",
        "capabilities": res,
    }


@router.get("/privacy/citizen/summary", dependencies=[Depends(enforce_rate_limit)])
def citizen_privacy_summary(
    citizen: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    """Citizen Privacy Dashboard summary — strictly isolated to authenticated citizen."""
    consents = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == citizen.id)
        .order_by(ConsentRecord.consent_id.desc())
        .all()
    )
    conv_count = db.query(Conversation).filter(Conversation.user_id == citizen.id).count()
    reqs = (
        db.query(PrivacyRequest)
        .filter(PrivacyRequest.user_id == citizen.id)
        .order_by(PrivacyRequest.request_id.desc())
        .all()
    )
    return {
        "profile": {
            "id": citizen.id,
            "name": citizen.name,
            "email": citizen.email,
            "language_preference": citizen.language_preference,
            "created_at": citizen.created_at.isoformat() if citizen.created_at else None,
        },
        "consent_purposes": list(CONSENT_PURPOSES.values()),
        "consents": [
            {
                "consent_id": c.consent_id,
                "purpose": c.purpose,
                "consent_version": c.consent_version,
                "granted": bool(c.granted),
                "granted_at": c.granted_at.isoformat() if c.granted_at else None,
                "withdrawn_at": c.withdrawn_at.isoformat() if c.withdrawn_at else None,
            }
            for c in consents
        ],
        "conversations_count": conv_count,
        "privacy_requests": [
            {
                "request_id": r.request_id,
                "request_uuid": r.request_uuid,
                "request_type": r.request_type,
                "status": r.status,
                "requested_at": r.requested_at.isoformat() if r.requested_at else None,
                "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
            }
            for r in reqs
        ],
        "privacy_notice": (
            "Janadrishti processes your personal details strictly to provide Sakala deadline checks, complaint/RTI drafting, "
            "and personal tracking. Optional governance analytics, ML training, voice input, and external AI synthesis are separately "
            "controlled and never required to use core citizen features. Raw voice audio is never stored on the server."
        ),
    }


@router.get("/privacy/citizen/export", dependencies=[Depends(enforce_rate_limit)])
def citizen_export_personal_data(
    citizen: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    """Download authenticated citizen's own personal data bundle in JSON."""
    return export_citizen_personal_data(db, citizen)


@router.post("/privacy/citizen/requests", dependencies=[Depends(enforce_rate_limit)])
def citizen_submit_privacy_request(
    payload: PrivacyRequestCreate,
    citizen: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    try:
        return create_privacy_request(db, user=citizen, request_type=payload.request_type, reason=payload.reason)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/privacy/citizen/consents/{consent_id}/withdraw-propagate", dependencies=[Depends(enforce_rate_limit)])
def citizen_withdraw_and_propagate(
    consent_id: int,
    citizen: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    """Withdraw a specific citizen consent and propagate exclusions across grievances, caches & ML impact review."""
    rec = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.consent_id == consent_id, ConsentRecord.user_id == citizen.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Consent record not found.")
    rec.granted = False
    rec.withdrawn_at = datetime.now(timezone.utc)
    db.commit()
    return propagate_consent_withdrawal(db, user_id=citizen.id, purpose=rec.purpose)


@router.delete("/privacy/citizen/conversations/{conversation_id}", dependencies=[Depends(enforce_rate_limit)])
def citizen_delete_own_conversation(
    conversation_id: str,
    citizen: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    """Immediate deletion of citizen's own AI conversation history (strict IDOR owner guard)."""
    conv = (
        db.query(Conversation)
        .filter(Conversation.conversation_id == conversation_id, Conversation.user_id == citizen.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found or access denied.")
    db.delete(conv)
    db.add(AuditLog(user_id=citizen.id, action=f"CITIZEN_CONVERSATION_DELETED:{conversation_id[:16]}"))
    db.commit()
    return {"deleted": True, "conversation_id": conversation_id}


@router.get("/privacy/admin/retention-policies", dependencies=[Depends(enforce_rate_limit)])
def admin_list_retention_policies(
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    rows = ensure_default_retention_policies(db)
    return {
        "policies": [
            {
                "policy_id": p.policy_id,
                "category_code": p.category_code,
                "category_name": p.category_name,
                "retention_days": p.retention_days,
                "deletion_method": p.deletion_method,
                "policy_basis": p.policy_basis,
                "auto_delete_enabled": bool(p.auto_delete_enabled),
                "last_dry_run_at": p.last_dry_run_at.isoformat() if p.last_dry_run_at else None,
            }
            for p in rows
        ]
    }


@router.post("/privacy/admin/retention-dry-run", dependencies=[Depends(enforce_rate_limit)])
def admin_run_retention_dry_run(
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    return run_retention_dry_run(db, actor_id=admin.id)


@router.get("/privacy/admin/incidents", dependencies=[Depends(enforce_rate_limit)])
def admin_list_security_incidents(
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    rows = db.query(SecurityIncidentRecord).order_by(SecurityIncidentRecord.incident_id.desc()).all()
    return {
        "incidents": [
            {
                "incident_id": r.incident_id,
                "incident_code": r.incident_code,
                "severity": r.severity,
                "category": r.category,
                "summary": r.summary,
                "affected_scope": r.affected_scope,
                "status": r.status,
                "containment_actions": r.containment_actions,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.post("/privacy/admin/incidents", dependencies=[Depends(enforce_rate_limit)])
def admin_log_security_incident(
    payload: SecurityIncidentCreate,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    code = f"INC-{uuid.uuid4().hex[:8].upper()}"
    row = SecurityIncidentRecord(
        incident_code=code,
        severity=payload.severity,
        category=payload.category,
        summary=payload.summary,
        affected_scope=payload.affected_scope,
        status="OPEN",
        containment_actions=payload.containment_actions,
        reported_by=admin.id,
    )
    db.add(row)
    db.add(AuditLog(user_id=admin.id, action=f"SECURITY_INCIDENT_LOGGED:{code}:{payload.severity}"))
    db.commit()
    db.refresh(row)
    return {"incident_id": row.incident_id, "incident_code": row.incident_code, "status": row.status}


@router.get("/privacy/admin/ai-resilience", dependencies=[Depends(enforce_rate_limit)])
def admin_get_ai_resilience_status(
    admin: User = Depends(get_admin_user),
):
    """Expose Gemini provider circuit-breaker & fallback telemetry cleanly without secrets."""
    return janadrishti_ai.get_resilience_status()
