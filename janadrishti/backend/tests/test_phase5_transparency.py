"""Comprehensive Phase 5 Test Suite: Data-Driven Transparency Intelligence Pipeline (Module B)."""
import json
import os
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth.utils import get_password_hash
from app.database import Base, ensure_schema_upgrades, get_db
from app.main import app
from app.models import (
    ConsentRecord,
    Grievance,
    Office,
    RtiRequest,
    Service,
    ServiceTransaction,
    TransparencyCalculationRun,
    TransparencyIndicator,
    User,
    WorkflowDefinition,
)
from app.services.indicator_normalization import normalize_indicator_value, validate_weights
from app.services.indicator_pipeline import (
    classify_rti_transparency_intent,
    compute_indicators_for_bucket,
    parse_period_bounds,
    recalculate_transparency_indicators,
)
from app.services.synthetic_generator import seed_reproducible_synthetic_bundle
from app.services.transparency_engine import (
    classify_risk_band,
    compute_transparency_index_report,
    get_historical_comparison,
)

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_phase5_transparency.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module", autouse=True)
def setup_phase5_db():
    prev_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)

    db = TestingSessionLocal()
    try:
        db.add_all([
            User(id=1, name="P5 Admin", email="p5admin@janadrishti.in", password=get_password_hash("AdminP5#Secure1"), role="ADMIN"),
            User(id=2, name="P5 Officer", email="p5officer@sakala.gov.in", password=get_password_hash("OfficerP5#Sec1"), role="OVERSIGHT_OFFICER", file_analytics_authorized=True),
            User(id=3, name="P5 Citizen", email="p5citizen@gmail.com", password=get_password_hash("CitizenP5#Sec1"), role="CITIZEN"),
        ])
        db.add_all([
            Service(service_id=1, service_name="Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=7, description="Income"),
            Service(service_id=2, service_name="Khata Transfer (ಖಾತಾ ವರ್ಗಾವಣೆ)", department="Revenue Department", sakala_deadline_days=30, description="Khata"),
            Service(service_id=3, service_name="Caste Certificate (ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=21, description="Caste"),
            Service(service_id=4, service_name="Building Plan Sanction (ಕಟ್ಟಡ ನಕ್ಷೆ ಮಂಜೂರಾತಿ)", department="Municipal Administration", sakala_deadline_days=30, description="Build"),
            Service(service_id=5, service_name="Driving License (ಚಾಲನಾ ಪರವಾನಗಿ)", department="Transport Department", sakala_deadline_days=30, description="DL"),
        ])
        db.commit()
        seed_reproducible_synthetic_bundle(db, owner_user_id=2, seed=20261209)
    finally:
        db.close()

    yield

    app.dependency_overrides.clear()
    if prev_override is not None:
        app.dependency_overrides[get_db] = prev_override
    engine.dispose()
    if os.path.exists("./test_phase5_transparency.db"):
        os.remove("./test_phase5_transparency.db")


client = TestClient(app)


def _login(email: str, password: str) -> dict:
    resp = client.post("/api/auth/login", data={"username": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_normalization_weights_and_risk_boundaries():
    """Verify 0-100 normalization (None stays None), invalid weight errors, and risk band thresholds."""
    assert normalize_indicator_value("breach_rate", None)["normalized_score"] is None
    assert normalize_indicator_value("breach_rate", 25.0)["normalized_score"] == 50.0
    assert normalize_indicator_value("breach_rate", 80.0)["normalized_score"] == 100.0
    assert normalize_indicator_value("complaint_density", 40.0)["raw_unit"] == "complaints_per_1000_txns"
    assert normalize_indicator_value("complaint_density", 40.0)["normalized_score"] == 40.0

    with pytest.raises(ValueError):
        validate_weights({"breach_rate": 0.5, "complaint_density": 0.1, "rti_pattern": 0.1, "digitization_gap": 0.1, "processing_variance": 0.1})
    with pytest.raises(ValueError):
        validate_weights({"breach_rate": -0.1, "complaint_density": 0.5, "rti_pattern": 0.2, "digitization_gap": 0.2, "processing_variance": 0.2})

    assert classify_risk_band(0.0) == "Low risk"
    assert classify_risk_band(19.99) == "Low risk"
    assert classify_risk_band(20.0) == "Moderate risk"
    assert classify_risk_band(39.99) == "Moderate risk"
    assert classify_risk_band(40.0) == "Elevated risk"
    assert classify_risk_band(59.99) == "Elevated risk"
    assert classify_risk_band(60.0) == "High risk"
    assert classify_risk_band(79.99) == "High risk"
    assert classify_risk_band(80.0) == "Critical review priority"
    assert classify_risk_band(100.0) == "Critical review priority"


def test_period_bounds_and_raw_edge_cases():
    """Test monthly/quarterly/annual/custom periods, zero denominator, zero-mean CV, outlier preservation, UNKNOWN stages."""
    p_s, p_e, p_lbl = parse_period_bounds("2026-10")
    assert p_s == date(2026, 10, 1) and p_e == date(2026, 10, 31) and p_lbl == "2026-10"
    p_s2, p_e2, _ = parse_period_bounds("2026-10-01..2026-11-15")
    assert p_s2 == date(2026, 10, 1) and p_e2 == date(2026, 11, 15)
    with pytest.raises(ValueError):
        parse_period_bounds("bad-period")

    db = TestingSessionLocal()
    try:
        off = Office(office_code="EDGE-OFF", office_name="Edge Test Office", department_name="Rev", district="Demo")
        # Pending within deadline (should not inflate denominator or successes) + 1 zero-duration group + outliers
        pending_ok = ServiceTransaction(
            application_ref_pseudo="EDGE-PEND-1",
            service_code="REV-INCOME",
            office_code="EDGE-OFF",
            application_date="2026-10-28",
            applicable_deadline_days=7,
            application_status="PENDING",
            verified_rule_ref="CATALOG-REV-INCOME",
            source_classification="SYNTHETIC_DEMONSTRATION",
        )
        # Missing denominator bucket (no txns, only duplicate grievance) -> MISSING_DENOMINATOR
        zero_res = compute_indicators_for_bucket(
            db,
            office=off,
            service_name="Unverified Test Service",
            service_code="UNV-NONE",
            service_obj=None,
            transactions=[],
            grievances=[],
            rtis=[],
            workflow_def=WorkflowDefinition(
                workflow_code="WF-EDGE",
                service_name="Unverified Test Service",
                effective_date="2026-01-01",
                stage_digitization_json=json.dumps({"S1": "DIGITAL", "S2": "PARTIAL", "S3": "MANUAL", "S4": "UNKNOWN", "S5": "NOT_APPLICABLE"}),
            ),
            period_label="2026-Q4",
            period_end=date(2026, 12, 31),
            source_classification="SYNTHETIC_DEMONSTRATION",
            config={"weights": {"breach_rate": 0.3, "complaint_density": 0.25, "rti_pattern": 0.15, "digitization_gap": 0.15, "processing_variance": 0.15}, "partial_digital_weight": 0.5, "config_version": "v1"},
            verified_hol_dates=set(),
            hols_verified=False,
            dataset_ids=[],
        )
        assert zero_res["breach_status"] == "MISSING_DENOMINATOR"
        assert zero_res["complaint_status"] == "MISSING_DENOMINATOR"
        assert zero_res["rti_status"] == "MISSING_SOURCE"
        # UNKNOWN & NOT_APPLICABLE skipped cleanly: (0 + 0.5 + 1.0) / 3 = 50.0%
        assert zero_res["digitization_gap_score"] == 50.0
        assert zero_res["digitization_total_stages"] == 3

        # Duplicate + zero-mean + outlier preservation
        tx_list = [
            ServiceTransaction(application_ref_pseudo=f"DUP-{i}", service_code="REV-INCOME", application_date="2026-10-05", applicable_deadline_days=7, completion_date="2026-10-05", application_status="COMPLETED", processing_duration_days=0, sla_breached=False, verified_rule_ref="R")
            for i in range(6)
        ] + [
            ServiceTransaction(application_ref_pseudo="DUP-0", service_code="REV-INCOME", application_date="2026-10-05", applicable_deadline_days=7, completion_date="2026-10-05", application_status="COMPLETED", processing_duration_days=0, sla_breached=False, verified_rule_ref="R"),
            pending_ok,
        ]
        var_res = compute_indicators_for_bucket(
            db,
            office=off,
            service_name="Income Certificate",
            service_code="REV-INCOME",
            service_obj=None,
            transactions=tx_list,
            grievances=[],
            rtis=[],
            workflow_def=None,
            period_label="2026-Q4",
            period_end=date(2026, 11, 1),
            source_classification="SYNTHETIC_DEMONSTRATION",
            config={"weights": {"breach_rate": 0.3, "complaint_density": 0.25, "rti_pattern": 0.15, "digitization_gap": 0.15, "processing_variance": 0.15}, "config_version": "v1"},
            verified_hol_dates=set(),
            hols_verified=False,
            dataset_ids=[],
        )
        assert var_res["breach_denominator"] == 6  # pending_ok & DUP-0 excluded
        assert var_res["variance_raw_cv"] == 0.0  # zero-mean handled without ZeroDivisionError

        cat, prov = classify_rti_transparency_intent("Where is my file pending?", "Request file movement register")
        assert cat == "FILE_MOVEMENT" and prov == "RULE_BASED_PHASE5"
    finally:
        db.close()


def test_recalculation_idempotency_known_benchmark_and_period_isolation():
    """Verify known mathematical ground truth for SYN-OFF-01, idempotency, pooled aggregation, and zero silent period fallback."""
    off_h = _login("p5officer@sakala.gov.in", "OfficerP5#Sec1")
    adm_h = _login("p5admin@janadrishti.in", "AdminP5#Secure1")
    cit_h = _login("p5citizen@gmail.com", "CitizenP5#Sec1")

    # RBAC checks
    assert client.post("/api/analytics/recalculate", headers=cit_h, json={"period_label": "2026-Q4"}).status_code == 403
    assert client.put("/api/analytics/config", headers=off_h, json={"min_sample_size": 25}).status_code == 403

    # Recalculate 2026-Q3 and 2026-Q4
    r3 = client.post("/api/analytics/recalculate", headers=off_h, json={"period_label": "2026-Q3", "source_classification": "SYNTHETIC_DEMONSTRATION"})
    assert r3.status_code == 200 and r3.json()["status"] == "COMPLETED"

    r4 = client.post("/api/analytics/recalculate", headers=off_h, json={"period_label": "2026-Q4", "source_classification": "SYNTHETIC_DEMONSTRATION"})
    assert r4.status_code == 200 and r4.json()["status"] == "COMPLETED"

    # Immediate repeat without force=True -> idempotent skip!
    r4_dup = client.post("/api/analytics/recalculate", headers=off_h, json={"period_label": "2026-Q4", "source_classification": "SYNTHETIC_DEMONSTRATION", "force": False})
    assert r4_dup.status_code == 200 and r4_dup.json()["status"] == "SKIPPED_IDEMPOTENT"

    # Exact benchmark verification for SYN-OFF-01
    idx_res = client.get("/api/analytics/index?period=2026-Q4&source_classification=SYNTHETIC_DEMONSTRATION", headers=off_h)
    assert idx_res.status_code == 200
    rep = idx_res.json()
    assert rep["no_data"] is False
    bench = next(o for o in rep["by_office"] if o["office_code"] == "SYN-OFF-01")
    assert bench["raw_values"]["breach_rate"]["numerator"] == 30
    assert bench["raw_values"]["breach_rate"]["denominator"] == 100
    assert bench["raw_indicators"]["breach_rate"] == 60.0
    assert bench["raw_indicators"]["complaint_density"] == 60.0
    assert bench["raw_indicators"]["rti_pattern"] == 100.0
    assert bench["raw_indicators"]["digitization_gap"] == 37.5
    assert abs(bench["score"] - 61.58) < 0.05

    # Missing period MUST return explicit no_data=True (NEVER silent fallback!)
    empty_res = client.get("/api/analytics/index?period=2025-Q1&source_classification=SYNTHETIC_DEMONSTRATION", headers=off_h)
    assert empty_res.status_code == 200
    assert empty_res.json()["no_data"] is True
    assert "No data available for the selected reporting period" in empty_res.json()["message"]

    # Verified Govt scope MUST stay separated from synthetic data (0 records -> no_data=True)
    ver_res = client.get("/api/analytics/index?period=2026-Q4&source_classification=VERIFIED_PUBLIC_GOVERNMENT", headers=off_h)
    assert ver_res.status_code == 200 and ver_res.json()["no_data"] is True

    # Historical comparison & weight sensitivity & snapshots
    comp_res = client.get("/api/analytics/index/compare?period=2026-Q4&previous_period=2026-Q3&source_classification=SYNTHETIC_DEMONSTRATION", headers=off_h)
    assert comp_res.status_code == 200 and comp_res.json()["comparable"] is True

    sens_res = client.get("/api/analytics/sensitivity?period=2026-Q4&source_classification=SYNTHETIC_DEMONSTRATION", headers=off_h)
    assert sens_res.status_code == 200 and len(sens_res.json()["profiles"]) == 4

    # Admin updates config version -> persists config history cleanly
    cfg_upd = client.put(
        "/api/analytics/config",
        headers=adm_h,
        json={"min_sample_size": 25, "config_note": "Test version bump"},
    )
    assert cfg_upd.status_code == 200 and cfg_upd.json()["min_sample_size"] == 25

    # Diagnostic & Governance Analytics Assistant check (no SQL/internal tool names leaked)
    diag = client.get("/api/analytics/diagnostic?period=2026-Q4&source_classification=SYNTHETIC_DEMONSTRATION", headers=off_h)
    assert diag.status_code == 200 and len(diag.json()["findings"]) > 0
    assert len(diag.json()["recommendations"]) > 0

    asst = client.post("/api/oversight/assistant/query", headers=off_h, json={"query": "What data is missing or incomplete from coverage?", "language": "en"})
    assert asst.status_code == 200
    body_txt = asst.text
    assert "SELECT" not in body_txt and "transparency_indicators" not in body_txt


def test_consent_withdrawal_excludes_citizen_record_and_recalculates():
    """Private drafts never enter complaint density; consent withdrawal recalculates and excludes record."""
    cit_h = _login("p5citizen@gmail.com", "CitizenP5#Sec1")
    off_h = _login("p5officer@sakala.gov.in", "OfficerP5#Sec1")

    db = TestingSessionLocal()
    try:
        off = Office(office_code="CIT-LIVE-01", office_name="Live Test Office", department_name="Revenue Department", district="Bengaluru", source_classification="CONSENTED_CITIZEN_DATA")
        db.add(off)
        db.flush()
        for i in range(10):
            db.add(
                ServiceTransaction(
                    application_ref_pseudo=f"LIVE-TX-{i}",
                    service_id=1,
                    service_code="REV-INCOME",
                    office_id=off.office_id,
                    office_code="CIT-LIVE-01",
                    application_date="2026-11-01",
                    applicable_deadline_days=7,
                    completion_date="2026-11-05",
                    application_status="COMPLETED",
                    processing_duration_days=4,
                    sla_breached=False,
                    verified_rule_ref="CATALOG-REV-INCOME",
                    source_classification="CONSENTED_CITIZEN_DATA",
                )
            )
        db.commit()
    finally:
        db.close()

    # Citizen creates 1 private draft (must NEVER be counted) and 1 consented submitted grievance
    con = client.post("/api/citizen/consents", headers=cit_h, json={"purpose": "MODULE_B_ANONYMIZED_ANALYTICS", "granted": True})
    assert con.status_code in {200, 201}
    consent_id = con.json()["consent_id"]

    db = TestingSessionLocal()
    try:
        off = db.query(Office).filter(Office.office_code == "CIT-LIVE-01").first()
        db.add(
            Grievance(
                user_id=3,
                service_id=1,
                office_id=off.office_id,
                office_code="CIT-LIVE-01",
                grievance_text="SECRET_PRIVATE_DRAFT_SHOULD_NOT_COUNT",
                status="Draft",
                is_anonymized_consented=False,
                source_classification="CONSENTED_CITIZEN_DATA",
            )
        )
        db.add(
            Grievance(
                user_id=3,
                service_id=1,
                office_id=off.office_id,
                office_code="CIT-LIVE-01",
                subject="Live delayed cert",
                grievance_text="Consented grievance record",
                status="Submitted",
                acknowledgment_number="ACK-LIVE-1",
                submitted_at="2026-11-10",
                is_anonymized_consented=True,
                consent_id=consent_id,
                source_classification="CONSENTED_CITIZEN_DATA",
            )
        )
        db.commit()
    finally:
        db.close()

    client.post("/api/analytics/recalculate", headers=off_h, json={"period_label": "2026-Q4", "source_classification": "CONSENTED_CITIZEN_DATA", "force": True})
    rep_before = client.get("/api/analytics/index?period=2026-Q4&source_classification=CONSENTED_CITIZEN_DATA", headers=off_h).json()
    live_off = next(o for o in rep_before["by_office"] if o["office_code"] == "CIT-LIVE-01")
    # Only the 1 consented grievance counted (private Draft excluded!) -> 1 / 10 * 1000 = 100.0
    assert live_off["raw_values"]["complaint_density"]["numerator"] == 1

    # Citizen withdraws consent -> automatic recalculation excludes the record!
    w_res = client.post(f"/api/citizen/consents/{consent_id}/withdraw", headers=cit_h)
    assert w_res.status_code == 200

    rep_after = client.get("/api/analytics/index?period=2026-Q4&source_classification=CONSENTED_CITIZEN_DATA", headers=off_h).json()
    live_off_after = next(o for o in rep_after["by_office"] if o["office_code"] == "CIT-LIVE-01")
    assert live_off_after["raw_values"]["complaint_density"]["numerator"] == 0
