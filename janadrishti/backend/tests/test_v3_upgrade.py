import io
import json
import os
from datetime import date, timedelta
from unittest.mock import patch

import pytest
from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.ai.gemini_client import janadrishti_ai
from app.auth.utils import get_password_hash
from app.database import Base, ensure_schema_upgrades, get_db
from app.main import app
from app.models import Service, User
from app.seed_data import seed_service_applications_and_indicators

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_v3_upgrade.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module", autouse=True)
def setup_v3_db():
    prev_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)

    db = TestingSessionLocal()
    try:
        db.add_all([
            User(
                name="System Admin",
                email="v3_admin@janadrishti.in",
                password=get_password_hash("admin123"),
                role="ADMIN",
                file_analytics_authorized=False,
                language_preference="en",
            ),
            User(
                name="Oversight Officer",
                email="v3_officer@sakala.gov.in",
                password=get_password_hash("officer123"),
                role="OFFICER",
                file_analytics_authorized=True,
                language_preference="kn",
            ),
            User(
                name="Oversight Standard",
                email="v3_officer_no_modc@sakala.gov.in",
                password=get_password_hash("officer123"),
                role="OFFICER",
                file_analytics_authorized=False,
                language_preference="en",
            ),
            User(
                name="Citizen One",
                email="v3_citizen1@gmail.com",
                password=get_password_hash("pass123"),
                role="CITIZEN",
                file_analytics_authorized=False,
                language_preference="en",
            ),
            User(
                name="Citizen Two",
                email="v3_citizen2@gmail.com",
                password=get_password_hash("pass123"),
                role="CITIZEN",
                file_analytics_authorized=False,
                language_preference="en",
            ),
        ])
        db.add(
            Service(
                service_name="Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ)",
                department="Revenue Department",
                sakala_deadline_days=7,
                description="Income certificate service",
            )
        )
        db.commit()
        seed_service_applications_and_indicators(db)
    finally:
        db.close()

    yield

    Base.metadata.drop_all(bind=engine)
    if prev_override is not None:
        app.dependency_overrides[get_db] = prev_override
    else:
        app.dependency_overrides.pop(get_db, None)
    if os.path.exists("./test_v3_upgrade.db"):
        os.remove("./test_v3_upgrade.db")


client = TestClient(app)


def _login(email: str, password: str) -> dict:
    res = client.post("/api/auth/login", data={"username": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_three_role_rbac_boundaries():
    admin_h = _login("v3_admin@janadrishti.in", "admin123")
    officer_h = _login("v3_officer@sakala.gov.in", "officer123")
    officer_no_c_h = _login("v3_officer_no_modc@sakala.gov.in", "officer123")
    citizen_h = _login("v3_citizen1@gmail.com", "pass123")

    # 1. Citizen cannot access Oversight or Admin endpoints
    assert client.get("/api/analytics/diagnostic", headers=citizen_h).status_code == 403
    assert client.get("/api/analytics/index", headers=citizen_h).status_code == 403
    assert client.get("/api/admin/users", headers=citizen_h).status_code == 403
    assert client.get("/api/admin/ai-config", headers=citizen_h).status_code == 403

    # 2. Officer cannot access Citizen tools or System Admin user/KB/AI config
    assert client.post("/api/citizen/sakala/check", headers=officer_h, json={"service_code": "REV-INCOME", "submission_date": "2026-01-01"}).status_code == 403
    assert client.get("/api/citizen/applications", headers=officer_h).status_code == 403
    assert client.get("/api/admin/users", headers=officer_h).status_code == 403
    assert client.get("/api/admin/ai-config", headers=officer_h).status_code == 403

    # 3. Officer without Module C clearance gets 403 on file-movement & bottlenecks, while Officer WITH clearance gets 200
    assert client.get("/api/analytics/file-movement", headers=officer_no_c_h).status_code == 403
    assert client.get("/api/analytics/diagnostic", headers=officer_no_c_h).status_code == 200
    assert client.get("/api/analytics/bottlenecks", headers=officer_h).status_code == 200

    # 4. Admin can access System Admin routes, NOT Citizen tools or Oversight analytics
    ai_cfg = client.get("/api/admin/ai-config", headers=admin_h)
    assert ai_cfg.status_code == 200
    assert "api_key" not in ai_cfg.text.lower()
    assert client.get("/api/analytics/diagnostic", headers=admin_h).status_code == 403
    assert client.get("/api/analytics/index", headers=admin_h).status_code == 403
    assert client.post("/api/oversight/assistant/query", headers=admin_h, json={"query": "risk"}).status_code == 403
    assert client.get("/api/citizen/applications", headers=admin_h).status_code == 403


def test_sakala_deadline_checker_calculations():
    citizen_h = _login("v3_citizen1@gmail.com", "pass123")

    svc_res = client.get("/api/citizen/sakala/services", headers=citizen_h)
    assert svc_res.status_code == 200
    assert len(svc_res.json()) >= 5

    # Overdue check (submitted 30 days ago for 7-working-day Income Certificate)
    old_date = (date.today() - timedelta(days=30)).isoformat()
    overdue_res = client.post(
        "/api/citizen/sakala/check",
        headers=citizen_h,
        json={"service_code": "REV-INCOME", "submission_date": old_date},
    )
    assert overdue_res.status_code == 200
    body = overdue_res.json()
    assert body["status"] == "Deadline exceeded"
    assert body["overdue_days"] > 0
    assert body["remaining_days"] == 0

    # Completed check
    comp_res = client.post(
        "/api/citizen/sakala/check",
        headers=citizen_h,
        json={"service_code": "REV-INCOME", "submission_date": old_date, "is_completed": True},
    )
    assert comp_res.status_code == 200
    assert comp_res.json()["status"] == "Completed"

    # Today submission -> Within deadline
    today_res = client.post(
        "/api/citizen/sakala/check",
        headers=citizen_h,
        json={"service_code": "REV-INCOME", "submission_date": date.today().isoformat()},
    )
    assert today_res.status_code == 200
    assert today_res.json()["status"] in ("Within deadline", "Approaching deadline")


def test_multilingual_complaint_rti_and_transparent_offline_error():
    citizen_h = _login("v3_citizen1@gmail.com", "pass123")

    # 1. Offline mode must NEVER silently return English if Hindi or Tamil is requested
    with patch.object(janadrishti_ai, "has_api", False):
        offline_hindi = client.post(
            "/api/citizen/complaints/generate",
            headers=citizen_h,
            json={
                "department": "Revenue Department",
                "service_name": "Income Certificate",
                "problem_description": "My certificate has been delayed for 20 days.",
                "preferred_language": "Hindi",
            },
        )
        assert offline_hindi.status_code == 422
        assert "Hindi" in offline_hindi.json()["detail"]

        # English & Kannada work reliably offline using structured templates
        offline_en = client.post(
            "/api/citizen/complaints/generate",
            headers=citizen_h,
            json={
                "department": "Revenue Department",
                "service_name": "Income Certificate",
                "problem_description": "Delayed beyond 7 days.",
                "preferred_language": "English",
            },
        )
        assert offline_en.status_code == 200
        assert "Revenue Department" in offline_en.json()["letter_text"]

    # 2. With Gemini mocked, multilingual generation works cleanly for Hindi, Tamil, and Urdu RTL
    sample_hindi = "सेवा में,\nसक्षम प्राधिकारी, राजस्व विभाग\nविषय: आय प्रमाण पत्र में विलंब।"
    with patch.object(janadrishti_ai, "has_api", True), patch.object(
        janadrishti_ai,
        "generate_text",
        return_value={"text": json.dumps({"letter_text": sample_hindi, "subject": "आय प्रमाण पत्र में विलंब"}), "model": "gemini-2.5-flash"},
    ):
        hi_res = client.post(
            "/api/citizen/complaints/generate",
            headers=citizen_h,
            json={
                "department": "Revenue Department",
                "service_name": "Income Certificate",
                "problem_description": "Delayed 18 days",
                "preferred_language": "Hindi",
            },
        )
        assert hi_res.status_code == 200
        assert hi_res.json()["language"] == "Hindi"
        assert "आय प्रमाण पत्र" in hi_res.json()["letter_text"]

    sample_rti_ta = "பொருள்: தகவல் அறியும் உரிமைச் சட்டம் 2005 பிரிவு 6(1) கீழ் மனு\n1. கோப்பு நிலை விவரம்."
    with patch.object(janadrishti_ai, "has_api", True), patch.object(
        janadrishti_ai,
        "generate_text",
        return_value={"text": json.dumps({"rti_text": sample_rti_ta, "subject": "கோப்பு நிலை"}), "model": "gemini-2.5-flash"},
    ):
        rti_res = client.post(
            "/api/citizen/rti/generate",
            headers=citizen_h,
            json={
                "public_authority": "Tahsildar Office",
                "department": "Revenue Department",
                "subject": "File movement details",
                "information_items": ["Current stage and officer custody"],
                "preferred_language": "Tamil",
            },
        )
        assert rti_res.status_code == 200
        assert rti_res.json()["language"] == "Tamil"
        assert "தகவல்" in rti_res.json()["rti_text"]


@pytest.mark.parametrize(
    "lang,sample_text,expected_char",
    [
        ("Kannada", "ವಿಷಯ: ಸಕಾಲ ಕಾಯ್ದೆ 2011 ರ ಅಡಿಯಲ್ಲಿ ದೂರು ಅರ್ಜಿ.", "ವಿಷಯ"),
        ("Hindi", "विषय: सक़ाला अधिनियम के अंतर्गत शिकायत पत्र।", "शिकायत"),
        ("Tamil", "பொருள்: வருவாய் துறை சான்றிதழ் தாமதம் குறித்த புகார்.", "புகார்"),
        ("Urdu", "عنوان: آمدنی سرٹیفکیٹ میں تاخیر کے بارے میں شکایت۔", "شكايت" if False else "سرٹیفکیٹ"),
    ],
)
def test_multilingual_pdf_and_docx_exports(lang, sample_text, expected_char):
    citizen_h = _login("v3_citizen1@gmail.com", "pass123")

    # PDF Export verification
    pdf_res = client.post(
        "/api/citizen/documents/export",
        headers=citizen_h,
        json={"title": f"{lang} Draft", "content": sample_text, "language": lang, "format": "pdf"},
    )
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    reader = PdfReader(io.BytesIO(pdf_res.content))
    assert len(reader.pages) >= 1
    extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert len(extracted.strip()) > 0

    # DOCX Export verification
    docx_res = client.post(
        "/api/citizen/documents/export",
        headers=citizen_h,
        json={"title": f"{lang} Draft", "content": sample_text, "language": lang, "format": "docx"},
    )
    assert docx_res.status_code == 200
    doc = Document(io.BytesIO(docx_res.content))
    doc_text = "\n".join(p.text for p in doc.paragraphs)
    assert expected_char in doc_text


def test_application_tracker_and_my_grievances_isolation():
    c1_h = _login("v3_citizen1@gmail.com", "pass123")
    c2_h = _login("v3_citizen2@gmail.com", "pass123")

    # Create service application for Citizen 1
    app_res = client.post(
        "/api/citizen/applications",
        headers=c1_h,
        json={
            "application_number": "SAK-V3-9001",
            "gsc_number": "GSC-9001",
            "department": "Revenue Department",
            "service_name": "Income Certificate",
            "submission_date": "2026-10-01",
            "recorded_status": "Submitted",
        },
    )
    assert app_res.status_code in (200, 201)
    app_id = app_res.json()["application_id"]
    assert app_res.json()["status_verification_source"] == "CITIZEN_REPORTED"

    # Citizen 2 MUST NOT see or modify Citizen 1's application
    c2_list = client.get("/api/citizen/applications", headers=c2_h)
    assert all(x["application_number"] != "SAK-V3-9001" for x in c2_list.json())
    assert client.patch(f"/api/citizen/applications/{app_id}", headers=c2_h, json={"recorded_status": "Completed"}).status_code == 404

    # Citizen 1 saves Grievance Draft (remains Draft, never auto-Submitted)
    grv_res = client.post(
        "/api/grievances",
        headers=c1_h,
        json={
            "subject": "Delayed Caste Certificate",
            "department": "Revenue Department",
            "complaint_category": "SLA Delay",
            "grievance_text": "Pending beyond deadline.",
            "generated_complaint": "To The Tahsildar...",
            "document_language": "English",
        },
    )
    assert grv_res.status_code == 200
    grv = grv_res.json()
    assert grv["status"] == "Draft"

    # Citizen 2 cannot edit or delete Citizen 1's grievance
    assert client.patch(f"/api/grievances/{grv['grievance_id']}", headers=c2_h, json={"status": "Resolved"}).status_code == 404
    assert client.delete(f"/api/grievances/{grv['grievance_id']}", headers=c2_h).status_code == 404


def test_transparency_diagnostic_vs_weighted_index():
    officer_h = _login("v3_officer@sakala.gov.in", "officer123")

    # 1. Diagnostic returns qualitative evidence findings & completeness
    diag = client.get("/api/analytics/diagnostic", headers=officer_h)
    assert diag.status_code == 200
    diag_data = diag.json()
    assert diag_data["data_completeness_pct"] < 100.0  # Belagavi Rural has missing rti_pattern_score
    assert diag_data["missing_indicator_cells"] >= 1
    assert len(diag_data["findings"]) >= 1
    assert "possible_contributing_factors" in diag_data["findings"][0]

    # 2. Index returns deterministic weighted composite score & explicitly flags missing indicators
    idx = client.get("/api/analytics/index?period=2026-Q4", headers=officer_h)
    assert idx.status_code == 200
    idx_data = idx.json()
    assert idx_data["overall"]["score"] is not None
    belagavi = next(o for o in idx_data["by_office"] if "Belagavi" in o["office_name"])
    assert "rti_pattern" in belagavi["missing_indicators"]
    assert belagavi["data_coverage_pct"] < 100.0

    # 3. Invalid custom weights (!= 100%) must fail cleanly with HTTP 422
    bad_calc = client.post(
        "/api/analytics/index/calculate",
        headers=officer_h,
        json={"weights": {"breach_rate": 50, "complaint_density": 50, "rti_pattern": 20, "digitization_gap": 0, "processing_variance": 0}},
    )
    assert bad_calc.status_code in (400, 422)

    # 4. CSV Export works cleanly
    csv_res = client.get("/api/analytics/index/export?format=csv&period=2026-Q4", headers=officer_h)
    assert csv_res.status_code == 200
    assert "Belagavi" in csv_res.text
