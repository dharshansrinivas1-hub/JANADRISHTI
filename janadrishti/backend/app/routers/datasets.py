"""Phase 2 Admin Authorized Dataset Ingestion & Citizen Consent Management Router."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.utils import get_admin_user, get_citizen_user
from app.database import get_db
from app.models import (
    AuditLog,
    ConsentRecord,
    DatasetImport,
    Grievance,
    KnowledgeChunk,
    KnowledgeDocument,
    Office,
    ServiceTransaction,
    User,
    WorkflowDefinition,
    WorkflowEvent,
)
from app.schemas import (
    ConsentCreateRequest,
    ConsentRecordResponse,
    DatasetImportSummary,
    DatasetPreviewResponse,
    OfficeResponse,
)
from app.security import enforce_rate_limit
from app.services.dataset_ingestion import (
    DATASET_TEMPLATES,
    SOURCE_CLASSIFICATIONS,
    confirm_dataset_import,
    generate_template_bytes,
    generate_validation_report_csv,
    stage_dataset_import,
)

router = APIRouter(tags=["Phase 2 Datasets & Consents"])


@router.get("/admin/datasets/meta")
def get_dataset_metadata(admin: User = Depends(get_admin_user)):
    return {
        "categories": [
            {
                "key": key,
                "label": val["label"],
                "required_columns": val["required_columns"],
                "optional_columns": val["optional_columns"],
            }
            for key, val in DATASET_TEMPLATES.items()
        ],
        "source_classifications": [
            {"key": key, "label": label}
            for key, label in SOURCE_CLASSIFICATIONS.items()
        ],
        "supported_formats": ["csv", "xlsx", "json"],
    }


@router.get("/admin/datasets/templates/{category}")
def download_dataset_template(
    category: str,
    fmt: str = Query(default="csv", pattern="^(csv|xlsx|json)$"),
    admin: User = Depends(get_admin_user),
):
    try:
        content, media_type, filename = generate_template_bytes(category, fmt)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/admin/datasets/preview", response_model=DatasetPreviewResponse)
async def preview_uploaded_dataset(
    request: Request,
    file: UploadFile = File(...),
    category: str = Form(...),
    source_classification: str = Form(...),
    dataset_name: str = Form(default=""),
    source_reference: str = Form(default=""),
    authorization_note: str = Form(default=""),
    dataset_version: str = Form(default="v1.0"),
    preserve_deviations: bool = Form(default=False),
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    enforce_rate_limit(request)
    raw_bytes = await file.read()
    try:
        record = stage_dataset_import(
            db,
            category=category.strip(),
            source_classification=source_classification.strip(),
            dataset_name=dataset_name.strip() or (file.filename or "dataset"),
            source_reference=source_reference.strip(),
            authorization_note=authorization_note.strip(),
            dataset_version=dataset_version.strip() or "v1.0",
            file_name=file.filename or "upload.csv",
            file_bytes=raw_bytes,
            uploaded_by=admin.id,
            preserve_deviations=preserve_deviations,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    payload = json.loads(record.preview_payload_json or "{}")
    rejected = json.loads(record.rejected_rows_json or "[]")
    return DatasetPreviewResponse(
        import_id=record.import_id,
        import_uuid=record.import_uuid,
        dataset_category=record.dataset_category,
        source_classification=record.source_classification,
        dataset_name=record.dataset_name,
        source_reference=record.source_reference,
        authorization_note=record.authorization_note,
        file_name=record.file_name,
        file_format=record.file_format,
        file_sha256=record.file_sha256,
        dataset_version=record.dataset_version,
        uploaded_by=record.uploaded_by,
        validation_status=record.validation_status,
        total_rows=record.total_rows,
        accepted_count=record.accepted_count,
        rejected_count=record.rejected_count,
        duplicate_count=record.duplicate_count,
        pii_redacted_count=record.pii_redacted_count,
        import_status=record.import_status,
        created_at=record.created_at,
        committed_at=record.committed_at,
        preview_rows=payload.get("accepted", [])[:25],
        rejected_rows=rejected[:50],
        schema_warnings=payload.get("warnings", []),
    )


@router.post("/admin/datasets/imports/{import_id}/confirm", response_model=DatasetImportSummary)
def confirm_staged_import(
    import_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    enforce_rate_limit(request)
    try:
        record = confirm_dataset_import(db, import_id, admin)
        from app.governance.assessment import invalidate_cross_module_cache
        invalidate_cross_module_cache(db, reason=f"Dataset import #{import_id} confirmed", actor_id=admin.id)
        return record
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/admin/datasets/imports", response_model=List[DatasetImportSummary])
def list_dataset_imports(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    return (
        db.query(DatasetImport)
        .order_by(DatasetImport.created_at.desc(), DatasetImport.import_id.desc())
        .limit(100)
        .all()
    )


@router.get("/admin/datasets/imports/{import_id}", response_model=DatasetPreviewResponse)
def get_dataset_import_detail(
    import_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    record = db.query(DatasetImport).filter(DatasetImport.import_id == import_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Dataset import record not found.")
    payload = json.loads(record.preview_payload_json or "{}")
    rejected = json.loads(record.rejected_rows_json or "[]")
    return DatasetPreviewResponse(
        import_id=record.import_id,
        import_uuid=record.import_uuid,
        dataset_category=record.dataset_category,
        source_classification=record.source_classification,
        dataset_name=record.dataset_name,
        source_reference=record.source_reference,
        authorization_note=record.authorization_note,
        file_name=record.file_name,
        file_format=record.file_format,
        file_sha256=record.file_sha256,
        dataset_version=record.dataset_version,
        uploaded_by=record.uploaded_by,
        validation_status=record.validation_status,
        total_rows=record.total_rows,
        accepted_count=record.accepted_count,
        rejected_count=record.rejected_count,
        duplicate_count=record.duplicate_count,
        pii_redacted_count=record.pii_redacted_count,
        import_status=record.import_status,
        created_at=record.created_at,
        committed_at=record.committed_at,
        preview_rows=payload.get("accepted", [])[:25],
        rejected_rows=rejected[:50],
        schema_warnings=payload.get("warnings", []),
    )


@router.get("/admin/datasets/imports/{import_id}/report")
def download_validation_report(
    import_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    record = db.query(DatasetImport).filter(DatasetImport.import_id == import_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Dataset import record not found.")
    csv_bytes = generate_validation_report_csv(record)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{record.import_uuid}_validation_report.csv"'},
    )


@router.get("/admin/datasets/statistics")
def get_dataset_statistics(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    by_classification = (
        db.query(DatasetImport.source_classification, func.count(DatasetImport.import_id), func.coalesce(func.sum(DatasetImport.accepted_count), 0))
        .filter(DatasetImport.import_status == "COMMITTED")
        .group_by(DatasetImport.source_classification)
        .all()
    )
    by_category = (
        db.query(DatasetImport.dataset_category, func.count(DatasetImport.import_id), func.coalesce(func.sum(DatasetImport.accepted_count), 0))
        .filter(DatasetImport.import_status == "COMMITTED")
        .group_by(DatasetImport.dataset_category)
        .all()
    )
    return {
        "total_imports": db.query(DatasetImport).count(),
        "committed_imports": db.query(DatasetImport).filter(DatasetImport.import_status == "COMMITTED").count(),
        "staged_previews": db.query(DatasetImport).filter(DatasetImport.import_status == "PREVIEW_READY").count(),
        "offices_count": db.query(Office).count(),
        "service_transactions_count": db.query(ServiceTransaction).count(),
        "workflow_definitions_count": db.query(WorkflowDefinition).count(),
        "workflow_events_count": db.query(WorkflowEvent).count(),
        "knowledge_documents_count": db.query(KnowledgeDocument).count(),
        "knowledge_chunks_count": db.query(KnowledgeChunk).count(),
        "active_consents_count": db.query(ConsentRecord).filter(ConsentRecord.granted.is_(True)).count(),
        "withdrawn_consents_count": db.query(ConsentRecord).filter(ConsentRecord.granted.is_(False)).count(),
        "by_classification": [
            {"source_classification": r[0], "imports": r[1], "records": int(r[2] or 0)}
            for r in by_classification
        ],
        "by_category": [
            {"dataset_category": r[0], "imports": r[1], "records": int(r[2] or 0)}
            for r in by_category
        ],
    }


@router.get("/admin/datasets/offices", response_model=List[OfficeResponse])
def list_standardized_offices(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    return db.query(Office).order_by(Office.district.asc(), Office.office_name.asc()).all()


# ==============================================================================
# CITIZEN CONSENT LEDGER (DPDP Act 2023 Compliance)
# ==============================================================================

def _serialize_consent(row: ConsentRecord) -> ConsentRecordResponse:
    try:
        perms = json.loads(row.processing_permissions_json or "{}")
    except Exception:
        perms = {}
    return ConsentRecordResponse(
        consent_id=row.consent_id,
        user_id=row.user_id,
        purpose=row.purpose,
        consent_version=row.consent_version,
        granted=bool(row.granted),
        processing_permissions=perms,
        granted_at=row.granted_at,
        withdrawn_at=row.withdrawn_at,
        updated_at=row.updated_at,
    )


@router.get("/citizen/consents", response_model=List[ConsentRecordResponse])
def list_citizen_consents(
    db: Session = Depends(get_db),
    citizen: User = Depends(get_citizen_user),
):
    rows = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == citizen.id)
        .order_by(ConsentRecord.consent_id.desc())
        .all()
    )
    return [_serialize_consent(r) for r in rows]


@router.post("/citizen/consents", response_model=ConsentRecordResponse)
def grant_or_update_citizen_consent(
    payload: ConsentCreateRequest,
    db: Session = Depends(get_db),
    citizen: User = Depends(get_citizen_user),
):
    now = datetime.now(timezone.utc)
    rec = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == citizen.id, ConsentRecord.purpose == payload.purpose.strip())
        .first()
    )
    if rec:
        rec.consent_version = payload.consent_version
        rec.granted = payload.granted
        rec.processing_permissions_json = json.dumps(payload.processing_permissions, ensure_ascii=False)
        if payload.granted:
            rec.granted_at = now
            rec.withdrawn_at = None
        else:
            rec.withdrawn_at = now
    else:
        rec = ConsentRecord(
            user_id=citizen.id,
            purpose=payload.purpose.strip(),
            consent_version=payload.consent_version,
            granted=payload.granted,
            processing_permissions_json=json.dumps(payload.processing_permissions, ensure_ascii=False),
            granted_at=now if payload.granted else None,
            withdrawn_at=None if payload.granted else now,
        )
        db.add(rec)
    db.flush()

    if payload.purpose.strip() in {"MODULE_B_ANONYMIZED_ANALYTICS", "ALL_GOVERNANCE_ANALYTICS"}:
        db.query(Grievance).filter(Grievance.user_id == citizen.id).update(
            {
                "is_anonymized_consented": bool(payload.granted),
                "consent_id": rec.consent_id if payload.granted else None,
            }
        )

    db.add(
        AuditLog(
            action=f"CITIZEN_CONSENT_{'GRANTED' if payload.granted else 'WITHDRAWN'}:{payload.purpose.strip()}",
            user_id=citizen.id,
        )
    )
    db.commit()
    db.refresh(rec)
    if payload.purpose.strip() in {"MODULE_B_ANONYMIZED_ANALYTICS", "ALL_GOVERNANCE_ANALYTICS"}:
        from app.services.indicator_pipeline import trigger_safe_recalculation
        trigger_safe_recalculation(
            db,
            trigger_source="CONSENT_UPDATED",
            source_classification="CONSENTED_CITIZEN_DATA",
            triggered_by=citizen.id,
            force=True,
        )
    return _serialize_consent(rec)


@router.post("/citizen/consents/{consent_id}/withdraw", response_model=ConsentRecordResponse)
def withdraw_citizen_consent(
    consent_id: int,
    db: Session = Depends(get_db),
    citizen: User = Depends(get_citizen_user),
):
    rec = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.consent_id == consent_id, ConsentRecord.user_id == citizen.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Consent record not found.")

    rec.granted = False
    rec.withdrawn_at = datetime.now(timezone.utc)

    # Ensure withdrawn consent prevents future Module B analytics inclusion on citizen's grievances
    db.query(Grievance).filter(Grievance.user_id == citizen.id).update(
        {"is_anonymized_consented": False, "consent_id": None}
    )
    db.add(AuditLog(action=f"CITIZEN_CONSENT_WITHDRAWN:{rec.purpose}", user_id=citizen.id))
    db.commit()
    db.refresh(rec)
    from app.services.indicator_pipeline import trigger_safe_recalculation
    from app.privacy.privacy_service import propagate_consent_withdrawal
    propagate_consent_withdrawal(db, user_id=citizen.id, purpose=rec.purpose)
    trigger_safe_recalculation(
        db,
        trigger_source="CONSENT_WITHDRAWN",
        source_classification="CONSENTED_CITIZEN_DATA",
        triggered_by=citizen.id,
        force=True,
    )
    return _serialize_consent(rec)
