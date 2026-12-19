import json
from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import AuditLog, ConsentRecord, Grievance, Service, User
from app.schemas import (
    GrievanceCreate,
    GrievanceUpdate,
    GrievanceResponse,
    ComplaintAnalyzeRequest,
    ComplaintAnalyzeResponse,
    LetterGenerateRequest,
    LetterGenerateResponse,
    VALID_GRIEVANCE_STATUSES,
)
from app.auth.utils import get_citizen_user
from app.ai.gemini_client import janadrishti_ai
from app.security import anonymize_citizen_text

router = APIRouter(prefix="/grievances", tags=["Citizen Grievance Management"])


def _serialize_grievance(g: Grievance) -> GrievanceResponse:
    svc_name = g.service.service_name if g.service else None
    dept = g.department or (g.service.department if g.service else None)
    deadline_days = g.service.sakala_deadline_days if g.service else None
    try:
        sh = json.loads(g.status_history_json or "[]")
    except Exception:
        sh = []
    try:
        rh = json.loads(g.revision_history_json or "[]")
    except Exception:
        rh = []
    return GrievanceResponse(
        grievance_id=g.grievance_id,
        user_id=g.user_id,
        service_id=g.service_id,
        application_id=g.application_id,
        consent_id=g.consent_id,
        subject=g.subject,
        complaint_category=g.complaint_category,
        department=dept,
        recipient_authority=g.recipient_authority,
        document_language=g.document_language or "English",
        application_number=g.application_number,
        grievance_text=g.grievance_text,
        generated_complaint=g.generated_complaint,
        status=g.status,
        acknowledgment_number=g.acknowledgment_number,
        submitted_at=g.submitted_at,
        escalation_info=g.escalation_info,
        routing_mechanism=g.routing_mechanism,
        followup_notes=g.followup_notes,
        supporting_doc_refs=g.supporting_doc_refs,
        resolution_summary=g.resolution_summary,
        status_history=sh if isinstance(sh, list) else [],
        revision_history=rh if isinstance(rh, list) else [],
        is_anonymized_consented=bool(g.is_anonymized_consented),
        created_at=g.created_at,
        updated_at=g.updated_at,
        service_name=svc_name,
        sakala_deadline_days=deadline_days,
    )


@router.get("", response_model=List[GrievanceResponse])
def get_user_grievances(
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    grievances = (
        db.query(Grievance)
        .filter(Grievance.user_id == current_user.id)
        .order_by(Grievance.created_at.desc())
        .all()
    )
    return [_serialize_grievance(g) for g in grievances]


@router.post("", response_model=GrievanceResponse)
def create_grievance(
    grievance_in: GrievanceCreate,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    if grievance_in.status not in VALID_GRIEVANCE_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid grievance status: {grievance_in.status}")

    # Locally generated/saved complaints default to Draft unless user explicitly records Submitted with details
    status_val = grievance_in.status or "Draft"
    if status_val == "Submitted" and not (grievance_in.acknowledgment_number or grievance_in.submitted_at):
        status_val = "Draft"

    # Enforce record-level DPDP consent linkage: private drafts never become analytics records unless explicitly consented
    consented_flag = bool(grievance_in.is_anonymized_consented)
    active_consent = None
    if consented_flag:
        active_consent = (
            db.query(ConsentRecord)
            .filter(
                ConsentRecord.user_id == current_user.id,
                ConsentRecord.purpose == "MODULE_B_ANONYMIZED_ANALYTICS",
                ConsentRecord.granted.is_(True),
            )
            .first()
        )
        if not active_consent:
            active_consent = ConsentRecord(
                user_id=current_user.id,
                purpose="MODULE_B_ANONYMIZED_ANALYTICS",
                consent_version="v1.0",
                granted=True,
                processing_permissions_json=json.dumps({"anonymize_text": True}),
                granted_at=datetime.now(timezone.utc),
            )
            db.add(active_consent)
            db.flush()

    stored_text = anonymize_citizen_text(grievance_in.grievance_text) if consented_flag else grievance_in.grievance_text

    svc_id = grievance_in.service_id
    if not svc_id and grievance_in.department:
        svc = db.query(Service).filter(Service.department.like(f"%{grievance_in.department[:20]}%")).first()
        if svc:
            svc_id = svc.service_id

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    status_hist = [{"date": now_iso, "status": status_val, "source": "CITIZEN_REPORTED" if status_val != "Draft" else "LOCAL_DRAFT"}]
    rev_hist = [{"date": now_iso, "note": "Initial grievance draft saved"}] if grievance_in.generated_complaint else []

    new_grievance = Grievance(
        user_id=current_user.id,
        service_id=svc_id,
        application_id=grievance_in.application_id,
        consent_id=active_consent.consent_id if (consented_flag and active_consent) else None,
        subject=grievance_in.subject,
        complaint_category=grievance_in.complaint_category,
        department=grievance_in.department,
        recipient_authority=grievance_in.recipient_authority,
        document_language=grievance_in.document_language or "English",
        application_number=grievance_in.application_number,
        grievance_text=stored_text,
        generated_complaint=grievance_in.generated_complaint,
        status=status_val,
        acknowledgment_number=grievance_in.acknowledgment_number,
        submitted_at=grievance_in.submitted_at,
        escalation_info=grievance_in.escalation_info,
        routing_mechanism=grievance_in.routing_mechanism,
        followup_notes=grievance_in.followup_notes,
        supporting_doc_refs=grievance_in.supporting_doc_refs,
        resolution_summary=grievance_in.resolution_summary,
        status_history_json=json.dumps(status_hist),
        revision_history_json=json.dumps(rev_hist),
        is_anonymized_consented=consented_flag,
    )
    db.add(new_grievance)
    db.commit()
    db.refresh(new_grievance)

    db.add(
        AuditLog(
            user_id=current_user.id,
            action="CREATE_GRIEVANCE" + ("_ANONYMIZED" if grievance_in.is_anonymized_consented else ""),
        )
    )
    db.commit()
    return _serialize_grievance(new_grievance)


@router.patch("/{grievance_id}", response_model=GrievanceResponse)
def update_grievance(
    grievance_id: int,
    grievance_in: GrievanceUpdate,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    g = (
        db.query(Grievance)
        .filter(Grievance.grievance_id == grievance_id, Grievance.user_id == current_user.id)
        .first()
    )
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found")

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        sh = json.loads(g.status_history_json or "[]")
    except Exception:
        sh = []
    try:
        rh = json.loads(g.revision_history_json or "[]")
    except Exception:
        rh = []

    if grievance_in.status is not None:
        if grievance_in.status not in VALID_GRIEVANCE_STATUSES:
            raise HTTPException(status_code=400, detail=f"Invalid grievance status: {grievance_in.status}")
        if grievance_in.status == "Submitted" and not (
            grievance_in.acknowledgment_number or grievance_in.submitted_at or g.acknowledgment_number or g.submitted_at
        ):
            raise HTTPException(
                status_code=400,
                detail="Please record your submission date or official acknowledgment reference before marking a grievance Submitted.",
            )
        g.status = grievance_in.status
        sh.append({"date": now_iso, "status": g.status, "source": "CITIZEN_REPORTED" if g.status != "Draft" else "LOCAL_DRAFT"})

    if grievance_in.generated_complaint is not None and grievance_in.generated_complaint != g.generated_complaint:
        rh.append({"date": now_iso, "note": "Draft revised by citizen"})

    for field in (
        "subject",
        "complaint_category",
        "department",
        "recipient_authority",
        "document_language",
        "application_number",
        "application_id",
        "grievance_text",
        "generated_complaint",
        "acknowledgment_number",
        "submitted_at",
        "escalation_info",
        "routing_mechanism",
        "followup_notes",
        "supporting_doc_refs",
        "resolution_summary",
    ):
        val = getattr(grievance_in, field)
        if val is not None:
            setattr(g, field, val)

    if grievance_in.is_anonymized_consented is not None:
        g.is_anonymized_consented = grievance_in.is_anonymized_consented
        if not grievance_in.is_anonymized_consented:
            g.consent_id = None

    g.status_history_json = json.dumps(sh)
    g.revision_history_json = json.dumps(rh)

    db.add(g)
    db.commit()
    db.refresh(g)
    if (g.source_classification or "CONSENTED_CITIZEN_DATA") == "CONSENTED_CITIZEN_DATA" and (
        grievance_in.is_anonymized_consented is not None or grievance_in.complaint_category is not None
    ):
        from app.services.indicator_pipeline import trigger_safe_recalculation
        trigger_safe_recalculation(
            db,
            trigger_source="GRIEVANCE_UPDATED",
            source_classification="CONSENTED_CITIZEN_DATA",
            triggered_by=current_user.id,
        )
    return _serialize_grievance(g)


@router.delete("/{grievance_id}")
def delete_grievance(
    grievance_id: int,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    g = (
        db.query(Grievance)
        .filter(Grievance.grievance_id == grievance_id, Grievance.user_id == current_user.id)
        .first()
    )
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found")

    db.delete(g)
    db.commit()
    return {"message": "Grievance deleted successfully"}


@router.post("/analyze", response_model=ComplaintAnalyzeResponse)
def analyze_grievance_intent(
    req: ComplaintAnalyzeRequest,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    ai_result = janadrishti_ai.classify_intent(req.text)
    service_id = None
    entitlement = "No specific SLA entitlement found."
    sakala_deadline_days = ai_result.get("sla_days")

    if ai_result.get("service_code"):
        service = db.query(Service).filter(Service.service_name.like(f"%{ai_result['service_name_en']}%")).first()
        if not service:
            service = db.query(Service).filter(
                Service.description.like(f"%{ai_result['service_code']}%")
                | Service.service_name.like(f"%{ai_result['service_name_kn']}%")
            ).first()
        if service:
            service_id = service.service_id
            sakala_deadline_days = service.sakala_deadline_days
            entitlement = (
                f"ಸಕಾಲ ಸೇವೆಗಳ ಕಾಯ್ದೆಯಡಿ {service.sakala_deadline_days} ದಿನಗಳಲ್ಲಿ ಸೇವೆ ಪಡೆಯಲು ಅರ್ಹರು."
                if req.language_preference == "kn"
                else f"Entitled to service delivery within {service.sakala_deadline_days} days under Karnataka Sakala Services Act."
            )
            ai_result["service_name"] = service.service_name
            ai_result["department"] = service.department
        elif sakala_deadline_days:
            entitlement = (
                f"ಸಕಾಲ ಸೇವೆಗಳ ಕಾಯ್ದೆಯಡಿ {sakala_deadline_days} ದಿನಗಳಲ್ಲಿ ಸೇವೆ ಪಡೆಯಲು ಅರ್ಹರು."
                if req.language_preference == "kn"
                else f"Entitled to service delivery within {sakala_deadline_days} days under Karnataka Sakala Services Act."
            )

    suggested_action = ai_result.get("suggested_action", "IPGRS")
    reason = ai_result.get("action_reason_kn" if req.language_preference == "kn" else "action_reason_en", "")
    title = ai_result.get("suggested_letter_title_kn" if req.language_preference == "kn" else "suggested_letter_title_en", "")

    return ComplaintAnalyzeResponse(
        service_id=service_id,
        service_name=ai_result.get("service_name", ai_result.get("service_name_en")),
        department=ai_result.get("department", ai_result.get("department_name_en")),
        sakala_deadline_days=sakala_deadline_days,
        entitlement=entitlement,
        suggested_action=suggested_action,
        action_reason=reason,
        suggested_title=title,
    )


@router.post("/generate", response_model=LetterGenerateResponse)
def generate_grievance_letter(
    req: LetterGenerateRequest,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    service_details = {}
    if req.service_id:
        service = db.query(Service).filter(Service.service_id == req.service_id).first()
        if service:
            service_details = {
                "name_en": service.service_name,
                "name_kn": service.service_name,
                "department_name_en": service.department,
                "department_name_kn": service.department,
                "sla_days": service.sakala_deadline_days,
            }

    letters = janadrishti_ai.generate_letter(
        text=req.text,
        service=service_details,
        action_type=req.action_type,
        citizen=req.citizen_details,
    )
    letter_text = letters.get("generated_letter_kn" if req.language_preference == "kn" else "generated_letter_en", "")
    return LetterGenerateResponse(generated_letter=letter_text)


@router.get("/{grievance_id}", response_model=GrievanceResponse)
def get_grievance_details(
    grievance_id: int,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    g = (
        db.query(Grievance)
        .filter(Grievance.grievance_id == grievance_id, Grievance.user_id == current_user.id)
        .first()
    )
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found")
    return _serialize_grievance(g)
