"""Dedicated Citizen Portal tools: Sakala Checker, Multilingual Drafts, PDF/DOCX Export, App Tracker."""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.auth.utils import get_citizen_user
from app.database import get_db
from app.models import AuditLog, ConsentRecord, Grievance, HolidayCalendar, RtiRequest, Service, ServiceApplication, User
from app.schemas import (
    CitizenReminderCreate,
    DocumentExportRequest,
    DocumentTranslateRequest,
    GrievanceRouteRequest,
    MultilingualComplaintRequest,
    MultilingualRtiRequest,
    SakalaCheckRequest,
    ServiceApplicationCreate,
    ServiceApplicationResponse,
    ServiceApplicationUpdate,
)
from app.security import enforce_rate_limit, validate_safe_external_url
from app.services.document_exporter import export_document_docx, export_document_pdf
from app.services.grievance_router import recommend_grievance_route
from app.services.multilingual_writer import (
    SUPPORTED_DOCUMENT_LANGUAGES,
    generate_multilingual_complaint,
    generate_multilingual_rti,
    translate_document_text,
)
from app.services.reminder_service import (
    complete_citizen_reminder,
    create_personal_reminder,
    dismiss_citizen_reminder,
    serialize_reminder,
    sync_citizen_reminders,
)
from app.services.sakala_checker import check_sakala_deadline, ist_today, list_sakala_catalog

router = APIRouter(prefix="/citizen", tags=["Citizen Portal Tools"])

VALID_APP_STATUSES = {
    "DRAFT",
    "SUBMITTED_REPORTED",
    "IN_PROGRESS",
    "DOCUMENTS_REQUIRED",
    "APPROVED",
    "REJECTED",
    "COMPLETED",
    "WITHDRAWN",
    "Submitted",
    "Under Review",
    "Additional Documents Required",
    "Approved",
    "Rejected",
    "Completed",
    "Delayed",
    "Status Unknown",
}


def _serialize_app(row: ServiceApplication, db: Optional[Session] = None) -> ServiceApplicationResponse:
    try:
        timeline = json.loads(row.timeline_json or "[]")
    except Exception:
        timeline = []

    derived_status = None
    overdue = 0
    basis_txt = row.deadline_basis
    if db is not None and row.submission_date:
        is_comp = (row.recorded_status or "").upper() in {"COMPLETED", "APPROVED"} or bool(row.actual_completion_date)
        chk = check_sakala_deadline(
            db,
            service_name=row.service_name,
            submission_date_str=row.submission_date,
            acknowledgment_number=row.gsc_number or row.application_number,
            is_completed=is_comp,
            actual_completion_date_str=row.actual_completion_date,
            reference_date=ist_today(),
        )
        derived_status = chk.get("status")
        overdue = int(chk.get("historical_delay_days") or chk.get("overdue_days") or 0)
        basis_txt = basis_txt or chk.get("calculation_note")

    return ServiceApplicationResponse(
        application_id=row.application_id,
        user_id=row.user_id,
        service_id=row.service_id,
        application_number=row.application_number,
        gsc_number=row.gsc_number,
        department=row.department,
        service_name=row.service_name,
        office_name=row.office_name,
        submission_date=row.submission_date,
        expected_completion_date=row.expected_completion_date,
        actual_completion_date=row.actual_completion_date,
        recorded_status=row.recorded_status,
        derived_deadline_status=derived_status,
        overdue_days=overdue,
        status_verification_source=row.status_verification_source,
        official_tracking_url=row.official_tracking_url,
        related_grievance_id=row.related_grievance_id,
        related_rti_id=row.related_rti_id,
        deadline_basis=basis_txt,
        notes=row.notes,
        timeline=timeline,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


@router.get("/sakala/services")
def get_sakala_services_catalog(
    department: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    return list_sakala_catalog(db=db, department=department, query=q)


@router.post("/sakala/check")
def run_sakala_deadline_check(
    req: SakalaCheckRequest,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    return check_sakala_deadline(
        db=db,
        service_code=req.service_code,
        service_name=req.service_name,
        submission_date_str=req.submission_date,
        acknowledgment_number=req.acknowledgment_number,
        is_completed=req.is_completed,
        actual_completion_date_str=req.actual_completion_date,
        region=req.region,
        day_basis_override=req.day_basis_override,
        verified_extension_days=req.verified_extension_days,
        extension_reference=req.extension_reference,
    )


@router.get("/sakala/holidays")
def list_verified_public_holidays(
    year: Optional[int] = Query(None),
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    q = db.query(HolidayCalendar).filter(HolidayCalendar.verification_status == "VERIFIED")
    if year:
        q = q.filter(HolidayCalendar.applicable_year == year)
    rows = q.order_by(HolidayCalendar.holiday_date.asc()).all()
    return {
        "verified_count": len(rows),
        "holidays": [
            {
                "holiday_date": r.holiday_date,
                "holiday_name": r.holiday_name,
                "applicable_year": r.applicable_year,
                "state_or_region": r.state_or_region,
                "holiday_classification": r.holiday_classification,
                "official_notification_ref": r.official_notification_ref,
                "last_verified_date": r.last_verified_date,
            }
            for r in rows
        ],
    }


@router.post("/routing/recommend")
def get_intelligent_grievance_route(
    req: GrievanceRouteRequest,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    prev_grvs = db.query(Grievance).filter(Grievance.user_id == current_user.id).count()
    sakala = None
    if req.service_code or req.service_name:
        sakala = check_sakala_deadline(
            db,
            service_code=req.service_code,
            service_name=req.service_name,
            submission_date_str=req.submission_date,
            actual_completion_date_str=req.actual_completion_date,
            region=req.region,
        )
    return recommend_grievance_route(
        db,
        query=req.query,
        sakala_check=sakala,
        previous_grievances_count=prev_grvs,
    )


@router.get("/dashboard-summary")
def get_citizen_dashboard_summary(
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    apps = db.query(ServiceApplication).filter(ServiceApplication.user_id == current_user.id).order_by(ServiceApplication.updated_at.desc()).all()
    grvs = db.query(Grievance).filter(Grievance.user_id == current_user.id).order_by(Grievance.updated_at.desc()).all()
    rtis = db.query(RtiRequest).filter(RtiRequest.user_id == current_user.id).order_by(RtiRequest.updated_at.desc()).all()
    reminders = sync_citizen_reminders(db, current_user.id)
    consent = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == current_user.id, ConsentRecord.purpose == "MODULE_B_ANONYMIZED_ANALYTICS")
        .first()
    )

    active_apps = 0
    approaching_apps = 0
    overdue_apps = 0
    completed_apps = 0
    for a in apps:
        ser = _serialize_app(a, db)
        st = (a.recorded_status or "").upper()
        if st in {"COMPLETED", "APPROVED", "WITHDRAWN"} or a.actual_completion_date:
            completed_apps += 1
        else:
            active_apps += 1
            if ser.derived_deadline_status == "Deadline exceeded":
                overdue_apps += 1
            elif ser.derived_deadline_status == "Approaching deadline":
                approaching_apps += 1

    grv_drafts = sum(1 for g in grvs if (g.status or "").lower() == "draft")
    grv_submitted = len(grvs) - grv_drafts
    rti_drafts = sum(1 for r in rtis if (r.status or "").lower() == "draft")

    recent_activity = []
    for a in apps[:3]:
        recent_activity.append({"type": "application", "title": f"{a.service_name} ({a.application_number})", "status": a.recorded_status, "date": a.submission_date})
    for g in grvs[:3]:
        recent_activity.append({"type": "grievance", "title": g.subject or "Grievance Draft", "status": g.status, "date": g.created_at.strftime("%Y-%m-%d") if g.created_at else ""})
    for r in rtis[:3]:
        recent_activity.append({"type": "rti", "title": r.subject or r.department, "status": r.status, "date": r.created_at.strftime("%Y-%m-%d") if r.created_at else ""})

    return {
        "applications": {
            "total": len(apps),
            "active": active_apps,
            "approaching_deadline": approaching_apps,
            "overdue": overdue_apps,
            "completed": completed_apps,
        },
        "grievances": {
            "total": len(grvs),
            "drafts": grv_drafts,
            "submitted_reported": grv_submitted,
        },
        "rti_requests": {
            "total": len(rtis),
            "drafts": rti_drafts,
            "active": len(rtis) - rti_drafts,
        },
        "reminders_count": len(reminders),
        "reminders": [serialize_reminder(rem) for rem in reminders[:8]],
        "consent_active": bool(consent and consent.granted),
        "recent_activity": recent_activity[:6],
    }


@router.get("/reminders")
def get_citizen_reminders(
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    rows = sync_citizen_reminders(db, current_user.id)
    return [serialize_reminder(r) for r in rows]


@router.post("/reminders")
def add_citizen_reminder(
    req: CitizenReminderCreate,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    row = create_personal_reminder(
        db,
        user_id=current_user.id,
        title=req.title,
        message=req.message,
        due_date=req.due_date,
        reminder_type=req.reminder_type,
        related_entity_type=req.related_entity_type,
        related_entity_id=req.related_entity_id,
    )
    return serialize_reminder(row)


@router.post("/reminders/{reminder_id}/dismiss")
def dismiss_my_reminder(
    reminder_id: int,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    row = dismiss_citizen_reminder(db, current_user.id, reminder_id)
    if not row:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    return serialize_reminder(row)


@router.post("/reminders/{reminder_id}/complete")
def complete_my_reminder(
    reminder_id: int,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    row = complete_citizen_reminder(db, current_user.id, reminder_id)
    if not row:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    return serialize_reminder(row)


@router.get("/documents/languages")
def get_supported_document_languages(
    current_user: User = Depends(get_citizen_user),
) -> Dict[str, Any]:
    return {
        "languages": SUPPORTED_DOCUMENT_LANGUAGES,
        "supports_custom_language": True,
        "gemini_live_available": janadrishti_ai.has_api,
        "offline_fallback_languages": ["English", "Kannada"],
    }


@router.post("/complaints/generate", dependencies=[Depends(enforce_rate_limit)])
def generate_citizen_complaint_draft(
    req: MultilingualComplaintRequest,
    current_user: User = Depends(get_citizen_user),
) -> Dict[str, Any]:
    return generate_multilingual_complaint(req.model_dump())


@router.post("/rti/generate", dependencies=[Depends(enforce_rate_limit)])
def generate_citizen_rti_draft(
    req: MultilingualRtiRequest,
    current_user: User = Depends(get_citizen_user),
) -> Dict[str, Any]:
    return generate_multilingual_rti(req.model_dump())


@router.post("/documents/translate", dependencies=[Depends(enforce_rate_limit)])
def translate_citizen_document(
    req: DocumentTranslateRequest,
    current_user: User = Depends(get_citizen_user),
) -> Dict[str, Any]:
    return translate_document_text(req.text, req.target_language, req.doc_type)


@router.post("/documents/export")
def export_citizen_document(
    req: DocumentExportRequest,
    current_user: User = Depends(get_citizen_user),
):
    fmt = req.format.strip().lower()
    safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in (req.title or "janadrishti_document"))[:50]

    if fmt == "pdf":
        pdf_bytes = export_document_pdf(req.title, req.content, req.language)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}.pdf"'},
        )
    if fmt == "docx":
        docx_bytes = export_document_docx(req.title, req.content, req.language)
        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}.docx"'},
        )
    if fmt == "txt":
        return Response(
            content=req.content.encode("utf-8"),
            media_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}.txt"'},
        )
    raise HTTPException(status_code=400, detail="Unsupported export format. Choose 'pdf', 'docx', or 'txt'.")


# --- Application Tracker (Distinct from Grievances) ---
@router.get("/applications", response_model=List[ServiceApplicationResponse])
def list_citizen_applications(
    status: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    query = db.query(ServiceApplication).filter(ServiceApplication.user_id == current_user.id)
    if status:
        query = query.filter(ServiceApplication.recorded_status == status)
    rows = query.order_by(ServiceApplication.created_at.desc()).all()
    if q and q.strip():
        ql = q.strip().lower()
        rows = [
            r for r in rows
            if ql in r.application_number.lower()
            or ql in (r.gsc_number or "").lower()
            or ql in r.service_name.lower()
            or ql in r.department.lower()
        ]
    return [_serialize_app(r, db) for r in rows]


@router.post("/applications", response_model=ServiceApplicationResponse)
def create_citizen_application(
    app_in: ServiceApplicationCreate,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    if app_in.recorded_status not in VALID_APP_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid recorded status: {app_in.recorded_status}")

    tracking_url = app_in.official_tracking_url or "https://sakala.kar.nic.in/"
    ok, safe_url = validate_safe_external_url(tracking_url)
    if not ok:
        raise HTTPException(status_code=400, detail=f"Unsafe tracking URL rejected: {safe_url}")

    # Auto-derive expected completion date & deadline basis from verified Sakala rule if omitted
    expected_date = app_in.expected_completion_date
    sla_check = check_sakala_deadline(
        db=db,
        service_name=app_in.service_name,
        submission_date_str=app_in.submission_date,
        actual_completion_date_str=app_in.actual_completion_date,
    )
    if not expected_date:
        expected_date = sla_check.get("expected_completion_date")

    matched_svc = (
        db.query(Service).filter(Service.service_name.like(f"%{app_in.service_name}%")).first()
        if not app_in.service_id
        else db.query(Service).filter(Service.service_id == app_in.service_id).first()
    )

    timeline = [
        {
            "date": app_in.submission_date,
            "event": f"Application {app_in.application_number} recorded ({app_in.recorded_status})",
            "status": app_in.recorded_status,
            "source": app_in.status_verification_source or "CITIZEN_REPORTED",
        }
    ]

    row = ServiceApplication(
        user_id=current_user.id,
        service_id=matched_svc.service_id if matched_svc else app_in.service_id,
        application_number=app_in.application_number.strip(),
        gsc_number=app_in.gsc_number.strip() if app_in.gsc_number else None,
        department=app_in.department.strip(),
        service_name=app_in.service_name.strip(),
        office_name=app_in.office_name.strip() if app_in.office_name else None,
        submission_date=app_in.submission_date.strip(),
        expected_completion_date=expected_date,
        actual_completion_date=app_in.actual_completion_date.strip() if app_in.actual_completion_date else None,
        recorded_status=app_in.recorded_status,
        status_verification_source=app_in.status_verification_source or "CITIZEN_REPORTED",
        official_tracking_url=safe_url,
        deadline_basis=sla_check.get("calculation_note"),
        notes=app_in.notes,
        timeline_json=json.dumps(timeline),
    )
    db.add(row)
    db.add(AuditLog(user_id=current_user.id, action="CREATE_SERVICE_APPLICATION"))
    db.commit()
    db.refresh(row)
    return _serialize_app(row, db)


@router.patch("/applications/{application_id}", response_model=ServiceApplicationResponse)
def update_citizen_application(
    application_id: int,
    app_in: ServiceApplicationUpdate,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(ServiceApplication)
        .filter(ServiceApplication.application_id == application_id, ServiceApplication.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Service application not found")

    try:
        timeline = json.loads(row.timeline_json or "[]")
    except Exception:
        timeline = []

    if app_in.recorded_status is not None:
        if app_in.recorded_status not in VALID_APP_STATUSES:
            raise HTTPException(status_code=400, detail=f"Invalid status: {app_in.recorded_status}")
        row.recorded_status = app_in.recorded_status
        row.status_verification_source = "UNKNOWN" if app_in.recorded_status == "Status Unknown" else "CITIZEN_REPORTED"
        timeline.append({
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "event": app_in.timeline_event or f"Status manually updated to {app_in.recorded_status}",
            "status": app_in.recorded_status,
            "source": row.status_verification_source,
        })
    elif app_in.timeline_event:
        timeline.append({
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "event": app_in.timeline_event,
            "status": row.recorded_status,
            "source": row.status_verification_source,
        })

    if app_in.gsc_number is not None:
        row.gsc_number = app_in.gsc_number
    if app_in.office_name is not None:
        row.office_name = app_in.office_name
    if app_in.expected_completion_date is not None:
        row.expected_completion_date = app_in.expected_completion_date
    if app_in.actual_completion_date is not None:
        row.actual_completion_date = app_in.actual_completion_date
    if app_in.related_grievance_id is not None:
        row.related_grievance_id = app_in.related_grievance_id
    if app_in.related_rti_id is not None:
        row.related_rti_id = app_in.related_rti_id
    if app_in.notes is not None:
        row.notes = app_in.notes

    row.timeline_json = json.dumps(timeline)
    db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_app(row, db)


@router.delete("/applications/{application_id}")
def delete_citizen_application(
    application_id: int,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(ServiceApplication)
        .filter(ServiceApplication.application_id == application_id, ServiceApplication.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Service application not found")

    db.delete(row)
    db.commit()
    return {"message": "Application deleted successfully"}
