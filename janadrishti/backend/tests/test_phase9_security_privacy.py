"""Phase 9 Security, Privacy, Multilingual Capability, Voice Privacy & Resilience Regression Suite."""
from __future__ import annotations

import json
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.ai.gemini_client import janadrishti_ai
from app.ai.language import LANGUAGE_CAPABILITY_REGISTRY, detect_language, normalize_multilingual_query
from app.auth.utils import create_access_token, get_password_hash
from app.database import Base, ensure_schema_upgrades, get_db
from app.main import app
from app.models import ConsentRecord, Conversation, Grievance, MLModelRegistry, User
from app.privacy.privacy_service import (
    apply_small_sample_disclosure_guard,
    propagate_consent_withdrawal,
    redact_multilingual_pii,
    sanitize_external_ai_payload,
)


@pytest.fixture()
def phase9_env(tmp_path):
    db_file = tmp_path / "phase9_test.db"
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
        cit_a = User(name="Citizen A", email="cit_a_p9@example.com", password=get_password_hash("CitAP9#1234"), role="CITIZEN")
        cit_b = User(name="Citizen B", email="cit_b_p9@example.com", password=get_password_hash("CitBP9#1234"), role="CITIZEN")
        admin = User(name="Admin P9", email="admin_p9@sakala.gov.in", password=get_password_hash("AdmP9#1234"), role="ADMIN")
        db.add_all([cit_a, cit_b, admin])
        db.commit()
        for u in (cit_a, cit_b, admin):
            db.refresh(u)

        tokens = {
            "cit_a": create_access_token({"sub": cit_a.email, "role": cit_a.role}),
            "cit_b": create_access_token({"sub": cit_b.email, "role": cit_b.role}),
            "admin": create_access_token({"sub": admin.email, "role": admin.role}),
        }
        yield {"db": db, "client": TestClient(app), "users": {"cit_a": cit_a, "cit_b": cit_b, "admin": admin}, "tokens": tokens}
    finally:
        db.close()
        app.dependency_overrides.pop(get_db, None)


def _auth(tok: str) -> dict:
    return {"Authorization": f"Bearer {tok}"}


def test_25_language_capability_registry_and_mixed_language_detection(phase9_env):
    client = phase9_env["client"]
    r = client.get("/api/languages/capabilities")
    assert r.status_code == 200
    data = r.json()
    assert data["total_languages"] == 25
    assert data["primary_jurisdiction_language"] == "kn"
    assert len(LANGUAGE_CAPABILITY_REGISTRY) == 25

    # Ensure unsupported voice capabilities are NOT advertised as implemented for Tulu/Kodava/Santali
    tcy = client.get("/api/languages/capabilities?code=tcy").json()["capabilities"]
    assert tcy["capabilities"]["speech_recognition"] == "unavailable"
    assert tcy["capabilities"]["speech_synthesis"] == "unavailable"

    # Mixed-language & transliterated Kannada detection
    assert detect_language("Income certificate apply madbeku") == "kn-latn"
    assert detect_language("Nanna GSC number status check madi") == "kn-latn"
    assert detect_language("ನನ್ನ ಆದಾಯ ಪ್ರಮಾಣಪತ್ರ ಇನ್ನೂ ಬಂದಿಲ್ಲ") == "kn"
    assert detect_language("RTI first appeal ಹೇಗೆ ಸಲ್ಲಿಸಬೇಕು?") == "mixed"
    assert detect_language("income certificate kaise banaye") == "hi-latn"
    _, enriched = normalize_multilingual_query("Nanna GSC status check madi")
    assert "sakala" in enriched.lower()


def test_multilingual_pii_redaction_and_complementary_small_sample_guard():
    sample = (
        "Applicant Name: Ramesh Kumar\nEmail: ramesh@example.com\nPhone: +91 9876543210\n"
        "Aadhaar: 1234-5678-9012\nRef: GSC-2026-99881\nAddress: 12 MG Road, Bengaluru\n"
        "Under Sakala Act 2011 Section 18."
    )
    cleaned, counts = redact_multilingual_pii(sample)
    assert "ramesh@example.com" not in cleaned
    assert "9876543210" not in cleaned
    assert "1234-5678-9012" not in cleaned
    assert "Ramesh Kumar" not in cleaned
    assert "GSC-2026-99881" not in cleaned
    assert "Section 18" in cleaned  # Preserves statutory section references
    assert counts["total_redactions"] >= 6

    # Small-sample complementary suppression prevents single-cell differencing against published total
    guarded = apply_small_sample_disclosure_guard({"Office A": 2, "Office B": 12, "Office C": 30}, min_threshold=5)
    assert "suppressed" in str(guarded["cells"]["Office A"]).lower()
    assert "complementary" in str(guarded["cells"]["Office B"]).lower()
    assert guarded["differencing_protected"] is True


def test_external_ai_privacy_guard_and_gemini_circuit_breaker():
    allowed, payload, meta = sanitize_external_ai_payload(
        "Confidential desk file for +91 9876543210",
        source_classification="AUTHORIZED_INTERNAL_GOVERNMENT",
    )
    assert allowed is False
    assert meta["blocked"] is True

    allowed_ok, cleaned_ok, meta_ok = sanitize_external_ai_payload(
        "Delay in GSC-112233 for citizen@example.com",
        source_classification="CONSENTED_CITIZEN_DATA",
    )
    assert allowed_ok is True
    assert "citizen@example.com" not in cleaned_ok

    # Circuit breaker opens cleanly after repeated failures and resets cleanly
    janadrishti_ai.reset_circuit_breaker()
    orig_client = janadrishti_ai.client
    orig_has = janadrishti_ai.has_api
    try:
        class _FailModels:
            def generate_content(self, **kwargs):
                raise RuntimeError("503 Service Unavailable")

        class _FailClient:
            models = _FailModels()

        janadrishti_ai.client = _FailClient()
        janadrishti_ai.has_api = True
        janadrishti_ai._circuit_failure_threshold = 2
        for _ in range(2):
            with pytest.raises(RuntimeError):
                janadrishti_ai._generate_with_retry("test")
        status = janadrishti_ai.get_resilience_status()
        assert status["circuit_state"] == "OPEN"
        assert status["consecutive_failures"] >= 2
    finally:
        janadrishti_ai.client = orig_client
        janadrishti_ai.has_api = orig_has
        janadrishti_ai.reset_circuit_breaker()


def test_citizen_privacy_dashboard_idor_and_consent_withdrawal_propagation(phase9_env):
    client = phase9_env["client"]
    db = phase9_env["db"]
    cit_a = phase9_env["users"]["cit_a"]
    tok_a = phase9_env["tokens"]["cit_a"]
    tok_b = phase9_env["tokens"]["cit_b"]
    tok_adm = phase9_env["tokens"]["admin"]

    # Create Citizen A conversation, consent, grievance & active citizen-trained ML model
    conv = Conversation(conversation_id="conv-a-001", user_id=cit_a.id, title="Private Chat", language="kn")
    consent = ConsentRecord(user_id=cit_a.id, purpose="ML_MODEL_TRAINING", consent_version="v1.1", granted=True)
    db.add_all([conv, consent])
    db.flush()
    g = Grievance(user_id=cit_a.id, grievance_text="Delayed khata", is_anonymized_consented=True, consent_id=consent.consent_id)
    m = MLModelRegistry(
        model_code="ML-CIT-TEST-1",
        model_purpose="COMPLAINT_CLASSIFIER",
        algorithm="SVC",
        model_version="v1",
        training_dataset_version="d1",
        source_classification="CONSENTED_CITIZEN_DATA",
        is_active=True,
    )
    db.add_all([g, m])
    db.commit()

    # Citizen B CANNOT delete Citizen A's conversation (IDOR blocked with 404)
    r_idor = client.delete("/api/privacy/citizen/conversations/conv-a-001", headers=_auth(tok_b))
    assert r_idor.status_code == 404

    # Citizen A exports own data & submits privacy request
    r_exp = client.get("/api/privacy/citizen/export", headers=_auth(tok_a))
    assert r_exp.status_code == 200
    assert r_exp.json()["profile"]["email"] == cit_a.email

    r_req = client.post(
        "/api/privacy/citizen/requests",
        headers=_auth(tok_a),
        json={"request_type": "ACCOUNT_DELETION", "reason": "Test erasure"},
    )
    assert r_req.status_code == 200
    assert r_req.json()["status"] == "UNDER_REVIEW"

    # Withdraw & propagate consent -> excludes grievance & flags ML model honestly
    r_wd = client.post(f"/api/privacy/citizen/consents/{consent.consent_id}/withdraw-propagate", headers=_auth(tok_a))
    assert r_wd.status_code == 200
    body = r_wd.json()
    assert body["grievances_excluded"] == 1
    assert "ML-CIT-TEST-1" in body["impacted_ml_models_flagged"]
    assert "cannot be retroactively unlearned" in body["unlearning_disclaimer"]

    # Citizen A can delete own conversation
    r_del = client.delete("/api/privacy/citizen/conversations/conv-a-001", headers=_auth(tok_a))
    assert r_del.status_code == 200

    # RBAC: Citizen denied admin retention & incident endpoints; Admin allowed
    assert client.get("/api/privacy/admin/retention-policies", headers=_auth(tok_a)).status_code == 403
    r_dry = client.post("/api/privacy/admin/retention-dry-run", headers=_auth(tok_adm))
    assert r_dry.status_code == 200
    assert r_dry.json()["dry_run"] is True
    assert r_dry.json()["destructive_actions_performed"] == 0
    assert len(r_dry.json()["policies"]) == 11

    r_inc = client.post(
        "/api/privacy/admin/incidents",
        headers=_auth(tok_adm),
        json={"severity": "HIGH", "category": "AUTH_ABUSE", "summary": "Simulated brute force probe", "affected_scope": "/api/auth/login"},
    )
    assert r_inc.status_code == 200
    assert r_inc.json()["incident_code"].startswith("INC-")
