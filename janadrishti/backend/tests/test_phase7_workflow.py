"""Comprehensive Phase 7 Test Suite: Module C File-Movement, Conformance, Process Mining & Security."""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth.utils import get_password_hash
from app.database import Base, ensure_schema_upgrades, get_db
from app.main import app
from app.models import (
    HolidayCalendar,
    Office,
    Service,
    User,
    WorkflowDefinition,
    WorkflowEvent,
)
from app.workflow.analytics_engine import run_workflow_intelligence_pipeline
from app.workflow.reconstruction import analyze_fifo_queues, reconstruct_file_journey
from app.workflow.synthetic_workflow import seed_synthetic_workflow_bundle

IST = ZoneInfo("Asia/Kolkata")
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_phase7_workflow.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module", autouse=True)
def setup_phase7_db():
    prev_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)

    db = TestingSessionLocal()
    try:
        db.add_all([
            User(id=1, name="P7 Admin", email="p7admin@janadrishti.in", password=get_password_hash("AdminP7#Secure1"), role="ADMIN", file_analytics_authorized=False),
            User(id=2, name="P7 Officer Cleared", email="p7officer@sakala.gov.in", password=get_password_hash("OfficerP7#Sec1"), role="OVERSIGHT_OFFICER", file_analytics_authorized=True),
            User(id=3, name="P7 Officer NoModC", email="p7officer_noc@sakala.gov.in", password=get_password_hash("OfficerNoC7#Sec1"), role="OVERSIGHT_OFFICER", file_analytics_authorized=False),
            User(id=4, name="P7 Citizen", email="p7citizen@gmail.com", password=get_password_hash("CitizenP7#Sec1"), role="CITIZEN"),
        ])
        db.add_all([
            Service(service_id=1, service_name="Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=7, description="Inc"),
            Service(service_id=2, service_name="Khata Transfer (ಖಾತಾ ವರ್ಗಾವಣೆ)", department="Revenue Department", sakala_deadline_days=30, description="Khata"),
            Service(service_id=3, service_name="Caste Certificate (ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=21, description="Caste"),
            Service(service_id=4, service_name="Building Plan Sanction (ಕಟ್ಟಡ ನಕ್ಷೆ ಮಂಜೂರಾತಿ)", department="Municipal Administration", sakala_deadline_days=30, description="Build"),
            Service(service_id=5, service_name="Driving License (ಚಾಲನಾ ಪರವಾನಗಿ)", department="Transport Department", sakala_deadline_days=30, description="DL"),
        ])
        db.commit()
        seed_synthetic_workflow_bundle(db, seed=20261209)
    finally:
        db.close()

    yield

    if prev_override is not None:
        app.dependency_overrides[get_db] = prev_override
    else:
        app.dependency_overrides.pop(get_db, None)
    try:
        os.remove("test_phase7_workflow.db")
    except OSError:
        pass


client = TestClient(app)


def _login(email: str, password: str) -> str:
    res = client.post("/api/auth/login", data={"username": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_workflow_ingestion_authorization_and_preserve_deviations():
    admin_tok = _login("p7admin@janadrishti.in", "AdminP7#Secure1")
    hdr = {"Authorization": f"Bearer {admin_tok}"}

    # Missing mandatory authorization_note for AUTHORIZED_INTERNAL_GOVERNMENT must fail cleanly (400)
    ev_bytes = json.dumps([
        {
            "event_uid": "EV-P7-ING-1",
            "file_ref_pseudo": "INT-FILE-001",
            "workflow_code": "WF-SYN-INCOME-V1",
            "stage_id": "INTAKE",
            "event_timestamp": "2026-10-01T09:00:00",
            "entry_timestamp": "2026-10-01T09:00:00",
            "exit_timestamp": "2026-10-01T15:00:00",
        },
        {
            "event_uid": "EV-P7-ING-2",
            "file_ref_pseudo": "INT-FILE-001",
            "workflow_code": "WF-SYN-INCOME-V1",
            "stage_id": "ISSUANCE",  # Skips intermediate mandatory steps for conformance testing!
            "event_timestamp": "2026-10-02T10:00:00",
            "entry_timestamp": "2026-10-02T10:00:00",
            "exit_timestamp": "2026-10-02T12:00:00",
        },
    ]).encode("utf-8")

    r_unauth = client.post(
        "/api/admin/datasets/preview",
        headers=hdr,
        files={"file": ("ev.json", ev_bytes, "application/json")},
        data={"category": "file_movement_events", "source_classification": "AUTHORIZED_INTERNAL_GOVERNMENT"},
    )
    assert r_unauth.status_code == 400

    # With authorization_note + preserve_deviations=true -> skipped transition accepted cleanly for conformance audit
    r_ok = client.post(
        "/api/admin/datasets/preview",
        headers=hdr,
        files={"file": ("ev.json", ev_bytes, "application/json")},
        data={
            "category": "file_movement_events",
            "source_classification": "AUTHORIZED_INTERNAL_GOVERNMENT",
            "authorization_note": "CeG Order #2026-88",
            "preserve_deviations": "true",
        },
    )
    assert r_ok.status_code == 200, r_ok.text
    assert r_ok.json()["accepted_count"] == 2
    assert r_ok.json()["rejected_count"] == 0


def test_pipeline_execution_idempotency_exclusion_and_20_scenarios():
    db = TestingSessionLocal()
    try:
        fixed_now = datetime(2026, 12, 9, 12, 0, tzinfo=IST)
        res1 = run_workflow_intelligence_pipeline(
            db, source_classification="SYNTHETIC_DEMONSTRATION", force=True, reporting_now=fixed_now
        )
        assert res1["status"] == "COMPLETED"
        assert res1["summary"]["files_reconstructed"] >= 550
        assert res1["summary"]["events_excluded_invalid"] >= 8
        assert res1["summary"]["excluded_reasons"]["NEGATIVE_DURATION_EXIT_BEFORE_ENTRY"] >= 4
        assert res1["summary"]["excluded_reasons"]["DUPLICATE_EVENT_UID"] >= 4

        # Immediate repeat without force -> SKIPPED_IDEMPOTENT
        res2 = run_workflow_intelligence_pipeline(
            db, source_classification="SYNTHETIC_DEMONSTRATION", force=False, reporting_now=fixed_now
        )
        assert res2["status"] == "SKIPPED_IDEMPOTENT"
        assert res2["run_uuid"] == res1["run_uuid"]

        # Modify one event's exit_timestamp (keeping event count constant) -> invalidates signature!
        ev = db.query(WorkflowEvent).filter(WorkflowEvent.source_classification == "SYNTHETIC_DEMONSTRATION").first()
        orig_ex = ev.exit_timestamp
        ev.exit_timestamp = "2026-12-01T18:00:00+05:30"
        db.commit()
        res3 = run_workflow_intelligence_pipeline(
            db, source_classification="SYNTHETIC_DEMONSTRATION", force=False, reporting_now=fixed_now
        )
        assert res3["status"] == "COMPLETED"
        ev.exit_timestamp = orig_ex
        db.commit()
    finally:
        db.close()


def test_working_day_rule_and_missing_holiday_limitation_and_no_invented_work_start():
    db = TestingSessionLocal()
    try:
        wd = WorkflowDefinition(
            workflow_code="WF-UNIT-WD-V1",
            service_name="Working Day Test Service",
            workflow_version="1.0",
            effective_date="2026-01-01",
            mandatory_stages_json=json.dumps(["STEP_A", "STEP_B"]),
            permitted_transitions_json=json.dumps({"STEP_A": ["STEP_B"], "STEP_B": []}),
            working_day_rule="KARNATAKA_GOVT_WORKING_DAYS",
            source_classification="SYNTHETIC_DEMONSTRATION",
        )
        # Missing work_start_timestamp -> active_processing_days must remain None!
        evs = [
            WorkflowEvent(
                file_ref_pseudo="WD-FILE-1",
                workflow_code="WF-UNIT-WD-V1",
                workflow_version="1.0",
                stage_id="STEP_A",
                event_timestamp="2026-10-02T09:00:00",
                entry_timestamp="2026-10-02T09:00:00",
                exit_timestamp="2026-10-06T09:00:00",  # spans weekend Sun 2026-10-04
                source_classification="SYNTHETIC_DEMONSTRATION",
            ),
            WorkflowEvent(
                file_ref_pseudo="WD-FILE-1",
                workflow_code="WF-UNIT-WD-V1",
                workflow_version="1.0",
                stage_id="STEP_B",
                event_timestamp="2026-10-06T09:00:00",
                entry_timestamp="2026-10-06T09:00:00",
                exit_timestamp=None,  # Open pending stage
                source_classification="SYNTHETIC_DEMONSTRATION",
            ),
        ]
        # No verified holidays in DB -> explicit limitation + weekend excluded
        j_no_hol = reconstruct_file_journey(
            "WD-FILE-1", evs, [wd], {}, set(), False, reporting_now=datetime(2026, 10, 8, 9, 0, tzinfo=IST)
        )
        assert j_no_hol["active_processing_days"] is None  # Never invents work_start!
        assert j_no_hol["completion_status"] == "PENDING_IN_STAGE"
        assert "holiday calendar empty" in (j_no_hol["data_quality_notes"] or "").lower()

        # Verified holiday on 2026-10-05 reduces STEP_A working days by 1
        j_with_hol = reconstruct_file_journey(
            "WD-FILE-1", evs, [wd], {}, {datetime(2026, 10, 5).date()}, True, reporting_now=datetime(2026, 10, 8, 9, 0, tzinfo=IST)
        )
        assert j_with_hol["stage_occurrences"][0]["dwell_days"] == j_no_hol["stage_occurrences"][0]["dwell_days"] - 1.0
    finally:
        db.close()


def test_module_c_rbac_api_isolation_and_module_b_and_assistant_integration():
    cit_tok = _login("p7citizen@gmail.com", "CitizenP7#Sec1")
    off_noc_tok = _login("p7officer_noc@sakala.gov.in", "OfficerNoC7#Sec1")
    adm_tok = _login("p7admin@janadrishti.in", "AdminP7#Secure1")
    off_c_tok = _login("p7officer@sakala.gov.in", "OfficerP7#Sec1")

    # Citizen, Admin without file_analytics_authorized, and Officer without file_analytics_authorized ALL get 403!
    for tok in (cit_tok, off_noc_tok, adm_tok):
        for ep in ("/api/workflow/journeys", "/api/workflow/process-graph", "/api/workflow/intelligence", "/api/analytics/bottlenecks"):
            r = client.get(ep, headers={"Authorization": f"Bearer {tok}"})
            assert r.status_code == 403, f"Expected 403 for {ep}, got {r.status_code}"

    # Cleared Oversight Officer cannot access disallowed CONSENTED_CITIZEN_DATA as Module C log -> 403
    r_bad_sc = client.get(
        "/api/workflow/journeys?source_classification=CONSENTED_CITIZEN_DATA",
        headers={"Authorization": f"Bearer {off_c_tok}"},
    )
    assert r_bad_sc.status_code == 403

    # Seed & run pipeline via Admin seed or Cleared Officer recalculate
    r_rec = client.post(
        "/api/workflow/recalculate",
        json={"source_classification": "SYNTHETIC_DEMONSTRATION", "force": True},
        headers={"Authorization": f"Bearer {off_c_tok}"},
    )
    assert r_rec.status_code == 200, r_rec.text
    assert r_rec.json()["summary"]["files_reconstructed"] >= 550

    r_intel = client.get(
        "/api/workflow/intelligence?source_classification=SYNTHETIC_DEMONSTRATION",
        headers={"Authorization": f"Bearer {off_c_tok}"},
    )
    assert r_intel.status_code == 200
    intel = r_intel.json()
    assert intel["no_data"] is False
    assert len(intel["bottlenecks"]["stage_bottlenecks"]) >= 1
    assert intel["fifo_analysis"]["status"] == "COMPLETED"
    assert intel["heatmaps"]["small_sample_threshold"] == 3
    assert "corrupt" not in r_intel.text.lower()

    # Check Citizen Transparency view does NOT expose Module C individual workflow findings
    r_cit_transp = client.get("/api/citizen/public-transparency", headers={"Authorization": f"Bearer {cit_tok}"})
    assert r_cit_transp.status_code in (200, 404)
    if r_cit_transp.status_code == 200:
        assert "SYN-FILE-" not in r_cit_transp.text

    # Module B Diagnostic integrates safe aggregate workflow_insights cleanly
    r_diag = client.get("/api/analytics/diagnostic?period=2026-Q4", headers={"Authorization": f"Bearer {off_c_tok}"})
    assert r_diag.status_code == 200
    assert r_diag.json()["workflow_insights"]["available"] is True

    # Governance Analytics Assistant supports Module C FIFO, Conformance & Bottleneck queries with zero SQL leaks
    for q_txt in (
        "Where are files spending the most time and which stage is the bottleneck?",
        "Are there potential FIFO queue deviations?",
        "Are mandatory stages missing from any workflows?",
    ):
        r_a = client.post(
            "/api/oversight/assistant/query",
            json={"query": q_txt},
            headers={"Authorization": f"Bearer {off_c_tok}"},
        )
        assert r_a.status_code == 200
        low = r_a.text.lower()
        assert "select " not in low
        assert "workflow_events" not in low
        assert "corrupt" not in low
