import io
import json
import os
import datetime
import secrets
import time as _time
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

from app.ai.gemini_client import janadrishti_ai
from app.auth.utils import (
    get_admin_or_oversight_user,
    get_admin_user,
    get_oversight_user,
    get_password_hash,
    hash_reset_token,
    normalize_email,
    verify_password,
)
from app.config import settings
from app.database import get_db
from app.models import (
    AuditLog,
    DataSourceRecord,
    Department,
    Grievance,
    HolidayCalendar,
    KnowledgeChunk,
    KnowledgeDocument,
    PasswordResetToken,
    Service,
    TranslationBulkJob,
    TranslationRevision,
    TranslationSetting,
    TransparencyIndex,
    User,
)
from app.schemas import (
    AdminResetPasswordRequest,
    AdminServiceCreate,
    AdminUserCreate,
    AdminUserRoleUpdate,
    AuditLogResponse,
    DataSourceCreate,
    DataSourceUpdate,
    DepartmentCreate,
    DepartmentResponse,
    HolidayCalendarImportRequest,
    HolidayCalendarResponse,
    HolidayStatusUpdateRequest,
    KnowledgeBaseRuleCreate,
    KnowledgeDocumentResponse,
    KnowledgeSearchTestRequest,
    KnowledgeStatusUpdateRequest,
    KnowledgeWebImportRequest,
    ServiceResponse,
    TranslationAITranslateRequest,
    TranslationApproveRequest,
    TranslationBulkJobCreateRequest,
    TranslationRejectRequest,
    TranslationRollbackRequest,
    TranslationSettingUpdate,
    UserResponse,
)
from app.services.translation_manager import (
    ai_translate_single,
    approve_translation,
    cancel_bulk_job,
    compute_all_language_metrics,
    create_and_run_bulk_job,
    export_translation_payload,
    get_canonical_english_flat,
    reject_pending_translation,
    rollback_translation_revision,
    serialize_bulk_job,
    serialize_revision,
    validate_translation_quality,
)
from app.security import anonymize_citizen_text, enforce_rate_limit, validate_safe_external_url
from app.services.embedding_service import embedding_service
from app.services.knowledge_pipeline import (
    bootstrap_verified_baseline_knowledge,
    ingest_uploaded_knowledge_document,
    ingest_verified_webpage,
    update_document_lifecycle_status,
)
from app.services.rag_retriever import retrieve_verified_evidence

router = APIRouter(prefix="/admin", tags=["Admin Portal"])

RULES_CATALOG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "ai", "rules_catalog.json"
)


@router.get("/users", response_model=List[UserResponse])
def list_users(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    return db.query(User).all()


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user_by_admin(
    user_in: AdminUserCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Provision a Citizen, Officer, Oversight Officer, or Admin account with duplicate email/mobile checks."""
    clean_email = normalize_email(str(user_in.email))
    if db.query(User).filter(func.lower(func.trim(User.email)) == clean_email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
            headers={"X-Error-Code": "EMAIL_ALREADY_EXISTS"},
        )
    if user_in.mobile_number:
        if db.query(User).filter(User.mobile_number == user_in.mobile_number).first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Mobile number already registered",
                headers={"X-Error-Code": "MOBILE_ALREADY_EXISTS"},
            )

    new_user = User(
        name=user_in.name.strip(),
        email=clean_email,
        mobile_number=user_in.mobile_number,
        password=get_password_hash(user_in.password),
        role=user_in.role,
        file_analytics_authorized=bool(
            user_in.file_analytics_authorized and user_in.role in ("OFFICER", "OVERSIGHT_OFFICER")
        ),
        must_change_password=bool(user_in.require_password_change),
        language_preference=user_in.language_preference or ("kn" if user_in.role == "CITIZEN" else "en"),
    )
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Account email or mobile number already exists",
            headers={"X-Error-Code": "EMAIL_ALREADY_EXISTS"},
        )
    db.refresh(new_user)
    db.add(AuditLog(user_id=admin.id, action=f"ADMIN_CREATE_USER:{new_user.id}:{new_user.role}"))
    db.commit()
    return new_user


@router.post("/users/{user_id}/reset-password")
def admin_reset_user_password(
    user_id: int,
    req: AdminResetPasswordRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Secure administrator password reset requiring admin re-authentication. Never logs tokens/passwords."""
    if not verify_password(req.admin_password, admin.password):
        db.add(AuditLog(user_id=admin.id, action=f"ADMIN_RESET_REAUTH_FAILED:{user_id}"))
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Administrator re-authentication failed.",
            headers={"X-Error-Code": "ADMIN_REAUTH_FAILED"},
        )

    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if target.id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use your Profile Change Password form to update your own administrator password.",
        )

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_ts = _time.time()

    # Invalidate active JWTs and prior reset tokens for target user
    target.token_valid_after_ts = now_ts
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == target.id,
        PasswordResetToken.used_at.is_(None),
    ).update({"used_at": now_utc})

    if req.mode == "SINGLE_USE_TOKEN":
        raw_token = secrets.token_urlsafe(32)
        rec = PasswordResetToken(
            token_hash=hash_reset_token(raw_token),
            user_id=target.id,
            created_by_admin_id=admin.id,
            purpose="ADMIN_TEMP_RESET",
            expires_at=now_utc + datetime.timedelta(minutes=15),
        )
        db.add(target)
        db.add(rec)
        db.add(AuditLog(user_id=admin.id, action=f"ADMIN_ISSUED_RESET_TOKEN:{target.id}"))
        db.commit()
        return {
            "mode": "SINGLE_USE_TOKEN",
            "user_id": target.id,
            "user_email": target.email,
            "single_use_reset_token": raw_token,
            "expires_in_minutes": 15,
            "must_change_password": False,
            "message": "Single-use reset token generated and all existing user sessions revoked.",
        }

    # Default: temporary high-entropy credential forcing password change on next login
    temp_credential = f"Jd#{secrets.token_urlsafe(12)}9A"
    target.password = get_password_hash(temp_credential)
    target.must_change_password = True
    db.add(target)
    db.add(AuditLog(user_id=admin.id, action=f"ADMIN_RESET_TEMP_CREDENTIAL:{target.id}"))
    db.commit()
    return {
        "mode": "TEMP_CREDENTIAL",
        "user_id": target.id,
        "user_email": target.email,
        "temporary_password": temp_credential,
        "must_change_password": True,
        "message": "Temporary credential assigned and all existing user sessions revoked.",
    }


@router.patch("/users/{user_id}/role", response_model=UserResponse)
def update_user_role(
    user_id: int,
    role_in: AdminUserRoleUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Assign role or Module C clearance to another user. Self-role modification is prohibited."""
    if user_id == admin.id:
        raise HTTPException(status_code=403, detail="Administrators cannot modify their own role.")

    target_role = role_in.role.strip().upper()
    if target_role not in ("CITIZEN", "ADMIN", "OFFICER"):
        raise HTTPException(status_code=400, detail="Invalid role. Must be CITIZEN, OFFICER, or ADMIN.")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.role = target_role
    if role_in.file_analytics_authorized is not None:
        user.file_analytics_authorized = bool(role_in.file_analytics_authorized)
    elif target_role == "CITIZEN":
        user.file_analytics_authorized = False

    db.add(user)
    db.add(AuditLog(user_id=admin.id, action=f"UPDATE_USER_ROLE:{user.id}->{target_role}"))
    db.commit()
    db.refresh(user)
    return user


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot delete current logged-in admin")

    db.delete(user)
    db.add(AuditLog(user_id=admin.id, action=f"DELETE_USER:{user_id}"))
    db.commit()
    return {"message": "User deleted successfully"}


@router.get("/grievance-monitoring")
def get_anonymized_grievance_monitoring(
    db: Session = Depends(get_db),
    admin: User = Depends(get_oversight_user),
) -> Dict[str, Any]:
    """
    Privacy-preserving Grievance Monitoring:
    Returns aggregate counts and ONLY consented anonymized grievance summaries.
    Private user conversations, citizen names/emails, and non-consented drafts are never exposed.
    """
    all_grievances = db.query(Grievance).order_by(Grievance.created_at.desc()).all()
    consented_items = []
    for g in all_grievances:
        if not g.is_anonymized_consented:
            continue
        consented_items.append({
            "reference_id": f"ANON-GRV-{g.grievance_id:04d}",
            "service_name": g.service.service_name if g.service else "General Service",
            "department": g.service.department if g.service else "Karnataka Governance",
            "status": g.status,
            "anonymized_summary": anonymize_citizen_text(g.grievance_text)[:300],
            "created_at": g.created_at,
        })

    status_breakdown: Dict[str, int] = {}
    for g in all_grievances:
        status_breakdown[g.status] = status_breakdown.get(g.status, 0) + 1

    return {
        "total_grievances": len(all_grievances),
        "consented_anonymized_count": len(consented_items),
        "non_consented_excluded_count": len(all_grievances) - len(consented_items),
        "status_breakdown": status_breakdown,
        "consented_records": consented_items,
        "privacy_notice": "Non-consented personal grievance drafts, citizen identities, and private chat histories are strictly withheld.",
    }


@router.get("/services", response_model=List[ServiceResponse])
def list_services(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_or_oversight_user),
):
    return db.query(Service).all()


@router.post("/services", response_model=ServiceResponse)
def create_service(
    svc_in: AdminServiceCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    svc = Service(
        service_name=svc_in.service_name.strip(),
        department=svc_in.department.strip(),
        sakala_deadline_days=svc_in.sakala_deadline_days,
        description=svc_in.description,
    )
    db.add(svc)
    db.add(AuditLog(user_id=admin.id, action=f"CREATE_SERVICE:{svc.service_name[:40]}"))
    db.commit()
    db.refresh(svc)
    return svc


@router.delete("/services/{service_id}")
def delete_service(
    service_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    svc = db.query(Service).filter(Service.service_id == service_id).first()
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    db.delete(svc)
    db.add(AuditLog(user_id=admin.id, action=f"DELETE_SERVICE:{service_id}"))
    db.commit()
    return {"message": "Service deleted successfully"}


@router.get("/departments", response_model=List[DepartmentResponse])
def list_departments(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_or_oversight_user),
):
    return db.query(Department).order_by(Department.name.asc()).all()


@router.post("/departments", response_model=DepartmentResponse)
def create_department(
    dept_in: DepartmentCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    code = dept_in.code.strip().upper()
    existing = db.query(Department).filter((Department.code == code) | (Department.name == dept_in.name.strip())).first()
    if existing:
        raise HTTPException(status_code=400, detail="Department code or name already exists")
    if dept_in.official_portal_url:
        ok, safe_url = validate_safe_external_url(dept_in.official_portal_url)
        if not ok:
            raise HTTPException(status_code=400, detail=f"Unsafe URL rejected: {safe_url}")
    dept = Department(
        code=code,
        name=dept_in.name.strip(),
        name_kn=dept_in.name_kn,
        head_designation=dept_in.head_designation,
        official_portal_url=dept_in.official_portal_url,
        description=dept_in.description,
    )
    db.add(dept)
    db.add(AuditLog(user_id=admin.id, action=f"CREATE_DEPARTMENT:{code}"))
    db.commit()
    db.refresh(dept)
    return dept


@router.delete("/departments/{dept_id}")
def delete_department(
    dept_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    dept = db.query(Department).filter(Department.dept_id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    db.delete(dept)
    db.add(AuditLog(user_id=admin.id, action=f"DELETE_DEPARTMENT:{dept_id}"))
    db.commit()
    return {"message": "Department deleted successfully"}


@router.get("/data-sources")
def list_data_sources(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> List[Dict[str, Any]]:
    rows = db.query(DataSourceRecord).order_by(DataSourceRecord.source_id.asc()).all()
    return [
        {
            "source_id": r.source_id,
            "name": r.name,
            "source_type": r.source_type,
            "department": r.department,
            "url_or_path": r.url_or_path,
            "verification_status": r.verification_status,
            "is_active": bool(r.is_active),
            "record_count": r.record_count,
            "description": r.description,
            "last_synced_at": r.last_synced_at,
        }
        for r in rows
    ]


@router.post("/data-sources")
def create_data_source(
    src_in: DataSourceCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    existing = db.query(DataSourceRecord).filter(DataSourceRecord.name == src_in.name.strip()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Data source with this name already exists")
    row = DataSourceRecord(
        name=src_in.name.strip(),
        source_type=src_in.source_type,
        department=src_in.department,
        url_or_path=src_in.url_or_path,
        verification_status=src_in.verification_status,
        is_active=src_in.is_active,
        record_count=src_in.record_count,
        description=src_in.description,
    )
    db.add(row)
    db.add(AuditLog(user_id=admin.id, action=f"CREATE_DATA_SOURCE:{row.name[:40]}"))
    db.commit()
    db.refresh(row)
    return {
        "source_id": row.source_id,
        "name": row.name,
        "source_type": row.source_type,
        "department": row.department,
        "url_or_path": row.url_or_path,
        "verification_status": row.verification_status,
        "is_active": bool(row.is_active),
        "record_count": row.record_count,
        "description": row.description,
        "last_synced_at": row.last_synced_at,
    }


@router.patch("/data-sources/{source_id}")
def update_data_source(
    source_id: int,
    upd: DataSourceUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    row = db.query(DataSourceRecord).filter(DataSourceRecord.source_id == source_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Data source not found")
    if upd.is_active is not None:
        row.is_active = upd.is_active
    if upd.verification_status is not None:
        row.verification_status = upd.verification_status
    if upd.record_count is not None:
        row.record_count = upd.record_count
    if upd.description is not None:
        row.description = upd.description
    db.add(row)
    db.add(AuditLog(user_id=admin.id, action=f"UPDATE_DATA_SOURCE:{source_id}"))
    db.commit()
    db.refresh(row)
    return {
        "source_id": row.source_id,
        "name": row.name,
        "source_type": row.source_type,
        "department": row.department,
        "url_or_path": row.url_or_path,
        "verification_status": row.verification_status,
        "is_active": bool(row.is_active),
        "record_count": row.record_count,
        "description": row.description,
        "last_synced_at": row.last_synced_at,
    }


@router.get("/translations")
def get_admin_translations(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> List[Dict[str, Any]]:
    rows = db.query(TranslationSetting).all()
    return [
        {
            "lang_code": r.lang_code,
            "enabled": bool(r.enabled),
            "custom_overrides": json.loads(r.custom_overrides_json or "{}"),
            "updated_at": r.updated_at,
        }
        for r in rows
    ]


@router.patch("/translations/{lang_code}")
def update_admin_translation(
    lang_code: str,
    upd: TranslationSettingUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    code = lang_code.strip().lower()
    row = db.query(TranslationSetting).filter(TranslationSetting.lang_code == code).first()
    if not row:
        row = TranslationSetting(lang_code=code, enabled=True, custom_overrides_json="{}")
        db.add(row)
    if upd.enabled is not None:
        if code in ("kn", "en") and not upd.enabled:
            raise HTTPException(status_code=400, detail="Core languages Kannada (kn) and English (en) cannot be disabled.")
        row.enabled = upd.enabled
    if upd.custom_overrides is not None:
        row.custom_overrides_json = json.dumps(upd.custom_overrides, ensure_ascii=False)
    db.add(AuditLog(user_id=admin.id, action=f"UPDATE_TRANSLATION:{code}"))
    db.commit()
    db.refresh(row)
    return {
        "lang_code": row.lang_code,
        "enabled": bool(row.enabled),
        "custom_overrides": json.loads(row.custom_overrides_json or "{}"),
        "updated_at": row.updated_at,
    }


@router.get("/knowledge-base")
def list_knowledge_base(
    admin: User = Depends(get_admin_user),
) -> List[Dict[str, Any]]:
    """Return Sakala RAG rules catalog for Admin Knowledge Base Management."""
    return janadrishti_ai.rules


@router.post("/knowledge-base")
def add_knowledge_base_rule(
    rule_in: KnowledgeBaseRuleCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    """Add or update a grounded Sakala rule in rules_catalog.json and sync DB services."""
    ok, safe_url = validate_safe_external_url(rule_in.official_portal_url)
    if not ok:
        raise HTTPException(status_code=400, detail=f"Unsafe portal URL rejected: {safe_url}")

    code = rule_in.service_code.strip().upper()
    new_entry = {
        "service_code": code,
        "service_name": rule_in.service_name.strip(),
        "service_name_kn": (rule_in.service_name_kn or rule_in.service_name).strip(),
        "department": rule_in.department.strip(),
        "sla_days": rule_in.sla_days,
        "statutory_act": rule_in.statutory_act.strip(),
        "designated_officer": rule_in.designated_officer.strip(),
        "first_appellate": rule_in.first_appellate.strip(),
        "second_appellate": "Deputy Commissioner / Department Head",
        "penalty_clause": f"Statutory SLA appeal under {rule_in.statutory_act}.",
        "purpose_en": rule_in.procedure.strip(),
        "purpose_kn": rule_in.procedure.strip(),
        "eligibility_en": "Eligible Karnataka citizens fulfilling statutory documentary requirements.",
        "eligibility_kn": "ನಿಯಮಾನುಸಾರ ಅರ್ಹ ಕರ್ನಾಟಕ ನಾಗರಿಕರು.",
        "required_documents": ["Aadhaar / Identity Proof", "Address Proof", "Supporting Application Documents"],
        "official_portal_slug": "seva-sindhu",
        "official_portal_url": safe_url,
        "steps_en": [rule_in.procedure.strip()],
        "steps_kn": [rule_in.procedure.strip()],
        "fees_note": "Verify current official fee directly on the portal.",
        "tracking_procedure_en": "Track via acknowledgment number on the official portal.",
        "tracking_procedure_kn": "ಅಧಿಕೃತ ಪೋರ್ಟಲ್‌ನಲ್ಲಿ ಸ್ವೀಕೃತಿ ಸಂಖ್ಯೆಯಿಂದ ಪರಿಶೀಲಿಸಿ.",
        "procedure": rule_in.procedure.strip(),
        "source_title": rule_in.service_name.strip(),
        "source_url": safe_url,
    }

    existing_idx = next((i for i, r in enumerate(janadrishti_ai.rules) if r.get("service_code") == code), None)
    if existing_idx is not None:
        janadrishti_ai.rules[existing_idx] = new_entry
    else:
        janadrishti_ai.rules.append(new_entry)

    with open(RULES_CATALOG_PATH, "w", encoding="utf-8") as f:
        json.dump(janadrishti_ai.rules, f, indent=2, ensure_ascii=False)

    svc = db.query(Service).filter(Service.service_name.like(f"%{rule_in.service_name.strip()}%")).first()
    if not svc:
        db.add(
            Service(
                service_name=rule_in.service_name.strip(),
                department=rule_in.department.strip(),
                sakala_deadline_days=rule_in.sla_days,
                description=f"{code}: {rule_in.procedure.strip()}",
            )
        )
    db.add(AuditLog(user_id=admin.id, action=f"UPSERT_KB_RULE:{code}"))
    db.commit()
    return new_entry


@router.get("/knowledge-base/documents")
def list_knowledge_documents(
    status: Optional[str] = None,
    department: Optional[str] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    """List verified/staged government knowledge documents, index coverage, and embedding status."""
    bootstrap_verified_baseline_knowledge(db, allow_external_embed=False)
    q = db.query(KnowledgeDocument)
    if status:
        q = q.filter(KnowledgeDocument.verification_status == status.strip().upper())
    if department:
        q = q.filter(KnowledgeDocument.department.ilike(f"%{department.strip()}%"))
    docs = q.order_by(KnowledgeDocument.ingested_at.desc(), KnowledgeDocument.doc_id.desc()).all()

    dept_coverage = (
        db.query(
            KnowledgeDocument.department,
            KnowledgeDocument.verification_status,
            func.count(KnowledgeDocument.doc_id),
            func.coalesce(func.sum(KnowledgeDocument.chunk_count), 0),
        )
        .group_by(KnowledgeDocument.department, KnowledgeDocument.verification_status)
        .all()
    )
    emb_stats = embedding_service.detect_outdated_embeddings(db)

    return {
        "documents": [KnowledgeDocumentResponse.model_validate(d).model_dump() for d in docs],
        "embedding_status": emb_stats,
        "coverage": [
            {
                "department": r[0] or "Unassigned",
                "verification_status": r[1],
                "document_count": r[2],
                "chunk_count": int(r[3] or 0),
            }
            for r in dept_coverage
        ],
    }


@router.get("/knowledge-base/documents/{doc_id}")
def get_knowledge_document_detail(
    doc_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.doc_id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Knowledge document not found.")
    chunks = (
        db.query(KnowledgeChunk)
        .filter(KnowledgeChunk.doc_id == doc_id)
        .order_by(KnowledgeChunk.chunk_index.asc())
        .all()
    )
    return {
        "document": KnowledgeDocumentResponse.model_validate(doc).model_dump(),
        "chunks": [
            {
                "chunk_index": ch.chunk_index,
                "section_identifier": ch.section_identifier,
                "page_reference": ch.page_reference,
                "language": ch.language,
                "token_count": ch.token_count,
                "verification_status": ch.verification_status,
                "embedding_model": ch.embedding_model,
                "embedding_dim": ch.embedding_dim,
                "chunk_text": ch.chunk_text,
            }
            for ch in chunks
        ],
    }


@router.post("/knowledge-base/documents/upload", response_model=KnowledgeDocumentResponse)
async def upload_knowledge_document(
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(...),
    issuing_authority: str = Form(default="Government of Karnataka"),
    official_source_url: str = Form(default=""),
    document_category: str = Form(default="circular"),
    department: str = Form(default=""),
    service_name: str = Form(default=""),
    document_version: str = Form(default="1.0"),
    publication_date: str = Form(default=""),
    effective_date: str = Form(default=""),
    language: str = Form(default=""),
    source_classification: str = Form(default="VERIFIED_PUBLIC_GOVERNMENT"),
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    enforce_rate_limit(request)
    raw = await file.read()
    try:
        return ingest_uploaded_knowledge_document(
            db,
            file_bytes=raw,
            file_name=file.filename or "document.txt",
            title=title.strip(),
            issuing_authority=issuing_authority.strip(),
            official_source_url=official_source_url.strip() or None,
            document_category=document_category.strip(),
            department=department.strip() or None,
            service_name=service_name.strip() or None,
            document_version=document_version.strip() or "1.0",
            publication_date=publication_date.strip() or None,
            effective_date=effective_date.strip() or None,
            language=language.strip() or None,
            source_classification=source_classification.strip(),
            uploaded_by=admin.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/knowledge-base/documents/import-url", response_model=KnowledgeDocumentResponse)
def import_knowledge_webpage(
    payload: KnowledgeWebImportRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    enforce_rate_limit(request)
    try:
        return ingest_verified_webpage(
            db,
            url=payload.url,
            title=payload.title,
            issuing_authority=payload.issuing_authority,
            document_category=payload.document_category,
            department=payload.department,
            service_name=payload.service_name,
            effective_date=payload.effective_date,
            allow_unofficial=payload.allow_unofficial,
            uploaded_by=admin.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/knowledge-base/documents/{doc_id}/status", response_model=KnowledgeDocumentResponse)
def transition_knowledge_document_status(
    doc_id: int,
    payload: KnowledgeStatusUpdateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    try:
        return update_document_lifecycle_status(
            db,
            doc_id=doc_id,
            new_status=payload.verification_status,
            admin_user=admin,
            superseded_by_doc_id=payload.superseded_by_doc_id,
            expiry_date=payload.expiry_date,
            rejection_note=payload.rejection_note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/knowledge-base/embeddings/rebuild")
def rebuild_knowledge_embeddings(
    force: bool = False,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    bootstrap_verified_baseline_knowledge(db, allow_external_embed=False)
    res = embedding_service.sync_document_chunks(db, force_rebuild=force, allow_external=True)
    db.add(AuditLog(user_id=admin.id, action=f"KB_EMBEDDINGS_REBUILD:force={force}:{res['embedding_model']}"))
    db.commit()
    return res


@router.post("/knowledge-base/search-test")
def test_knowledge_retrieval(
    payload: KnowledgeSearchTestRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    bootstrap_verified_baseline_knowledge(db, allow_external_embed=False)
    out = retrieve_verified_evidence(
        db,
        payload.query,
        top_k=payload.top_k,
        mode=payload.mode,
        department=payload.department,
        service_name=payload.service_name,
        language=payload.language,
        reference_date=payload.reference_date,
        include_unverified=payload.include_unverified,
    )
    # Strip private helper key from API output cleanly
    clean_results = [{k: v for k, v in r.items() if k != "_doc_id"} for r in out.get("results", [])]
    return {**out, "results": clean_results}


@router.get("/ai-config")
def get_ai_configuration(
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    """Return non-secret Gemini AI & Search configuration status for System Administrator."""
    return {
        "active_model": janadrishti_ai.model_name,
        "fallback_models": janadrishti_ai.fallback_models,
        "gemini_api_configured": bool(janadrishti_ai.has_api),
        "timeout_seconds": settings.GEMINI_TIMEOUT_SECONDS,
        "max_retries": settings.GEMINI_MAX_RETRIES,
        "web_search_enabled": settings.ENABLE_GEMINI_WEB_SEARCH,
        "rate_limit_rpm": settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
        "sdk": "google-genai",
    }


@router.get("/audit-logs", response_model=List[AuditLogResponse])
def list_audit_logs(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(100).all()
    res = []
    for l in logs:
        user_name = l.user.name if l.user else "System"
        res.append(
            AuditLogResponse(
                log_id=l.log_id,
                action=l.action,
                user_id=l.user_id,
                user_name=user_name,
                timestamp=l.timestamp,
            )
        )
    return res


@router.get("/export-pdf")
def export_transparency_report_pdf(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_or_oversight_user),
):
    scores = db.query(TransparencyIndex).all()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        name="TitleStyle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=15,
    )
    body_style = ParagraphStyle(
        name="BodyStyle",
        parent=styles["Normal"],
        fontSize=10,
        spaceAfter=10,
    )

    story = [
        Paragraph("Janadrishti – Governance Transparency & Risk Index", title_style),
        Paragraph("Generated on: " + str(datetime.date.today()) + " | Authorized: Admin Portal (Demonstration Dataset)", body_style),
        Spacer(1, 15),
        Paragraph(
            "This analytics report highlights the Transparency Risk Index scores across Karnataka "
            "offices and services using delay breach rates, complaint densities, and digitization gaps.",
            body_style,
        ),
        Spacer(1, 15),
    ]

    table_data = [[
        "Office Name",
        "Service Name",
        "Breach Rate %",
        "Complaints /1k",
        "Digitization Gap %",
        "Risk Score",
    ]]

    for s in scores[:25]:
        table_data.append([
            s.office_name,
            s.service_name,
            f"{s.breach_rate}%",
            f"{s.complaint_density}",
            f"{s.digitization_gap}%",
            f"{s.risk_score}",
        ])

    t = Table(table_data, colWidths=[140, 140, 75, 80, 80, 55])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f8fafc")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
    ]))

    story.append(t)
    doc.build(story)
    buffer.seek(0)

    db.add(AuditLog(user_id=admin.id, action="EXPORT_PDF_REPORT"))
    db.commit()

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=janadrishti_transparency_report.pdf"},
    )


# ==============================================================================
# PHASE 4: VERIFIED GOVERNMENT HOLIDAY CALENDAR GOVERNANCE
# ==============================================================================

@router.get("/holidays", response_model=List[HolidayCalendarResponse])
def list_admin_holidays(
    year: Optional[int] = None,
    verification_status: Optional[str] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    q = db.query(HolidayCalendar)
    if year:
        q = q.filter(HolidayCalendar.applicable_year == year)
    if verification_status:
        q = q.filter(HolidayCalendar.verification_status == verification_status.strip().upper())
    return q.order_by(HolidayCalendar.holiday_date.asc()).all()


@router.post("/holidays/import", response_model=List[HolidayCalendarResponse])
def import_holiday_calendar_entries(
    payload: HolidayCalendarImportRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Import holiday entries strictly in PENDING_VERIFICATION status (never auto-VERIFIED)."""
    created: List[HolidayCalendar] = []
    for item in payload.items:
        try:
            dt = datetime.date.fromisoformat(item.holiday_date.strip()[:10])
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid holiday_date '{item.holiday_date}'. Expected YYYY-MM-DD.")
        dup = (
            db.query(HolidayCalendar)
            .filter(
                HolidayCalendar.holiday_date == dt.isoformat(),
                HolidayCalendar.state_or_region == item.state_or_region.strip(),
                HolidayCalendar.verification_status != "REJECTED",
            )
            .first()
        )
        if dup:
            continue
        row = HolidayCalendar(
            holiday_date=dt.isoformat(),
            holiday_name=item.holiday_name.strip(),
            applicable_year=dt.year,
            state_or_region=item.state_or_region.strip() or "Karnataka",
            holiday_classification=item.holiday_classification.strip().upper() or "PUBLIC_GAZETTED",
            official_notification_ref=item.official_notification_ref,
            verification_status="PENDING_VERIFICATION",
            effective_date=item.effective_date or dt.isoformat(),
            source_doc_id=item.source_doc_id,
            source_title=item.source_title,
        )
        db.add(row)
        created.append(row)
    db.add(AuditLog(user_id=admin.id, action=f"ADMIN_HOLIDAY_IMPORT:{len(created)}_STAGED"))
    db.commit()
    for r in created:
        db.refresh(r)
    return created


@router.patch("/holidays/{holiday_id}/status", response_model=HolidayCalendarResponse)
def update_holiday_verification_status(
    holiday_id: int,
    payload: HolidayStatusUpdateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    target = payload.verification_status.strip().upper()
    if target not in {"VERIFIED", "REJECTED", "ARCHIVED", "PENDING_VERIFICATION"}:
        raise HTTPException(status_code=400, detail="Unsupported holiday verification status.")
    row = db.query(HolidayCalendar).filter(HolidayCalendar.holiday_id == holiday_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Holiday entry not found.")
    row.verification_status = target
    if payload.official_notification_ref:
        row.official_notification_ref = payload.official_notification_ref
    if target == "VERIFIED":
        row.last_verified_date = datetime.date.today().isoformat()
    db.add(AuditLog(user_id=admin.id, action=f"ADMIN_HOLIDAY_STATUS:{holiday_id}:{target}"))
    db.commit()
    db.refresh(row)
    if target == "VERIFIED":
        from app.services.indicator_pipeline import trigger_safe_recalculation
        trigger_safe_recalculation(db, trigger_source="HOLIDAY_CALENDAR_VERIFIED", triggered_by=admin.id, force=True)
    return row


# ---------------------------------------------------------------------------
# AI-Powered Translation Management Endpoints (Admin Only)
# ---------------------------------------------------------------------------

@router.get("/translations/overview")
def get_admin_translations_overview(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    """Return dynamic completeness, missing/empty/unexpected counts, glossary, and canonical keys."""
    return compute_all_language_metrics(db)


@router.post("/translations/quality-check")
def check_translation_quality_endpoint(
    payload: TranslationApproveRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    """Validate candidate translation against placeholders, script, glossary, and XSS checks."""
    en_flat = get_canonical_english_flat()
    en_text = en_flat.get(payload.translation_key, "")
    return validate_translation_quality(
        translation_key=payload.translation_key,
        en_text=en_text,
        translated_text=payload.updated_value,
        lang_code=payload.lang_code,
    )


@router.post("/translations/ai-translate")
def ai_translate_single_endpoint(
    request: Request,
    payload: TranslationAITranslateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    """Propose a Gemini-generated UI translation for one key into PENDING_REVIEW (never auto-published)."""
    enforce_rate_limit(request)
    try:
        return ai_translate_single(
            db=db,
            admin=admin,
            lang_code=payload.lang_code,
            translation_key=payload.translation_key,
            mode=payload.mode,
            save_as_pending=payload.save_as_pending,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Gemini translation service temporarily unavailable: {str(exc)}",
        )


@router.post("/translations/approve")
def approve_translation_endpoint(
    payload: TranslationApproveRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    """Approve and publish a manual or AI translation override into active custom_overrides_json."""
    try:
        return approve_translation(
            db=db,
            admin=admin,
            lang_code=payload.lang_code,
            translation_key=payload.translation_key,
            updated_value=payload.updated_value,
            source=payload.source,
            revision_id=payload.revision_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/translations/reject")
def reject_translation_endpoint(
    payload: TranslationRejectRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    """Reject a pending AI translation draft without changing active UI translations."""
    try:
        return reject_pending_translation(
            db=db,
            admin=admin,
            lang_code=payload.lang_code,
            translation_key=payload.translation_key,
            revision_id=payload.revision_id,
            reason=payload.reason,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/translations/bulk-jobs")
def create_bulk_translation_job_endpoint(
    request: Request,
    payload: TranslationBulkJobCreateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    """Start a controlled batched Gemini bulk translation job storing results as PENDING_REVIEW."""
    enforce_rate_limit(request)
    try:
        return create_and_run_bulk_job(
            db=db,
            admin=admin,
            mode=payload.mode,
            lang_codes=payload.lang_codes,
            keys=payload.keys,
            batch_size=payload.batch_size,
            overwrite_approved=payload.overwrite_approved,
            run_async=payload.run_async,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/translations/bulk-jobs")
def list_bulk_translation_jobs_endpoint(
    limit: int = 20,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> List[Dict[str, Any]]:
    rows = (
        db.query(TranslationBulkJob)
        .order_by(TranslationBulkJob.created_at.desc(), TranslationBulkJob.id.desc())
        .limit(max(1, min(limit, 50)))
        .all()
    )
    return [serialize_bulk_job(r) for r in rows]


@router.get("/translations/bulk-jobs/{job_id}")
def get_bulk_translation_job_endpoint(
    job_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    job = db.query(TranslationBulkJob).filter(TranslationBulkJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Bulk translation job not found.")
    return serialize_bulk_job(job)


@router.post("/translations/bulk-jobs/{job_id}/cancel")
def cancel_bulk_translation_job_endpoint(
    job_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    try:
        return cancel_bulk_job(db=db, admin=admin, job_id=job_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/translations/revisions")
def list_translation_revisions_endpoint(
    lang_code: Optional[str] = None,
    translation_key: Optional[str] = None,
    approval_status: Optional[str] = None,
    limit: int = 100,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> List[Dict[str, Any]]:
    q = db.query(TranslationRevision)
    if lang_code:
        q = q.filter(TranslationRevision.lang_code == lang_code.strip().lower())
    if translation_key:
        q = q.filter(TranslationRevision.translation_key == translation_key.strip())
    if approval_status:
        q = q.filter(TranslationRevision.approval_status == approval_status.strip().upper())
    rows = q.order_by(TranslationRevision.created_at.desc(), TranslationRevision.id.desc()).limit(max(1, min(limit, 300))).all()
    return [serialize_revision(r) for r in rows]


@router.post("/translations/revisions/{revision_id}/rollback")
def rollback_translation_revision_endpoint(
    revision_id: int,
    payload: TranslationRollbackRequest = TranslationRollbackRequest(),
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    try:
        return rollback_translation_revision(
            db=db,
            admin=admin,
            revision_id=revision_id,
            reason=payload.reason,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/translations/export")
def export_translation_pack_endpoint(
    mode: str = "effective",
    lang_code: Optional[str] = "kn",
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
) -> Dict[str, Any]:
    """Export validated JSON for original, effective, overrides, or all 25 supported packs."""
    try:
        result = export_translation_payload(db=db, mode=mode, lang_code=lang_code)
        db.add(AuditLog(
            user_id=admin.id,
            action=f"TRANSLATION_EXPORT:{result['mode']}:{result['lang_code']}",
        ))
        db.commit()
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
