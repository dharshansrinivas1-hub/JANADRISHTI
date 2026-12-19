import os
from datetime import date, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.ai.gemini_client import janadrishti_ai
from app.auth.utils import get_password_hash
from app.database import Base, ensure_schema_upgrades, get_db
from app.main import app
from app.models import Department, Service, User
from app.seed_data import seed_file_analytics, seed_government_websites, seed_service_applications_and_indicators
from app.services.document_exporter import export_document_docx, export_document_pdf
from app.services.multilingual_writer import is_rtl_language

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_v4_multilingual.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module", autouse=True)
def setup_v4_db():
    prev_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)

    db = TestingSessionLocal()
    try:
        db.add_all([
            User(
                name="V4 Admin",
                email="v4_admin@janadrishti.in",
                password=get_password_hash("admin123"),
                role="ADMIN",
                file_analytics_authorized=False,
                language_preference="en",
            ),
            User(
                name="V4 Oversight Officer",
                email="v4_officer@sakala.gov.in",
                password=get_password_hash("officer123"),
                role="OVERSIGHT_OFFICER",
                file_analytics_authorized=True,
                language_preference="kn",
            ),
            User(
                name="V4 Citizen",
                email="v4_citizen@gmail.com",
                password=get_password_hash("pass123"),
                role="CITIZEN",
                file_analytics_authorized=False,
                language_preference="kn",
            ),
        ])
        db.add(
            Department(
                code="REV",
                name="Revenue Department",
                name_kn="ಕಂದಾಯ ಇಲಾಖೆ",
                head_designation="Principal Secretary, Revenue",
                official_portal_url="https://nadakacheri.karnataka.gov.in",
                description="Revenue certificates and land records.",
            )
        )
        db.add(
            Service(
                service_name="Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ)",
                department="Revenue Department",
                sakala_deadline_days=7,
                description="Income certificate issuance",
            )
        )
        db.commit()
        seed_government_websites(db)
        seed_file_analytics(db)
        seed_service_applications_and_indicators(db)
    finally:
        db.close()

    yield

    if prev_override is not None:
        app.dependency_overrides[get_db] = prev_override
    else:
        app.dependency_overrides.pop(get_db, None)
    Base.metadata.drop_all(bind=engine)
    if os.path.exists("./test_v4_multilingual.db"):
        os.remove("./test_v4_multilingual.db")


client = TestClient(app)


def _login(email: str, password: str) -> dict:
    res = client.post("/api/auth/login", data={"username": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_oversight_officer_alias_role_and_analytics_endpoints():
    officer_headers = _login("v4_officer@sakala.gov.in", "officer123")
    citizen_headers = _login("v4_citizen@gmail.com", "pass123")
    admin_headers = _login("v4_admin@janadrishti.in", "admin123")

    for ep in [
        "/api/analytics/offices",
        "/api/analytics/services",
        "/api/analytics/rti-patterns",
        "/api/analytics/digitization-gaps",
        "/api/analytics/bottlenecks",
    ]:
        ok_res = client.get(ep, headers=officer_headers)
        assert ok_res.status_code == 200, f"{ep} failed: {ok_res.text}"

        cit_res = client.get(ep, headers=citizen_headers)
        assert cit_res.status_code == 403, f"Citizen should be blocked from {ep}"

    # Verify stage_heatmap & process_recommendations exist on /bottlenecks
    b_data = client.get("/api/analytics/bottlenecks", headers=officer_headers).json()
    assert "stage_heatmap" in b_data
    assert "process_recommendations" in b_data
    assert len(b_data["stage_heatmap"]) >= 1

    # System Admin must still be blocked from Module C file-movement records
    adm_modc = client.get("/api/analytics/file-movement", headers=admin_headers)
    assert adm_modc.status_code == 403


def test_rti_lifecycle_and_statutory_30_day_deadline():
    citizen_headers = _login("v4_citizen@gmail.com", "pass123")
    create_res = client.post(
        "/api/rti",
        json={
            "applicant_name": "Darshan S",
            "public_authority": "Tahsildar Office, Bengaluru South",
            "pio_details": "Public Information Officer",
            "subject": "Status of Income Certificate File",
            "information_items": ["Copy of file movement log"],
            "time_period": "Jan 2026 - Nov 2026",
            "document_language": "Kannada",
            "generated_rti": "RTI Application Draft Text",
            "department": "Revenue Department",
            "status": "Draft",
        },
        headers=citizen_headers,
    )
    assert create_res.status_code == 200, create_res.text
    rti_id = create_res.json()["rti_id"]
    assert create_res.json()["status"] == "Draft"

    # Cannot mark Submitted without date or acknowledgment number
    bad_patch = client.patch(f"/api/rti/{rti_id}", json={"status": "Submitted"}, headers=citizen_headers)
    assert bad_patch.status_code == 400

    # Recording submitted_at computes 30-day statutory deadline automatically
    sub_date = date(2026, 11, 1)
    good_patch = client.patch(
        f"/api/rti/{rti_id}",
        json={
            "status": "Submitted",
            "submitted_at": sub_date.isoformat(),
            "acknowledgment_number": "RTI-KA-2026-099",
        },
        headers=citizen_headers,
    )
    assert good_patch.status_code == 200, good_patch.text
    updated = good_patch.json()
    assert updated["status"] == "Submitted"
    assert updated["response_deadline"] == (sub_date + timedelta(days=30)).isoformat()

    # Delete cleanup
    del_res = client.delete(f"/api/rti/{rti_id}", headers=citizen_headers)
    assert del_res.status_code == 200


def test_admin_departments_services_data_sources_and_translations():
    admin_headers = _login("v4_admin@janadrishti.in", "admin123")
    citizen_headers = _login("v4_citizen@gmail.com", "pass123")

    # Citizen blocked from admin endpoints
    assert client.post(
        "/api/admin/departments",
        json={"code": "EDU", "name": "Education Dept"},
        headers=citizen_headers,
    ).status_code == 403

    # Admin creates & deletes a department
    dept_res = client.post(
        "/api/admin/departments",
        json={
            "code": "URB",
            "name": "Urban Development Test",
            "name_kn": "ನಗರಾಭಿವೃದ್ಧಿ ಇಲಾಖೆ",
            "official_portal_url": "https://sevasindhu.karnataka.gov.in",
        },
        headers=admin_headers,
    )
    assert dept_res.status_code == 200, dept_res.text
    dept_id = dept_res.json()["dept_id"]
    assert client.delete(f"/api/admin/departments/{dept_id}", headers=admin_headers).status_code == 200

    # Admin creates & deletes a service
    svc_res = client.post(
        "/api/admin/services",
        json={
            "service_name": "Temp Test Certificate",
            "department": "Revenue Department",
            "sakala_deadline_days": 14,
            "description": "Verification test service",
        },
        headers=admin_headers,
    )
    assert svc_res.status_code == 200, svc_res.text
    svc_id = svc_res.json()["service_id"]
    assert client.delete(f"/api/admin/services/{svc_id}", headers=admin_headers).status_code == 200

    # Admin data sources CRUD
    ds_res = client.post(
        "/api/admin/data-sources",
        json={
            "name": "Test Sakala Feed",
            "source_type": "OFFICIAL_API",
            "department": "Sakala Mission",
            "url_or_path": "https://sakala.kar.nic.in",
            "verification_status": "VERIFIED",
            "is_active": True,
            "record_count": 42,
        },
        headers=admin_headers,
    )
    assert ds_res.status_code == 200, ds_res.text
    source_id = ds_res.json()["source_id"]
    patch_ds = client.patch(f"/api/admin/data-sources/{source_id}", json={"is_active": False}, headers=admin_headers)
    assert patch_ds.status_code == 200
    assert patch_ds.json()["is_active"] is False

    # Admin translation override & public endpoint read
    tr_res = client.patch(
        "/api/admin/translations/ta",
        json={"enabled": True, "custom_overrides": {"common": {"appName": "ஜனதிருஷ்டி Custom"}}},
        headers=admin_headers,
    )
    assert tr_res.status_code == 200
    pub_tr = client.get("/api/translations/public?lang=ta")
    assert pub_tr.status_code == 200
    assert pub_tr.json()["overrides"]["ta"]["common"]["appName"] == "ஜனதிருஷ்டி Custom"


def test_assistant_independent_ai_language_and_multilingual_document_exports():
    citizen_headers = _login("v4_citizen@gmail.com", "pass123")

    with patch.object(janadrishti_ai, "has_api", False), patch.object(janadrishti_ai, "client", None):
        chat_res = client.post(
            "/api/assistant/chat",
            json={
                "message": "Open Seva Sindhu website",
                "language_preference": "kn",
                "ai_language": "ta",
            },
            headers=citizen_headers,
        )
    assert chat_res.status_code == 200, chat_res.text
    payload = chat_res.json()
    assert payload["language"] == "ta"
    assert any(a.get("type") == "open_external_url" for a in payload.get("actions", []))

    # RTL script checks and non-crashing PDF + DOCX export across complex & scheduled scripts
    assert is_rtl_language("ur", "") is True
    assert is_rtl_language("ks", "") is True
    assert is_rtl_language("kn", "ಕನ್ನಡ") is False

    samples = [
        ("Urdu", "خدمت گار شکایت نمبر KA-2026-01"),
        ("Kashmiri", "کٲشُر درخاست نمبر RT-2026"),
        ("Santali", "ᱥᱟᱱᱛᱟᱲᱤ ᱟᱨᱡᱤ ᱥᱟᱠᱟᱢ"),
        ("Manipuri", "ꯃꯩꯇꯩꯂꯣꯟ ꯗꯔꯈꯥꯁ꯭ꯠ"),
        ("Kannada", "ಜನದೃಷ್ಟಿ ದೂರು ಅರ್ಜಿ - ಸಕಾಲ ಸೇವೆ"),
    ]
    for lang_name, text in samples:
        pdf_bytes = export_document_pdf(f"Janadrishti {lang_name}", text, lang_name)
        docx_bytes = export_document_docx(f"Janadrishti {lang_name}", text, lang_name)
        assert len(pdf_bytes) > 500
        assert len(docx_bytes) > 1000


def test_health_and_env_parsing(tmp_path):
    from app.config import _parse_env_file

    env_sample = tmp_path / ".env"
    env_sample.write_text(
        'GEMINI_API_KEY="  AIzaFakeTestKeyForParserOnly12345  "\nGEMINI_MODEL=gemini-2.5-flash # inline comment\n',
        encoding="utf-8",
    )
    parsed = _parse_env_file(env_sample)
    assert parsed["GEMINI_API_KEY"] == "AIzaFakeTestKeyForParserOnly12345"
    assert parsed["GEMINI_MODEL"] == "gemini-2.5-flash"

    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert isinstance(body["gemini_configured"], bool)
    assert "api_key" not in str(body).lower()
