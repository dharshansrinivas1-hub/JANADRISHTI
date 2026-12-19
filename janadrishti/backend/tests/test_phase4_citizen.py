"""Comprehensive Phase 4 test suite: Sakala deterministic deadlines, Holiday Calendar governance,
Compensation boundaries, Intelligent Routing, Lifecycle/Reminders/Consent, Multilingual Exports & RBAC/IDOR."""
import json
import os
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth.utils import get_password_hash
from app.database import Base, ensure_schema_upgrades, get_db
from app.main import app
from app.models import ConsentRecord, Grievance, HolidayCalendar, RtiRequest, User
from app.services.grievance_router import extract_citizen_issue_entities, recommend_grievance_route
from app.services.knowledge_pipeline import bootstrap_verified_baseline_knowledge
from app.services.sakala_checker import (
    add_statutory_days,
    assess_compensation_eligibility,
    check_sakala_deadline,
    count_statutory_days_between,
)

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_phase4_citizen.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module", autouse=True)
def setup_phase4_db():
    prev_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)

    db = TestingSessionLocal()
    try:
        db.add_all([
            User(
                id=1,
                name="Phase4 Admin",
                email="p4admin@janadrishti.in",
                password=get_password_hash("AdminP4#Secure1"),
                role="ADMIN",
            ),
            User(
                id=2,
                name="Phase4 Citizen One",
                email="p4citizen1@gmail.com",
                password=get_password_hash("CitizenP4#One1"),
                role="CITIZEN",
            ),
            User(
                id=3,
                name="Phase4 Citizen Two",
                email="p4citizen2@gmail.com",
                password=get_password_hash("CitizenP4#Two2"),
                role="CITIZEN",
            ),
            User(
                id=4,
                name="Phase4 Officer",
                email="p4officer@sakala.gov.in",
                password=get_password_hash("OfficerP4#Sec1"),
                role="OVERSIGHT_OFFICER",
                file_analytics_authorized=True,
            ),
        ])
        db.commit()
        bootstrap_verified_baseline_knowledge(db, allow_external_embed=False)
    finally:
        db.close()

    yield

    app.dependency_overrides.clear()
    if prev_override is not None:
        app.dependency_overrides[get_db] = prev_override
    engine.dispose()
    if os.path.exists("./test_phase4_citizen.db"):
        os.remove("./test_phase4_citizen.db")


client = TestClient(app)


def _login(email: str, password: str) -> dict:
    resp = client.post("/api/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_deterministic_day_counting_boundaries():
    """Verify calendar days, Mon-Sat working days, optional 2nd/4th Saturday rule, leap year, month-end & year-end."""
    # Calendar days include Sundays
    d_cal, _ = add_statutory_days(date(2026, 1, 29), 5, day_basis="calendar_days")
    assert d_cal == date(2026, 2, 3)
    # Mon-Sat working days skip Sunday (2026-01-30 Fri + 3 working days = Sat Jan31, Mon Feb2, Tue Feb3)
    d_ms, _ = add_statutory_days(date(2026, 1, 30), 3, day_basis="working_days_mon_sat")
    assert d_ms == date(2026, 2, 3)
    # Year-end boundary (2025-12-31 Wed + 3 working days = Thu Jan1, Fri Jan2, Sat Jan3 -> 2026-01-03)
    d_ye, _ = add_statutory_days(date(2025, 12, 31), 3, day_basis="working_days_mon_sat")
    assert d_ye == date(2026, 1, 3)
    # Leap year crossing Feb 29, 2024 (Thu Feb29, Fri Mar1, Sat Mar2, Mon Mar4)
    elapsed, _ = count_statutory_days_between(date(2024, 2, 26), date(2024, 3, 4), day_basis="working_days_mon_sat")
    assert elapsed == 6  # Tue27, Wed28, Thu29, Fri1, Sat2, Mon4
    # Saturday is NOT treated as a holiday globally; 2nd Saturday (2026-02-14) skipped only when explicitly enabled
    d_sat_no, _ = add_statutory_days(
        date(2026, 2, 13), 1, day_basis="working_days_mon_sat", exclude_second_fourth_saturday=False
    )
    assert d_sat_no == date(2026, 2, 14)
    d_sat_yes, _ = add_statutory_days(
        date(2026, 2, 13), 1, day_basis="working_days_mon_sat", exclude_second_fourth_saturday=True
    )
    assert d_sat_yes == date(2026, 2, 16)


def test_holiday_calendar_governance_and_sakala_integration():
    """Unverified holiday calendar triggers explicit uncertainty; only VERIFIED holidays adjust deadlines."""
    cit_headers = _login("p4citizen1@gmail.com", "CitizenP4#One1")
    adm_headers = _login("p4admin@janadrishti.in", "AdminP4#Secure1")

    # Before verified holidays exist -> explicit uncertainty warning & holiday_calendar_verified=False
    r_unverified = client.post(
        "/api/citizen/sakala/check",
        headers=cit_headers,
        json={"service_code": "REV-INCOME", "submission_date": "2026-01-23"},
    )
    assert r_unverified.status_code == 200
    d0 = r_unverified.json()
    assert d0["holiday_calendar_verified"] is False
    assert d0["holiday_uncertainty_note"]
    assert d0["compensation_assessment"]["eligibility_status"] in {
        "Requires official determination",
        "Not eligible under the verified rule",
    }

    # Citizen cannot import holidays (RBAC 403)
    assert (
        client.post(
            "/api/admin/holidays/import",
            headers=cit_headers,
            json={"items": [{"holiday_date": "2026-01-26", "holiday_name": "Republic Day"}]},
        ).status_code
        == 403
    )

    # Admin imports 2026-01-26 (Republic Day) and 2026-01-27 (Test Unverified Holiday) -> starts PENDING_VERIFICATION
    imp = client.post(
        "/api/admin/holidays/import",
        headers=adm_headers,
        json={
            "items": [
                {
                    "holiday_date": "2026-01-26",
                    "holiday_name": "Republic Day",
                    "state_or_region": "Karnataka",
                    "holiday_classification": "NATIONAL",
                    "official_notification_ref": "DPAR 12 HHL 2025",
                },
                {
                    "holiday_date": "2026-01-27",
                    "holiday_name": "Pending Unverified Holiday",
                    "state_or_region": "Karnataka",
                },
            ]
        },
    )
    assert imp.status_code == 200
    hols = imp.json()
    assert all(h["verification_status"] == "PENDING_VERIFICATION" for h in hols)

    # Verify ONLY Republic Day (2026-01-26); leave 2026-01-27 pending
    rep_id = next(h["holiday_id"] for h in hols if h["holiday_date"] == "2026-01-26")
    ver = client.patch(
        f"/api/admin/holidays/{rep_id}/status",
        headers=adm_headers,
        json={"verification_status": "VERIFIED"},
    )
    assert ver.status_code == 200 and ver.json()["verification_status"] == "VERIFIED"

    # Citizen holiday endpoint lists ONLY verified holidays
    cit_hols = client.get("/api/citizen/sakala/holidays?year=2026", headers=cit_headers).json()
    assert cit_hols["verified_count"] == 1
    assert cit_hols["holidays"][0]["holiday_date"] == "2026-01-26"

    # Check deadline from 2026-01-23 (7 working days: Sat24, Tue27, Wed28, Thu29, Fri30, Sat31, Mon Feb2)
    r_ver = client.post(
        "/api/citizen/sakala/check",
        headers=cit_headers,
        json={
            "service_code": "REV-INCOME",
            "submission_date": "2026-01-23",
            "verified_extension_days": 1,
            "extension_reference": "EXT-DC-01",
        },
    )
    assert r_ver.status_code == 200
    d1 = r_ver.json()
    assert d1["holiday_calendar_verified"] is True
    assert d1["skipped_expected_holidays_count"] >= 1
    assert d1["effective_sla_days"] == 8  # 7 + 1 extension
    assert d1["expected_completion_date"] == "2026-02-03"


def test_completed_application_stop_and_compensation_boundaries():
    """Delay must stop at actual_completion_date; missing rules return Insufficient information (never 15d)."""
    db = TestingSessionLocal()
    try:
        # Completed overdue historical application (2026-01-01 to 2026-01-16 on 7d SLA)
        res_comp = check_sakala_deadline(
            db,
            service_code="REV-INCOME",
            submission_date_str="2026-01-01",
            is_completed=True,
            actual_completion_date_str="2026-01-16",
            reference_date=date(2026, 6, 1),
        )
        assert res_comp["status"] == "Completed"
        assert res_comp["historical_delay_days"] == 6  # Jan 2..16 has 13 working days (Jan 4 & 11 Sundays), SLA 7 -> 6 overdue
        assert res_comp["overdue_days"] == 0
        comp_assess = res_comp["compensation_assessment"]
        assert comp_assess["eligibility_status"] == "Potential eligibility"
        assert comp_assess["indicative_amount"] == 120.0  # 6 * Rs 20
        assert "not an approved government payout" in comp_assess["notice"].lower()

        # Unknown service NEVER invents 15 days
        res_unknown = check_sakala_deadline(db, service_name="Imaginary Hovercraft License", submission_date_str="2026-01-01")
        assert res_unknown["rule_verified"] is False
        assert res_unknown["sla_days"] is None
        assert res_unknown["status"] == "Insufficient information"
        assert res_unknown["compensation_assessment"]["eligibility_status"] == "Insufficient information"

        # Rule without compensation rate returns Requires official determination
        no_rate_comp = assess_compensation_eligibility(
            {"statutory_act": "General Citizen Charter"}, status="Deadline exceeded", overdue_days=5, holiday_calendar_verified=True
        )
        assert no_rate_comp["eligibility_status"] == "Requires official determination"
    finally:
        db.close()


def test_grievance_routing_and_synthetic_scenarios():
    """Verify all routing mechanisms, Lokayukta restraint, RTI separation, and 10 synthetic demonstration scenarios."""
    data_path = Path(__file__).resolve().parent / "data" / "phase4_synthetic_scenarios.json"
    bundle = json.loads(data_path.read_text(encoding="utf-8"))
    assert bundle["dataset_classification"] == "SYNTHETIC_DEMONSTRATION"
    assert len(bundle["scenarios"]) == 10

    db = TestingSessionLocal()
    try:
        # SCN-01 Overdue verified Sakala -> SAKALA_APPEAL
        s1 = bundle["scenarios"][0]
        ent1 = extract_citizen_issue_entities(s1["description"], prior_context={
            "active_service_code": s1["service_code"],
            "active_service_name": s1["service_name"],
            "submission_date": s1["submission_date"],
        })
        r1 = recommend_grievance_route(db, query=s1["description"], extracted=ent1)
        assert r1["recommended_mechanism"] == "SAKALA_APPEAL"

        # SCN-02 Unverified service -> IPGRS (never unverified Sakala appeal)
        s2 = bundle["scenarios"][1]
        ent2 = extract_citizen_issue_entities(s2["description"], prior_context={
            "active_service_name": s2["service_name"],
            "submission_date": s2["submission_date"],
        })
        r2 = recommend_grievance_route(db, query=s2["description"], extracted=ent2)
        assert r2["recommended_mechanism"] == "IPGRS"

        # SCN-03 Unexplained rejection -> IPGRS + RTI alt
        s3 = bundle["scenarios"][2]
        r3 = recommend_grievance_route(db, query=s3["description"])
        assert r3["recommended_mechanism"] == "IPGRS"
        assert any(a["mechanism"] == "RTI" for a in r3["alternatives"])

        # SCN-04 File movement question -> RTI
        s4 = bundle["scenarios"][3]
        r4 = recommend_grievance_route(db, query=s4["description"])
        assert r4["recommended_mechanism"] == "RTI"

        # SCN-05 Simple delay must NOT auto-route to LOKAYUKTA
        s5 = bundle["scenarios"][4]
        r5 = recommend_grievance_route(db, query=s5["description"])
        assert r5["recommended_mechanism"] != "LOKAYUKTA"

        # SCN-06 Persistent maladministration + prior grievances -> LOKAYUKTA
        s6 = bundle["scenarios"][5]
        r6 = recommend_grievance_route(db, query=s6["description"], previous_grievances_count=2)
        assert r6["recommended_mechanism"] == "LOKAYUKTA"

        # Multi-turn entity extraction in Kannada / transliterated context
        ent = extract_citizen_issue_entities(
            "ನನ್ನ ಆದಾಯ ಪ್ರಮಾಣಪತ್ರ GSC-KA-9988 ತಹಶೀಲ್ದಾರ್ ಕಚೇರಿಯಲ್ಲಿ ವಿಳಂಬವಾಗಿದೆ",
            prior_context={},
        )
        assert ent["application_reference"] == "GSC-KA-9988"
        assert "Income Certificate" in (ent["service_name"] or "")
    finally:
        db.close()

    # Also test API endpoint /api/citizen/routing/recommend
    cit_headers = _login("p4citizen1@gmail.com", "CitizenP4#One1")
    api_r = client.post(
        "/api/citizen/routing/recommend",
        headers=cit_headers,
        json={"query": "Where is my file pending and which officer verified my Khata Transfer?"},
    )
    assert api_r.status_code == 200
    assert api_r.json()["recommended_mechanism"] == "RTI"


def test_citizen_lifecycle_reminders_consent_and_idor():
    """Verify application/grievance/RTI lifecycle, unified dashboard, consent linkage/withdrawal, and IDOR/RBAC."""
    c1_headers = _login("p4citizen1@gmail.com", "CitizenP4#One1")
    c2_headers = _login("p4citizen2@gmail.com", "CitizenP4#Two2")
    adm_headers = _login("p4admin@janadrishti.in", "AdminP4#Secure1")

    # 1. Create overdue tracked service application for Citizen 1
    app_res = client.post(
        "/api/citizen/applications",
        headers=c1_headers,
        json={
            "application_number": "GSC-P4-001",
            "gsc_number": "GSC-P4-001",
            "department": "Revenue Department",
            "service_name": "Income Certificate",
            "office_name": "Bengaluru North Taluk",
            "submission_date": "2026-01-05",
            "recorded_status": "IN_PROGRESS",
        },
    )
    assert app_res.status_code == 200
    app_data = app_res.json()
    assert app_data["derived_deadline_status"] == "Deadline exceeded"
    assert app_data["overdue_days"] > 0

    # 2. Citizen 1 grants analytics consent, saves consented grievance -> consent_id linked
    con_res = client.post(
        "/api/citizen/consents",
        headers=c1_headers,
        json={"purpose": "MODULE_B_ANONYMIZED_ANALYTICS", "granted": True, "consent_version": "v1.0"},
    )
    assert con_res.status_code in {200, 201}

    grv_res = client.post(
        "/api/grievances",
        headers=c1_headers,
        json={
            "subject": "Delayed Income Certificate GSC-P4-001",
            "department": "Revenue Department",
            "application_id": app_data["application_id"],
            "routing_mechanism": "SAKALA_APPEAL",
            "grievance_text": "My application GSC-P4-001 exceeded 7 working days.",
            "generated_complaint": "Formal Draft Letter",
            "status": "Draft",
            "is_anonymized_consented": True,
        },
    )
    assert grv_res.status_code == 200
    grv = grv_res.json()
    assert grv["status"] == "Draft"
    assert grv["consent_id"] is not None

    # Cannot transition to Submitted without acknowledgment number
    bad_sub = client.patch(
        f"/api/grievances/{grv['grievance_id']}",
        headers=c1_headers,
        json={"status": "Submitted"},
    )
    assert bad_sub.status_code == 400

    # Update with acknowledgment + followup notes -> updates status_history
    good_sub = client.patch(
        f"/api/grievances/{grv['grievance_id']}",
        headers=c1_headers,
        json={
            "status": "Submitted",
            "acknowledgment_number": "IPGRS-2026-9911",
            "submitted_at": "2026-02-01",
            "followup_notes": "Submitted online and emailed Tahsildar",
        },
    )
    assert good_sub.status_code == 200
    assert len(good_sub.json()["status_history"]) >= 2

    # 3. RTI lifecycle: local Draft first -> PATCH Submitted calculates 30-day statutory deadline
    rti_draft = client.post(
        "/api/rti",
        headers=c1_headers,
        json={
            "department": "Revenue Department",
            "public_authority": "Tahsildar Office Bengaluru North",
            "subject": "File movement for GSC-P4-001",
            "information_items": ["Copy of file movement log"],
            "generated_rti": "Formal Section 6(1) RTI Application",
            "status": "Draft",
        },
    )
    assert rti_draft.status_code == 200
    assert rti_draft.json()["status"] == "Draft"
    rti_id = rti_draft.json()["rti_id"]

    rti_res = client.patch(
        f"/api/rti/{rti_id}",
        headers=c1_headers,
        json={
            "status": "Submitted",
            "acknowledgment_number": "RTI/KA/2026/001",
            "submitted_at": "2026-01-01",
        },
    )
    assert rti_res.status_code == 200
    assert rti_res.json()["response_deadline"] == "2026-01-31"
    assert rti_res.json()["deadline_rule_verified"] is True

    # 4. Unified dashboard summary & auto-generated reminders (in-app only)
    summary = client.get("/api/citizen/dashboard-summary", headers=c1_headers)
    assert summary.status_code == 200
    s_json = summary.json()
    assert s_json["applications"]["overdue"] >= 1
    assert s_json["reminders_count"] >= 1
    assert all(r["delivery_channel"] == "in_app_only" for r in s_json["reminders"])

    rem_create = client.post(
        "/api/citizen/reminders",
        headers=c1_headers,
        json={"title": "Visit Nadakacheri Counter", "message": "Carry original ack slip", "due_date": "2026-12-15"},
    )
    assert rem_create.status_code == 200
    rem_id = rem_create.json()["reminder_id"]
    assert client.post(f"/api/citizen/reminders/{rem_id}/complete", headers=c1_headers).json()["is_completed"] is True

    # 5. IDOR & Admin isolation checks
    assert client.patch(f"/api/grievances/{grv['grievance_id']}", headers=c2_headers, json={"followup_notes": "hack"}).status_code == 404
    assert client.get("/api/citizen/dashboard-summary", headers=adm_headers).status_code == 403
    assert client.patch(f"/api/rti/{rti_res.json()['rti_id']}", headers=c2_headers, json={"status": "Closed"}).status_code in {403, 404}

    # 6. Withdrawing analytics consent cleanly detaches consent_id on citizen grievances
    w_res = client.post(
        "/api/citizen/consents",
        headers=c1_headers,
        json={"purpose": "MODULE_B_ANONYMIZED_ANALYTICS", "granted": False},
    )
    assert w_res.status_code in {200, 201}
    db = TestingSessionLocal()
    try:
        refreshed = db.query(Grievance).filter(Grievance.grievance_id == grv["grievance_id"]).first()
        assert refreshed.consent_id is None
        assert refreshed.is_anonymized_consented is False
    finally:
        db.close()


def test_multilingual_generation_and_unicode_exports():
    """Verify multilingual complaint/RTI drafting + First Appeal + PDF/DOCX Unicode exports across Indic & Urdu scripts."""
    c1_headers = _login("p4citizen1@gmail.com", "CitizenP4#One1")

    from app.ai.gemini_client import janadrishti_ai as _ai

    # 1. Offline non-EN/KN must raise explicit 422 notice (never silently fall back to English)
    with patch.object(_ai, "refresh_if_env_updated"), patch.object(_ai, "has_api", False):
        c_offline = client.post(
            "/api/citizen/complaints/generate",
            headers=c1_headers,
            json={
                "department": "Revenue Department",
                "service_name": "Income Certificate",
                "complaint_category": "Service Delay / Sakala Appeal",
                "problem_description": "ನನ್ನ ಆದಾಯ ಪ್ರಮಾಣಪತ್ರ ವಿಳಂಬವಾಗಿದೆ.",
                "preferred_language": "Hindi",
            },
        )
        assert c_offline.status_code == 422

    # 2. Live/mocked Gemini multilingual Hindi complaint + Urdu RTL First Appeal
    with patch.object(_ai, "refresh_if_env_updated"), patch.object(_ai, "has_api", True), patch.object(
        _ai,
        "generate_text",
        side_effect=[
            {"text": json.dumps({"subject": "आय प्रमाण पत्र में विलंब", "letter_text": "सेवा में तहसीलदार महोदय, मेरा आय प्रमाण पत्र आवेदन विलंबित है।", "applicable_rules_summary": "Sakala 7 days"})},
            {"text": json.dumps({"subject": "پہلی اپیل دفعہ 19(1)", "rti_text": "جناب فرسٹ اپیلیٹ اتھارٹی، دفعہ 19(1) کے تحت میری پہلی اپیل برائے ریکارڈ RTI/KA/2026/001۔"})},
        ],
    ):
        c_hi = client.post(
            "/api/citizen/complaints/generate",
            headers=c1_headers,
            json={
                "department": "Revenue Department",
                "service_name": "Income Certificate",
                "complaint_category": "Service Delay / Sakala Appeal",
                "problem_description": "ನನ್ನ ಆದಾಯ ಪ್ರಮಾಣಪತ್ರ ವಿಳಂಬವಾಗಿದೆ.",
                "preferred_language": "Hindi",
            },
        )
        assert c_hi.status_code == 200
        assert "तहसीलदार" in c_hi.json()["letter_text"]
        assert c_hi.json()["supporting_checklist"]

        rti_ur = client.post(
            "/api/citizen/rti/generate",
            headers=c1_headers,
            json={
                "public_authority": "Tahsildar Office",
                "department": "Revenue Department",
                "subject": "First Appeal for Missing File Log",
                "information_items": ["Certified file movement register"],
                "preferred_language": "Urdu",
                "is_first_appeal": True,
                "original_rti_ref": "RTI/KA/2026/001",
                "original_submission_date": "2026-01-01",
            },
        )
        assert rti_ur.status_code == 200
        assert rti_ur.json()["is_rtl"] is True
        assert "19(1)" in rti_ur.json()["rti_text"]

    # Export Kannada + Urdu + Tamil Unicode text as PDF & DOCX and verify non-empty valid binary containers
    for lang, sample in [
        ("Kannada", "ಜನದೃಷ್ಟಿ ಸಕಾಲ ದೂರು ಪತ್ರ - GSC12345"),
        ("Urdu", "عوامی شکایت برائے تاخیر سروس - GSC12345"),
        ("Tamil", "தமிழ்நாடு / கர்நாடகா பொது சேவை தாமத புகார்"),
    ]:
        pdf_res = client.post(
            "/api/citizen/documents/export",
            headers=c1_headers,
            json={"title": f"Test {lang}", "content": sample, "language": lang, "format": "pdf"},
        )
        assert pdf_res.status_code == 200
        assert pdf_res.content[:4] == b"%PDF" and len(pdf_res.content) > 500

        docx_res = client.post(
            "/api/citizen/documents/export",
            headers=c1_headers,
            json={"title": f"Test {lang}", "content": sample, "language": lang, "format": "docx"},
        )
        assert docx_res.status_code == 200
        assert docx_res.content[:2] == b"PK" and len(docx_res.content) > 500
