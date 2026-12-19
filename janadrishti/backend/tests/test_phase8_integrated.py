"""Phase 8 Integrated GenAI Governance Intelligence & Cross-Module Analytics Test Suite."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth.utils import create_access_token, get_password_hash
from app.database import Base, ensure_schema_upgrades, get_db
from app.governance.assessment import (
    compare_before_after_periods,
    compute_cross_module_correlations,
    invalidate_cross_module_cache,
)
from app.governance.assistant_orchestrator import validate_grounded_response
from app.governance.authorization import resolve_authorization_context
from app.governance.dimensions import assert_strict_compatibility, normalize_period
from app.main import app
from app.models import (
    ConsentRecord,
    GovernanceAssessment,
    GovernanceReportRecord,
    Grievance,
    Service,
    TransparencyIndicator,
    User,
)
from app.services.indicator_pipeline import recalculate_transparency_indicators
from app.services.synthetic_generator import seed_reproducible_synthetic_bundle
from app.workflow.analytics_engine import run_workflow_intelligence_pipeline
from app.workflow.synthetic_workflow import seed_synthetic_workflow_bundle


@pytest.fixture()
def phase8_env(tmp_path):
    db_file = tmp_path / "phase8_test.db"
    eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    Base.metadata.create_all(bind=eng)
    ensure_schema_upgrades(eng)

    def _override_db():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_db
    db = TestSession()
    try:
        citizen = User(
            name="Citizen Test",
            email="citizen_p8@example.com",
            password=get_password_hash("CitizenP8#123"),
            role="CITIZEN",
            file_analytics_authorized=False,
        )
        admin = User(
            name="Admin Test",
            email="admin_p8@sakala.gov.in",
            password=get_password_hash("AdminP8#123"),
            role="ADMIN",
            file_analytics_authorized=False,
        )
        std_officer = User(
            name="Standard Officer",
            email="stdofficer_p8@sakala.gov.in",
            password=get_password_hash("StdOffP8#123"),
            role="OVERSIGHT_OFFICER",
            file_analytics_authorized=False,
        )
        modc_officer = User(
            name="Full Oversight Officer",
            email="fullofficer_p8@sakala.gov.in",
            password=get_password_hash("FullOffP8#123"),
            role="OVERSIGHT_OFFICER",
            file_analytics_authorized=True,
        )
        db.add_all([citizen, admin, std_officer, modc_officer])
        db.add_all([
            Service(service_name="Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=7, description="Income"),
            Service(service_name="Khata Transfer (ಖಾತಾ ವರ್ಗಾವಣೆ)", department="Revenue Department", sakala_deadline_days=30, description="Khata"),
            Service(service_name="Caste Certificate (ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=21, description="Caste"),
            Service(service_name="Building Plan Sanction (ಕಟ್ಟಡ ನಕ್ಷೆ ಮಂಜೂರಾತಿ)", department="Municipal Administration", sakala_deadline_days=30, description="Building"),
            Service(service_name="Driving License (ಚಾಲನಾ ಪರವಾನಗಿ)", department="Transport Department", sakala_deadline_days=30, description="DL"),
        ])
        db.commit()
        for u in (citizen, admin, std_officer, modc_officer):
            db.refresh(u)

        seed_reproducible_synthetic_bundle(db, owner_user_id=modc_officer.id)
        for period in ("2026-Q3", "2026-Q4"):
            recalculate_transparency_indicators(
                db, period_label=period, source_classification="SYNTHETIC_DEMONSTRATION", trigger_source="TEST_P8", force=True
            )
        seed_synthetic_workflow_bundle(db)
        run_workflow_intelligence_pipeline(db, source_classification="SYNTHETIC_DEMONSTRATION", force=True, triggered_by=modc_officer.id)

        tokens = {
            "citizen": create_access_token({"sub": citizen.email, "role": citizen.role}),
            "admin": create_access_token({"sub": admin.email, "role": admin.role}),
            "std_officer": create_access_token({"sub": std_officer.email, "role": std_officer.role}),
            "modc_officer": create_access_token({"sub": modc_officer.email, "role": modc_officer.role}),
        }
        client = TestClient(app)
        yield {
            "db": db,
            "client": client,
            "users": {
                "citizen": citizen,
                "admin": admin,
                "std_officer": std_officer,
                "modc_officer": modc_officer,
            },
            "tokens": tokens,
        }
    finally:
        db.close()
        app.dependency_overrides.pop(get_db, None)


def _auth(tok: str) -> dict:
    return {"Authorization": f"Bearer {tok}"}


def test_dimension_compatibility_and_period_normalization():
    assert normalize_period("2026-04") == "2026-Q2"
    assert normalize_period("2026-q4") == "2026-Q4"

    ok, issues = assert_strict_compatibility(
        {"office_name": "Bengaluru South", "service_name": "Khata Transfer", "period_label": "2026-Q4", "source_classification": "SYNTHETIC_DEMONSTRATION", "workflow_version": "1.0"},
        {"office_name": "Mysuru City", "service_name": "Income Certificate", "period_label": "2026-Q3", "source_classification": "VERIFIED_PUBLIC_GOVERNMENT", "workflow_version": "2.0"},
    )
    assert not ok
    assert len(issues) == 5


def test_authorization_gateway_strict_role_boundaries(phase8_env):
    client = phase8_env["client"]
    tokens = phase8_env["tokens"]

    # 1. Citizen denied Module A/B/C integrated endpoints & assistant & reports
    for path in (
        "/api/governance/assessment",
        "/api/governance/office-service-profile",
        "/api/governance/correlations",
        "/api/governance/interventions",
    ):
        r = client.get(path, headers=_auth(tokens["citizen"]))
        assert r.status_code == 403

    r_pub_blocked = client.get(
        "/api/governance/citizen-public-summary?source_classification=AUTHORIZED_INTERNAL_GOVERNMENT",
        headers=_auth(tokens["citizen"]),
    )
    assert r_pub_blocked.status_code == 403

    r_pub_ok = client.get("/api/governance/citizen-public-summary", headers=_auth(tokens["citizen"]))
    assert r_pub_ok.status_code == 200
    assert all(ev["originating_module"] != "MODULE_C_WORKFLOW" for ev in r_pub_ok.json()["evidence_objects"])

    # 2. Admin can access admin-monitoring ONLY (no confidential Module C desk/file movements), denied oversight interventions
    r_adm_ok = client.get("/api/governance/admin-monitoring", headers=_auth(tokens["admin"]))
    assert r_adm_ok.status_code == 200
    body = r_adm_ok.json()
    assert body["monitoring_scope"] == "ADMIN_SYSTEM_MONITORING_ONLY"
    assert "reconstructed_file_journeys" not in json.dumps(body)

    r_adm_denied = client.get("/api/governance/assessment", headers=_auth(tokens["admin"]))
    assert r_adm_denied.status_code == 403

    # 3. Standard Oversight officer without file_analytics_authorized does NOT receive Module C internal workflow data
    r_std = client.get("/api/governance/assessment?period=2026-Q4", headers=_auth(tokens["std_officer"]))
    assert r_std.status_code == 200
    std_data = r_std.json()
    assert std_data["authorization_tier"] == "OVERSIGHT_STANDARD"
    assert "MODULE_C_WORKFLOW" not in std_data["coverage"]["available_modules"]

    # 4. Full Oversight Officer receives 100% 3-module integration
    r_full = client.get("/api/governance/assessment?period=2026-Q4", headers=_auth(tokens["modc_officer"]))
    assert r_full.status_code == 200
    full_data = r_full.json()
    assert full_data["authorization_tier"] == "OVERSIGHT_MODULE_C"
    assert full_data["coverage"]["evidence_coverage_pct"] == 100.0
    assert set(full_data["coverage"]["available_modules"]) == {
        "MODULE_A_CITIZEN",
        "MODULE_B_INDEX_ML",
        "MODULE_C_WORKFLOW",
    }


def test_small_sample_correlation_guardrail_and_full_correlations(phase8_env):
    db = phase8_env["db"]
    officer = phase8_env["users"]["modc_officer"]
    ctx = resolve_authorization_context(officer)

    # Multi-unit 2026-Q4 dataset has >= 5 paired units -> real Spearman/Pearson computed
    res = compute_cross_module_correlations(db, ctx=ctx, source_classification="SYNTHETIC_DEMONSTRATION", period="2026-Q4")
    computed = [c for c in res["correlations"] if c["status"] == "COMPUTED"]
    assert len(computed) >= 2
    assert "does NOT prove causation" in computed[0]["interpretation_caveat"]

    # Future empty period -> 0 pairs -> explicit insufficient sample refusal
    small = compute_cross_module_correlations(db, ctx=ctx, source_classification="SYNTHETIC_DEMONSTRATION", period="2029-Q1")
    assert all(c["status"] == "INSUFFICIENT_SAMPLE_SIZE" for c in small["correlations"])


def test_intervention_lifecycle_before_after_and_reports(phase8_env):
    client = phase8_env["client"]
    db = phase8_env["db"]
    tok = phase8_env["tokens"]["modc_officer"]

    # Create intervention -> always starts as PROPOSED
    r_create = client.post(
        "/api/governance/interventions",
        headers=_auth(tok),
        json={
            "associated_findings": "High Khata SLA breach & workflow verification dwell",
            "proposed_intervention": "Automate checklist verification before physical handoff",
            "affected_office": "Bengaluru South",
            "affected_service": "Khata Transfer",
            "baseline_period": "2026-Q3",
        },
    )
    assert r_create.status_code == 200
    iv = r_create.json()
    assert iv["review_status"] == "PROPOSED"

    # Update lifecycle status + attach follow-up comparison
    r_upd = client.patch(
        f"/api/governance/interventions/{iv['intervention_id']}",
        headers=_auth(tok),
        json={
            "review_status": "MONITORING",
            "review_notes": "Pilot started in Q4",
            "followup_period": "2026-Q4",
        },
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["review_status"] == "MONITORING"
    assert "avg_risk_index" in r_upd.json()["followup_metrics"]

    # Export PDF and DOCX Governance Intelligence reports
    r_pdf = client.post(
        "/api/governance/reports/export",
        headers=_auth(tok),
        json={"format": "pdf", "period": "2026-Q4", "baseline_period": "2026-Q3", "followup_period": "2026-Q4"},
    )
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")

    r_docx = client.post(
        "/api/governance/reports/export",
        headers=_auth(tok),
        json={"format": "docx", "period": "2026-Q4", "baseline_period": "2026-Q3", "followup_period": "2026-Q4"},
    )
    assert r_docx.status_code == 200
    assert r_docx.content[:2] == b"PK"

    assert db.query(GovernanceReportRecord).count() == 2


def test_assistant_multi_turn_isolation_and_validator_gate(phase8_env):
    client = phase8_env["client"]
    tok_full = phase8_env["tokens"]["modc_officer"]
    tok_std = phase8_env["tokens"]["std_officer"]

    # Turn 1 sets session filter cleanly for full officer
    r1 = client.post(
        "/api/oversight/assistant/query",
        headers=_auth(tok_full),
        json={"query": "Compare 2026-Q3 vs 2026-Q4 for Khata Transfer in Bengaluru South", "language": "en"},
    )
    assert r1.status_code == 200
    b1 = r1.json()
    sid = b1["session_id"]
    assert sid
    assert "Khata Transfer" in json.dumps(b1["active_filters"])

    # Session filter isolation: std_officer using SAME session_id gets isolated context & CANNOT access Module C bottlenecks
    r_cross = client.post(
        "/api/oversight/assistant/query",
        headers=_auth(tok_std),
        json={"query": "Show stage bottleneck dwell hours", "session_id": sid, "language": "en"},
    )
    assert r_cross.status_code == 200
    assert "RESTRICTED" in r_cross.json()["analysis_type"] or "UNAUTHORIZED" in r_cross.json()["analysis_type"]
    assert r_cross.json()["active_filters"] == {}

    # Reset filters cleanly
    r_reset = client.post(f"/api/oversight/assistant/reset?session_id={sid}", headers=_auth(tok_full))
    assert r_reset.status_code == 200

    # Post-Generation Validator catches raw SQL, hallucinated numbers, and fabricated monetary savings
    safe_txt, vstat = validate_grounded_response(
        generated_text="SELECT * FROM service_transactions reveals Rs 950000 saved and 8888.5% boost [CITE-99].",
        evidence_objects=[{"value": 42.5, "sample_size": 100}],
        extra_structs={},
        rag_citations=[],
        deterministic_fallback="Verified deterministic summary: risk index is 42.5 (n=100).",
    )
    assert vstat["fallback_used"] is True
    assert "SELECT" not in safe_txt
    assert "42.5" in safe_txt


def test_cross_module_cache_invalidation_and_consent_withdrawal(phase8_env):
    client = phase8_env["client"]
    db = phase8_env["db"]
    tok = phase8_env["tokens"]["modc_officer"]

    # Populate assessment cache row
    r1 = client.get("/api/governance/assessment?period=2026-Q4", headers=_auth(tok))
    assert r1.status_code == 200
    assert db.query(GovernanceAssessment).filter(GovernanceAssessment.compatibility_status == "COMPATIBLE").count() >= 1

    # Invalidate cache via upstream change hook -> marked STALE_INVALIDATED
    stale_cnt = invalidate_cross_module_cache(db, reason="Unit test consent withdrawal", actor_id=1)
    assert stale_cnt >= 1
    assert db.query(GovernanceAssessment).filter(GovernanceAssessment.compatibility_status == "STALE_INVALIDATED").count() >= 1

    # Next fetch cleanly recomputes fresh non-stale row
    r2 = client.get("/api/governance/assessment?period=2026-Q4&force_recompute=true", headers=_auth(tok))
    assert r2.status_code == 200
    assert r2.json()["compatibility_status"] == "COMPATIBLE"
