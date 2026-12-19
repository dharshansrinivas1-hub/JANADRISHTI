import io
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from app.auth.utils import get_password_hash
from app.database import Base, ensure_schema_upgrades, get_db
from app.main import app
from app.models import (
    ConsentRecord,
    DatasetImport,
    Grievance,
    Office,
    Service,
    ServiceTransaction,
    User,
    WorkflowDefinition,
    WorkflowEvent,
)
from app.services.dataset_ingestion import DATASET_TEMPLATES, SOURCE_CLASSIFICATIONS, neutralize_formula_cell

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_phase2_datasets.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module", autouse=True)
def setup_phase2_db():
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
                name="Phase2 Admin",
                email="p2admin@janadrishti.in",
                password=get_password_hash("AdminP2#Secure1"),
                role="ADMIN",
                file_analytics_authorized=False,
            ),
            User(
                id=2,
                name="Phase2 Citizen",
                email="p2citizen@gmail.com",
                password=get_password_hash("CitizenP2#Secure1"),
                role="CITIZEN",
                file_analytics_authorized=False,
            ),
            User(
                id=3,
                name="Phase2 Officer",
                email="p2officer@sakala.gov.in",
                password=get_password_hash("OfficerP2#Secure1"),
                role="OVERSIGHT_OFFICER",
                file_analytics_authorized=True,
            ),
        ])
        db.add_all([
            Service(service_id=1, service_name="Khata Transfer", department="BBMP", sakala_deadline_days=30, description="Khata"),
            Service(service_id=2, service_name="Income Certificate", department="Revenue", sakala_deadline_days=7, description="Income"),
        ])
        db.add(
            Office(
                office_code="KA-MYS-URB-REV",
                office_name="Tahsildar Office, Mysuru Urban",
                department_name="Revenue Department",
                district="Mysuru",
                source_classification="SYNTHETIC_DEMONSTRATION",
            )
        )
        db.add(
            Grievance(
                user_id=2,
                service_id=2,
                subject="Delayed Income Certificate",
                grievance_text="Pending beyond Sakala deadline",
                status="PENDING",
                is_anonymized_consented=False,
            )
        )
        db.commit()
    finally:
        db.close()

    yield

    app.dependency_overrides.clear()
    if prev_override is not None:
        app.dependency_overrides[get_db] = prev_override
    engine.dispose()
    for p in ("./test_phase2_datasets.db", "./test_phase2_target_mig.db"):
        if os.path.exists(p):
            os.remove(p)


client = TestClient(app)


def _login(email: str, password: str) -> dict:
    resp = client.post("/api/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_27_tables_and_mysql_script_compatibility():
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    assert len(table_names) >= 27
    for expected in [
        "offices",
        "dataset_imports",
        "service_transactions",
        "workflow_definitions",
        "workflow_events",
        "complaint_classifications",
        "complaint_clusters",
        "consent_records",
        "knowledge_documents",
        "knowledge_chunks",
    ]:
        assert expected in table_names

    # Verify migrate_sqlite_to_mysql compatibility + SQLite->SQLite row transfer & hash check
    mig_script = Path(__file__).resolve().parents[2] / "scripts" / "migrate_sqlite_to_mysql.py"
    target_db = Path("./test_phase2_target_mig.db").resolve()
    res = subprocess.run(
        [
            sys.executable,
            str(mig_script),
            "--source-sqlite",
            "sqlite:///./test_phase2_datasets.db",
            "--target-mysql",
            f"sqlite:///{target_db}",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert "compatible=True" in res.stdout and "ORM tables=" in res.stdout
    assert "Password hashes verified across 3 user accounts." in res.stdout


def test_rbac_on_dataset_and_consent_endpoints():
    citizen_hdr = _login("p2citizen@gmail.com", "CitizenP2#Secure1")
    officer_hdr = _login("p2officer@sakala.gov.in", "OfficerP2#Secure1")
    admin_hdr = _login("p2admin@janadrishti.in", "AdminP2#Secure1")

    assert client.get("/api/admin/datasets/meta", headers=citizen_hdr).status_code == 403
    assert client.get("/api/admin/datasets/meta", headers=officer_hdr).status_code == 403
    assert client.get("/api/admin/datasets/imports", headers=citizen_hdr).status_code == 403
    assert client.get("/api/citizen/consents", headers=admin_hdr).status_code == 403


def test_templates_download_and_formula_neutralization():
    admin_hdr = _login("p2admin@janadrishti.in", "AdminP2#Secure1")
    assert len(DATASET_TEMPLATES) == 8
    assert len(SOURCE_CLASSIFICATIONS) == 4
    assert neutralize_formula_cell('=CMD("calc")').startswith("'")

    for cat in ("government_offices", "service_transactions", "workflow_definitions", "file_movement_events"):
        for fmt in ("csv", "xlsx", "json"):
            r = client.get(f"/api/admin/datasets/templates/{cat}?fmt={fmt}", headers=admin_hdr)
            assert r.status_code == 200
            assert len(r.content) > 20


def test_csv_offices_preview_then_confirm_and_duplicate_rejection():
    admin_hdr = _login("p2admin@janadrishti.in", "AdminP2#Secure1")
    csv_body = (
        "office_code,office_name,department_name,district,jurisdiction,office_type,is_active\n"
        "KA-DWD-01,Hubballi Urban Office (ಹುಬ್ಬಳ್ಳಿ),Revenue Department,Dharwad,Hubballi,Taluk Office,true\n"
        "KA-MYS-URB-REV,Duplicate Mysuru,Revenue Department,Mysuru,Mysuru,Taluk Office,true\n"
        ",Missing Code Office,Revenue Department,Udupi,Udupi,Taluk Office,true\n"
    ).encode("utf-8")

    # Stage preview — must NOT commit rows before confirm
    prev = client.post(
        "/api/admin/datasets/preview",
        headers=admin_hdr,
        files={"file": ("offices.csv", csv_body, "text/csv")},
        data={
            "category": "government_offices",
            "source_classification": "SYNTHETIC_DEMONSTRATION",
            "dataset_name": "Dharwad Synthetic Office Batch",
            "source_reference": "synthetic_test",
            "dataset_version": "v1.2",
        },
    )
    assert prev.status_code == 200, prev.text
    pdata = prev.json()
    assert pdata["import_status"] == "PREVIEW_READY"
    assert pdata["accepted_count"] == 1
    assert pdata["rejected_count"] == 2
    assert pdata["duplicate_count"] == 1

    # Confirm office does NOT exist in DB prior to confirm
    db = TestingSessionLocal()
    assert db.query(Office).filter(Office.office_code == "KA-DWD-01").first() is None
    db.close()

    # Confirm commit
    conf = client.post(f"/api/admin/datasets/imports/{pdata['import_id']}/confirm", headers=admin_hdr)
    assert conf.status_code == 200, conf.text
    assert conf.json()["import_status"] == "COMMITTED"

    db = TestingSessionLocal()
    saved_off = db.query(Office).filter(Office.office_code == "KA-DWD-01").first()
    assert saved_off is not None
    assert "ಹುಬ್ಬಳ್ಳಿ" in saved_off.office_name
    assert saved_off.source_classification == "SYNTHETIC_DEMONSTRATION"
    db.close()

    # Download validation CSV report (verify rejected rows exported cleanly)
    rep = client.get(f"/api/admin/datasets/imports/{pdata['import_id']}/report", headers=admin_hdr)
    assert rep.status_code == 200
    assert "Duplicate office_code" in rep.text


def test_xlsx_transactions_and_edge_case_rejection_formula_escape():
    admin_hdr = _login("p2admin@janadrishti.in", "AdminP2#Secure1")

    wb = Workbook()
    ws = wb.active
    ws.append(["application_ref_pseudo", "service_code", "office_code", "application_date", "application_status", "completion_date", "processing_duration_days"])
    ws.append(["TXN-XLSX-01", "REV_INCOME_CERT", "KA-MYS-URB-REV", "2026-10-01", "COMPLETED", "2026-10-06", 5])
    ws.append(["TXN-BAD-NEG", "REV_INCOME_CERT", "KA-MYS-URB-REV", "2026-10-05", "COMPLETED", "2026-10-01", -4])
    ws.append(["TXN-BAD-OFF", "REV_INCOME_CERT", "NO-SUCH-OFFICE", "2026-10-05", "PENDING", "", ""])
    ws.append(['=HYPERLINK("http://evil")', "REV_INCOME_CERT", "KA-MYS-URB-REV", "bad-date", "PENDING", "", ""])
    buf = io.BytesIO()
    wb.save(buf)

    prev = client.post(
        "/api/admin/datasets/preview",
        headers=admin_hdr,
        files={"file": ("txns.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={
            "category": "service_transactions",
            "source_classification": "VERIFIED_PUBLIC_GOVERNMENT",
            "dataset_name": "Mysuru Sakala XLSX",
        },
    )
    assert prev.status_code == 200, prev.text
    pdata = prev.json()
    assert pdata["accepted_count"] == 1
    assert pdata["rejected_count"] == 3

    rep = client.get(f"/api/admin/datasets/imports/{pdata['import_id']}/report", headers=admin_hdr)
    assert rep.status_code == 200
    assert "'=HYPERLINK" in rep.text or "rejected" in rep.text.lower()

    conf = client.post(f"/api/admin/datasets/imports/{pdata['import_id']}/confirm", headers=admin_hdr)
    assert conf.status_code == 200
    db = TestingSessionLocal()
    txn = db.query(ServiceTransaction).filter(ServiceTransaction.application_ref_pseudo == "TXN-XLSX-01").first()
    assert txn is not None
    assert txn.source_classification == "VERIFIED_PUBLIC_GOVERNMENT"
    assert txn.sla_breached is False
    db.close()


def test_json_workflows_transitions_and_timestamp_validation():
    admin_hdr = _login("p2admin@janadrishti.in", "AdminP2#Secure1")

    wf_payload = json.dumps([
        {
            "workflow_code": "WF-TEST-V1",
            "service_code": "REV_INCOME_CERT",
            "service_name": "Income Certificate",
            "effective_date": "2026-01-01",
            "mandatory_stages": ["START", "REVIEW", "APPROVE"],
            "permitted_transitions": {"START": ["REVIEW"], "REVIEW": ["APPROVE"], "APPROVE": []},
            "expected_durations": {"START": 1, "REVIEW": 3, "APPROVE": 2},
            "authorized_exceptions": ["AUTH_SKIP"],
        }
    ]).encode("utf-8")

    p1 = client.post(
        "/api/admin/datasets/preview",
        headers=admin_hdr,
        files={"file": ("wf.json", wf_payload, "application/json")},
        data={"category": "workflow_definitions", "source_classification": "SYNTHETIC_DEMONSTRATION", "dataset_name": "WF Defs"},
    )
    assert p1.status_code == 200
    assert p1.json()["accepted_count"] == 1
    assert client.post(f"/api/admin/datasets/imports/{p1.json()['import_id']}/confirm", headers=admin_hdr).status_code == 200

    # Events: 2 valid sequential events + 1 invalid transition (START -> APPROVE) + 1 reversed timestamp
    ev_payload = json.dumps([
        {
            "file_ref_pseudo": "F-100",
            "workflow_code": "WF-TEST-V1",
            "stage_id": "START",
            "event_timestamp": "2026-10-01T09:00:00",
            "entry_timestamp": "2026-10-01T09:00:00",
            "exit_timestamp": "2026-10-01T17:00:00",
            "office_code": "KA-MYS-URB-REV",
        },
        {
            "file_ref_pseudo": "F-100",
            "workflow_code": "WF-TEST-V1",
            "stage_id": "APPROVE",
            "event_timestamp": "2026-10-02T10:00:00",
            "entry_timestamp": "2026-10-02T10:00:00",
            "office_code": "KA-MYS-URB-REV",
        },
        {
            "file_ref_pseudo": "F-100",
            "workflow_code": "WF-TEST-V1",
            "stage_id": "REVIEW",
            "event_timestamp": "2026-10-02T11:00:00",
            "entry_timestamp": "2026-10-02T11:00:00",
            "exit_timestamp": "2026-10-03T12:00:00",
            "office_code": "KA-MYS-URB-REV",
        },
        {
            "file_ref_pseudo": "F-101",
            "workflow_code": "WF-TEST-V1",
            "stage_id": "START",
            "event_timestamp": "2026-10-02T11:00:00",
            "entry_timestamp": "2026-10-02T15:00:00",
            "exit_timestamp": "2026-10-02T09:00:00",
            "office_code": "KA-MYS-URB-REV",
        },
    ]).encode("utf-8")

    p2 = client.post(
        "/api/admin/datasets/preview",
        headers=admin_hdr,
        files={"file": ("events.json", ev_payload, "application/json")},
        data={"category": "file_movement_events", "source_classification": "AUTHORIZED_INTERNAL_GOVERNMENT", "authorization_note": "Audit Clearance #42", "dataset_name": "Events"},
    )
    assert p2.status_code == 200, p2.text
    assert p2.json()["accepted_count"] == 2
    assert p2.json()["rejected_count"] == 2
    assert client.post(f"/api/admin/datasets/imports/{p2.json()['import_id']}/confirm", headers=admin_hdr).status_code == 200


def test_pii_redaction_multilingual_storage_and_rollback_safety():
    admin_hdr = _login("p2admin@janadrishti.in", "AdminP2#Secure1")

    # Multilingual Kannada / Hindi / Urdu grievance with inline PII phone/email + forbidden raw column check
    g_csv = (
        "subject,department,grievance_text,status,document_language\n"
        "Khata ಅರ್ಜಿ ವಿಳಂಬ / شکایت,Revenue Department,Contact citizen@example.com or 9876543210 regarding delayed service,DELAYED,ur\n"
    ).encode("utf-8")

    prev = client.post(
        "/api/admin/datasets/preview",
        headers=admin_hdr,
        files={"file": ("g.csv", g_csv, "text/csv")},
        data={"category": "grievance_records", "source_classification": "CONSENTED_CITIZEN_DATA", "dataset_name": "Multilingual Grievances"},
    )
    assert prev.status_code == 200
    assert prev.json()["pii_redacted_count"] == 1
    assert "9876543210" not in json.dumps(prev.json()["preview_rows"])

    conf = client.post(f"/api/admin/datasets/imports/{prev.json()['import_id']}/confirm", headers=admin_hdr)
    assert conf.status_code == 200

    # Verify rollback marks batch FAILED_ROLLED_BACK cleanly if DB write raises error
    prev2 = client.post(
        "/api/admin/datasets/preview",
        headers=admin_hdr,
        files={"file": ("g2.csv", g_csv, "text/csv")},
        data={"category": "grievance_records", "source_classification": "SYNTHETIC_DEMONSTRATION", "dataset_name": "Rollback Test"},
    )
    imp_id = prev2.json()["import_id"]
    with patch("app.services.dataset_ingestion.Grievance", side_effect=RuntimeError("Simulated DB failure")):
        fail_resp = client.post(f"/api/admin/datasets/imports/{imp_id}/confirm", headers=admin_hdr)
        assert fail_resp.status_code == 422
    detail = client.get(f"/api/admin/datasets/imports/{imp_id}", headers=admin_hdr).json()
    assert detail["import_status"] == "FAILED_ROLLED_BACK"


def test_citizen_consent_grant_and_withdrawal():
    citizen_hdr = _login("p2citizen@gmail.com", "CitizenP2#Secure1")

    grant = client.post(
        "/api/citizen/consents",
        headers=citizen_hdr,
        json={
            "purpose": "MODULE_B_ANONYMIZED_ANALYTICS",
            "consent_version": "v1.0",
            "granted": True,
            "processing_permissions": {"anonymize_text": True},
        },
    )
    assert grant.status_code == 200
    cid = grant.json()["consent_id"]
    assert grant.json()["granted"] is True

    db = TestingSessionLocal()
    g = db.query(Grievance).filter(Grievance.user_id == 2).first()
    assert g.is_anonymized_consented is True
    db.close()

    wd = client.post(f"/api/citizen/consents/{cid}/withdraw", headers=citizen_hdr)
    assert wd.status_code == 200
    assert wd.json()["granted"] is False
    assert wd.json()["withdrawn_at"] is not None

    db = TestingSessionLocal()
    g_after = db.query(Grievance).filter(Grievance.user_id == 2).first()
    assert g_after.is_anonymized_consented is False
    db.close()
