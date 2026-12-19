import json
from datetime import date, datetime, timedelta, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import AuditLog, RtiRequest, User
from app.schemas import RtiCreate, RtiResponse, RtiUpdate
from app.auth.utils import get_citizen_user

router = APIRouter(prefix="/rti", tags=["RTI Draft Generator"])

VALID_RTI_STATUSES = {
    "Draft",
    "Submitted",
    "Acknowledged",
    "Response Received",
    "First Appeal Filed",
    "Closed",
}


def _compute_rti_deadline(submitted_at: str | None) -> str | None:
    if not submitted_at:
        return None
    try:
        dt = date.fromisoformat(submitted_at.strip()[:10])
        return (dt + timedelta(days=30)).isoformat()
    except Exception:
        return None


def _serialize_rti(r: RtiRequest) -> RtiResponse:
    try:
        items = json.loads(r.information_items_json or "[]")
    except Exception:
        items = []
    try:
        sh = json.loads(r.status_history_json or "[]")
    except Exception:
        sh = []
    try:
        rh = json.loads(r.revision_history_json or "[]")
    except Exception:
        rh = []
    return RtiResponse(
        rti_id=r.rti_id,
        user_id=r.user_id,
        applicant_name=r.applicant_name,
        public_authority=r.public_authority,
        pio_details=r.pio_details,
        subject=r.subject,
        information_items=items if isinstance(items, list) else [],
        time_period=r.time_period,
        file_reference_number=r.file_reference_number,
        application_id=r.application_id,
        delivery_mode=r.delivery_mode,
        document_language=r.document_language or "English",
        generated_rti=r.generated_rti,
        department=r.department,
        status=r.status,
        acknowledgment_number=r.acknowledgment_number,
        submitted_at=r.submitted_at,
        response_deadline=r.response_deadline,
        response_received=r.response_received,
        response_received_at=r.response_received_at,
        partial_response_notes=r.partial_response_notes,
        rejection_reason=r.rejection_reason,
        appeal_info=r.appeal_info,
        is_first_appeal=bool(r.is_first_appeal),
        deadline_rule_verified=bool(r.deadline_rule_verified),
        status_history=sh if isinstance(sh, list) else [],
        revision_history=rh if isinstance(rh, list) else [],
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


@router.get("", response_model=List[RtiResponse])
def get_user_rtis(
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    rtis = (
        db.query(RtiRequest)
        .filter(RtiRequest.user_id == current_user.id)
        .order_by(RtiRequest.created_at.desc())
        .all()
    )
    return [_serialize_rti(r) for r in rtis]


@router.post("", response_model=RtiResponse)
def create_rti(
    rti_in: RtiCreate,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    status_val = rti_in.status if rti_in.status in VALID_RTI_STATUSES else "Draft"
    if status_val == "Submitted":
        status_val = "Draft"  # Locally created drafts never auto-mark Submitted without explicit submission details
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    new_rti = RtiRequest(
        user_id=current_user.id,
        applicant_name=rti_in.applicant_name,
        public_authority=rti_in.public_authority,
        pio_details=rti_in.pio_details,
        subject=rti_in.subject,
        information_items_json=json.dumps(rti_in.information_items or [], ensure_ascii=False),
        time_period=rti_in.time_period,
        file_reference_number=rti_in.file_reference_number,
        application_id=rti_in.application_id,
        delivery_mode=rti_in.delivery_mode,
        document_language=rti_in.document_language,
        generated_rti=rti_in.generated_rti,
        department=rti_in.department,
        is_first_appeal=bool(rti_in.is_first_appeal),
        status_history_json=json.dumps([{"date": now_iso, "status": status_val, "source": "LOCAL_DRAFT"}]),
        revision_history_json=json.dumps([{"date": now_iso, "note": "Initial RTI draft saved"}]),
        status=status_val,
    )
    db.add(new_rti)
    db.commit()
    db.refresh(new_rti)

    db.add(AuditLog(user_id=current_user.id, action="CREATE_RTI"))
    db.commit()
    return _serialize_rti(new_rti)


@router.patch("/{rti_id}", response_model=RtiResponse)
def update_rti(
    rti_id: int,
    rti_in: RtiUpdate,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    r = (
        db.query(RtiRequest)
        .filter(RtiRequest.rti_id == rti_id, RtiRequest.user_id == current_user.id)
        .first()
    )
    if not r:
        raise HTTPException(status_code=404, detail="RTI Application not found")

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    try:
        sh = json.loads(r.status_history_json or "[]")
    except Exception:
        sh = []
    try:
        rh = json.loads(r.revision_history_json or "[]")
    except Exception:
        rh = []

    if rti_in.generated_rti is not None and rti_in.generated_rti != r.generated_rti:
        r.generated_rti = rti_in.generated_rti
        rh.append({"date": now_iso, "note": "RTI text revised"})
    if rti_in.subject is not None:
        r.subject = rti_in.subject
    if rti_in.acknowledgment_number is not None:
        r.acknowledgment_number = rti_in.acknowledgment_number
    if rti_in.submitted_at is not None:
        r.submitted_at = rti_in.submitted_at
        if not rti_in.response_deadline:
            r.response_deadline = _compute_rti_deadline(rti_in.submitted_at)
            r.deadline_rule_verified = bool(r.response_deadline)
    if rti_in.response_deadline is not None:
        r.response_deadline = rti_in.response_deadline
    if rti_in.response_received is not None:
        r.response_received = rti_in.response_received
    if rti_in.response_received_at is not None:
        r.response_received_at = rti_in.response_received_at
    if rti_in.partial_response_notes is not None:
        r.partial_response_notes = rti_in.partial_response_notes
    if rti_in.rejection_reason is not None:
        r.rejection_reason = rti_in.rejection_reason
    if rti_in.appeal_info is not None:
        r.appeal_info = rti_in.appeal_info
    if rti_in.is_first_appeal is not None:
        r.is_first_appeal = rti_in.is_first_appeal
    if rti_in.application_id is not None:
        r.application_id = rti_in.application_id
    if rti_in.status is not None:
        if rti_in.status not in VALID_RTI_STATUSES:
            raise HTTPException(status_code=400, detail=f"Invalid RTI status '{rti_in.status}'.")
        if rti_in.status == "Submitted" and not (r.acknowledgment_number or r.submitted_at):
            raise HTTPException(
                status_code=400,
                detail="Please record your submission date or official acknowledgment number before marking an RTI as Submitted.",
            )
        r.status = rti_in.status
        sh.append({"date": now_iso, "status": r.status, "source": "CITIZEN_REPORTED" if r.status != "Draft" else "LOCAL_DRAFT"})

    r.status_history_json = json.dumps(sh)
    r.revision_history_json = json.dumps(rh)

    db.add(r)
    db.commit()
    db.refresh(r)
    if (r.source_classification or "CONSENTED_CITIZEN_DATA") == "CONSENTED_CITIZEN_DATA" and (
        rti_in.status is not None or rti_in.subject is not None
    ):
        from app.services.indicator_pipeline import trigger_safe_recalculation
        trigger_safe_recalculation(
            db,
            trigger_source="RTI_UPDATED",
            source_classification="CONSENTED_CITIZEN_DATA",
            triggered_by=current_user.id,
        )
    return _serialize_rti(r)


@router.delete("/{rti_id}")
def delete_rti(
    rti_id: int,
    current_user: User = Depends(get_citizen_user),
    db: Session = Depends(get_db),
):
    r = (
        db.query(RtiRequest)
        .filter(RtiRequest.rti_id == rti_id, RtiRequest.user_id == current_user.id)
        .first()
    )
    if not r:
        raise HTTPException(status_code=404, detail="RTI Application not found")
    db.delete(r)
    db.commit()
    return {"message": "RTI Draft deleted successfully"}
