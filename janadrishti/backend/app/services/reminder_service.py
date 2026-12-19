"""Phase 4 In-Application Citizen Reminders & Statutory Deadline Follow-up Service."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models import CitizenReminder, RtiRequest, ServiceApplication
from app.services.sakala_checker import check_sakala_deadline, ist_today


def _upsert_entity_reminder(
    db: Session,
    *,
    user_id: int,
    reminder_type: str,
    entity_type: str,
    entity_id: int,
    title: str,
    message: str,
    due_date: Optional[str],
    is_statutory_deadline: bool,
) -> None:
    existing = (
        db.query(CitizenReminder)
        .filter(
            CitizenReminder.user_id == user_id,
            CitizenReminder.related_entity_type == entity_type,
            CitizenReminder.related_entity_id == entity_id,
            CitizenReminder.reminder_type == reminder_type,
        )
        .first()
    )
    if existing:
        if not existing.is_dismissed and not existing.is_completed:
            existing.title = title
            existing.message = message
            existing.due_date = due_date
            existing.is_statutory_deadline = is_statutory_deadline
        return

    db.add(
        CitizenReminder(
            user_id=user_id,
            reminder_type=reminder_type,
            related_entity_type=entity_type,
            related_entity_id=entity_id,
            title=title[:200],
            message=message,
            due_date=due_date,
            is_statutory_deadline=is_statutory_deadline,
        )
    )


def sync_citizen_reminders(db: Session, user_id: int) -> List[CitizenReminder]:
    """Synchronize in-app reminders from citizen's active Applications & RTI requests."""
    today = ist_today()

    apps = (
        db.query(ServiceApplication)
        .filter(ServiceApplication.user_id == user_id)
        .all()
    )
    for app_row in apps:
        if (app_row.recorded_status or "").upper() in {"COMPLETED", "APPROVED", "WITHDRAWN"} or app_row.actual_completion_date:
            continue
        sla = check_sakala_deadline(
            db,
            service_name=app_row.service_name,
            submission_date_str=app_row.submission_date,
            acknowledgment_number=app_row.gsc_number or app_row.application_number,
            reference_date=today,
        )
        if sla.get("status") == "Deadline exceeded":
            _upsert_entity_reminder(
                db,
                user_id=user_id,
                reminder_type="OVERDUE_APPLICATION",
                entity_type="application",
                entity_id=app_row.application_id,
                title=f"Overdue Sakala Deadline: {app_row.service_name}",
                message=(
                    f"Application {app_row.application_number} has exceeded its expected Sakala date "
                    f"({sla.get('expected_completion_date')}) by {sla.get('overdue_days')} statutory day(s). "
                    "Consider Sakala Form-1 appeal or Janaspandana escalation."
                ),
                due_date=sla.get("expected_completion_date"),
                is_statutory_deadline=True,
            )
        elif sla.get("status") == "Approaching deadline":
            _upsert_entity_reminder(
                db,
                user_id=user_id,
                reminder_type="SERVICE_DEADLINE",
                entity_type="application",
                entity_id=app_row.application_id,
                title=f"Upcoming Sakala Deadline: {app_row.service_name}",
                message=(
                    f"Application {app_row.application_number} has {sla.get('remaining_days')} day(s) remaining "
                    f"before expected completion on {sla.get('expected_completion_date')}."
                ),
                due_date=sla.get("expected_completion_date"),
                is_statutory_deadline=True,
            )

    rtis = db.query(RtiRequest).filter(RtiRequest.user_id == user_id).all()
    for rti in rtis:
        if (rti.status or "").lower() in {"response received", "closed", "first appeal filed"}:
            continue
        if rti.submitted_at and rti.response_deadline:
            try:
                dl = date.fromisoformat(rti.response_deadline[:10])
            except ValueError:
                continue
            diff = (dl - today).days
            if diff <= 5:
                _upsert_entity_reminder(
                    db,
                    user_id=user_id,
                    reminder_type="RTI_RESPONSE_DEADLINE",
                    entity_type="rti",
                    entity_id=rti.rti_id,
                    title=f"RTI Statutory Deadline: {rti.subject or rti.department}",
                    message=(
                        f"Statutory RTI 30-day PIO response due on {rti.response_deadline}. "
                        + ("Deadline has passed — you may consider a Section 19(1) First Appeal." if diff < 0 else f"{diff} calendar day(s) remaining.")
                    ),
                    due_date=rti.response_deadline,
                    is_statutory_deadline=True,
                )

    db.commit()
    return (
        db.query(CitizenReminder)
        .filter(
            CitizenReminder.user_id == user_id,
            CitizenReminder.is_dismissed.is_(False),
        )
        .order_by(CitizenReminder.is_completed.asc(), CitizenReminder.due_date.asc(), CitizenReminder.reminder_id.desc())
        .all()
    )


def serialize_reminder(r: CitizenReminder) -> Dict[str, Any]:
    return {
        "reminder_id": r.reminder_id,
        "reminder_type": r.reminder_type,
        "related_entity_type": r.related_entity_type,
        "related_entity_id": r.related_entity_id,
        "title": r.title,
        "message": r.message,
        "due_date": r.due_date,
        "is_statutory_deadline": bool(r.is_statutory_deadline),
        "reminder_scope_label": "Statutory Deadline Reference" if r.is_statutory_deadline else "Personal Citizen Reminder",
        "delivery_channel": "in_app_only",
        "is_dismissed": bool(r.is_dismissed),
        "is_completed": bool(r.is_completed),
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def create_personal_reminder(
    db: Session,
    *,
    user_id: int,
    title: str,
    message: str,
    due_date: Optional[str] = None,
    reminder_type: str = "CITIZEN_CUSTOM",
    related_entity_type: Optional[str] = "custom",
    related_entity_id: Optional[int] = None,
) -> CitizenReminder:
    row = CitizenReminder(
        user_id=user_id,
        reminder_type=reminder_type,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        title=title.strip()[:200],
        message=message.strip(),
        due_date=due_date.strip() if due_date else None,
        is_statutory_deadline=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def dismiss_citizen_reminder(db: Session, user_id: int, reminder_id: int) -> Optional[CitizenReminder]:
    row = (
        db.query(CitizenReminder)
        .filter(CitizenReminder.reminder_id == reminder_id, CitizenReminder.user_id == user_id)
        .first()
    )
    if not row:
        return None
    row.is_dismissed = True
    row.dismissed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return row


def complete_citizen_reminder(db: Session, user_id: int, reminder_id: int) -> Optional[CitizenReminder]:
    row = (
        db.query(CitizenReminder)
        .filter(CitizenReminder.reminder_id == reminder_id, CitizenReminder.user_id == user_id)
        .first()
    )
    if not row:
        return None
    row.is_completed = True
    db.commit()
    db.refresh(row)
    return row
