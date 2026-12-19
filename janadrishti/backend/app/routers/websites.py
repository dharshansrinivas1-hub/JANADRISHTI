"""Verified Government Website Registry API (Public lookup + Admin maintenance)."""

import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.utils import get_admin_user
from app.database import get_db
from app.models import AuditLog, GovernmentWebsite, User
from app.registry.websites import (
    _serialize_website_row,
    list_all_websites,
    resolve_website_candidates,
)
from app.schemas import WebsiteCreate, WebsiteResponse, WebsiteUpdate
from app.security import validate_safe_external_url

router = APIRouter(prefix="/websites", tags=["Government Website Registry"])


@router.get("", response_model=List[WebsiteResponse])
def get_websites(
    q: Optional[str] = Query(None, description="Search portals by name, Kannada name, or keyword"),
    official_only: bool = Query(True, description="Only return official government portals"),
    db: Session = Depends(get_db),
):
    if q and q.strip():
        matches = resolve_website_candidates(q.strip(), db=db, include_general=not official_only)
        return [site for _, site in matches]
    return list_all_websites(db=db, include_general=not official_only)


@router.get("/resolve")
def resolve_website(
    q: str = Query(..., min_length=1, description="Natural-language portal query"),
    include_general: bool = Query(True),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    matches = resolve_website_candidates(q, db=db, include_general=include_general)
    return {
        "query": q,
        "count": len(matches),
        "best_match": matches[0][1] if matches else None,
        "candidates": [site for _, site in matches[:5]],
    }


@router.post("", response_model=WebsiteResponse, status_code=status.HTTP_201_CREATED)
def create_website(
    site_in: WebsiteCreate,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    ok, safe_url = validate_safe_external_url(site_in.verified_url)
    if not ok:
        raise HTTPException(status_code=400, detail=f"Unsafe URL rejected: {safe_url}")

    existing = db.query(GovernmentWebsite).filter(GovernmentWebsite.slug == site_in.slug).first()
    if existing:
        raise HTTPException(status_code=400, detail="Website slug already exists")

    row = GovernmentWebsite(
        slug=site_in.slug.strip().lower(),
        website_name=site_in.website_name.strip(),
        verified_url=safe_url,
        alternative_names=json.dumps(site_in.alternative_names, ensure_ascii=False),
        kannada_names=json.dumps(site_in.kannada_names, ensure_ascii=False),
        search_keywords=json.dumps(site_in.search_keywords, ensure_ascii=False),
        department=site_in.department.strip(),
        description=site_in.description.strip(),
        available_services=json.dumps(site_in.available_services, ensure_ascii=False),
        verification_date=site_in.verification_date,
        verification_status=site_in.verification_status,
        source=site_in.source,
        is_official=site_in.is_official,
    )
    db.add(row)
    db.add(AuditLog(user_id=admin.id, action=f"CREATE_WEBSITE:{row.slug}"))
    db.commit()
    db.refresh(row)
    return _serialize_website_row(row)


@router.put("/{website_id}", response_model=WebsiteResponse)
def update_website(
    website_id: int,
    site_in: WebsiteUpdate,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    row = db.query(GovernmentWebsite).filter(GovernmentWebsite.id == website_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Website not found")

    if site_in.verified_url is not None:
        ok, safe_url = validate_safe_external_url(site_in.verified_url)
        if not ok:
            raise HTTPException(status_code=400, detail=f"Unsafe URL rejected: {safe_url}")
        row.verified_url = safe_url

    for field in ("website_name", "department", "description", "verification_date", "verification_status", "source"):
        val = getattr(site_in, field)
        if val is not None:
            setattr(row, field, val)

    for json_field in ("alternative_names", "kannada_names", "search_keywords", "available_services"):
        val = getattr(site_in, json_field)
        if val is not None:
            setattr(row, json_field, json.dumps(val, ensure_ascii=False))

    if site_in.is_official is not None:
        row.is_official = site_in.is_official

    db.add(row)
    db.add(AuditLog(user_id=admin.id, action=f"UPDATE_WEBSITE:{row.slug}"))
    db.commit()
    db.refresh(row)
    return _serialize_website_row(row)


@router.delete("/{website_id}")
def delete_website(
    website_id: int,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    row = db.query(GovernmentWebsite).filter(GovernmentWebsite.id == website_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Website not found")

    slug = row.slug
    db.delete(row)
    db.add(AuditLog(user_id=admin.id, action=f"DELETE_WEBSITE:{slug}"))
    db.commit()
    return {"message": "Website deleted successfully"}
