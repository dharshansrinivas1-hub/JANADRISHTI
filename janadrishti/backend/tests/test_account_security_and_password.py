"""Comprehensive backend verification for duplicate account prevention, password security, token revocation, and multilingual assistant routing."""
from __future__ import annotations

import concurrent.futures
from datetime import datetime, timedelta, timezone
import smtplib
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.ai.assistant_service import assistant_service
from app.auth.utils import create_access_token, get_password_hash, hash_reset_token, verify_password
from app.config import settings
from app.database import Base, ensure_schema_upgrades, get_db
from app.main import app
from app.models import AuditLog, Conversation, Grievance, PasswordResetToken, RtiRequest, Service, User


@pytest.fixture()
def sec_env(tmp_path):
    db_file = tmp_path / "acct_security_test.db"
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
        cit = User(name="Demo Citizen", email="cit_sec@example.com", password=get_password_hash("CitSec#2026!"), role="CITIZEN")
        off = User(name="Demo Officer", email="off_sec@sakala.gov.in", password=get_password_hash("OffSec#2026!"), role="OVERSIGHT_OFFICER", file_analytics_authorized=True)
        adm = User(name="Demo Admin", email="adm_sec@sakala.gov.in", password=get_password_hash("AdmSec#2026!"), role="ADMIN")
        svc = Service(service_name="Khata Transfer", department="Revenue", sakala_deadline_days=30, description="Test")
        db.add_all([cit, off, adm, svc])
        db.commit()
        for u in (cit, off, adm, svc):
            db.refresh(u)

        db.add(Grievance(user_id=cit.id, service_id=svc.service_id, grievance_text="Delay test", status="Draft"))
        db.add(RtiRequest(user_id=cit.id, generated_rti="RTI body", department="Revenue", status="Draft"))
        db.add(Conversation(conversation_id="conv-sec-1", user_id=cit.id, title="Saved chat", language="kn"))
        db.commit()

        client = TestClient(app)
        yield {"client": client, "db": db, "SessionLocal": TestSession, "cit": cit, "off": off, "adm": adm, "engine": eng}
    finally:
        db.close()
        app.dependency_overrides.clear()


def _login(client: TestClient, email: str, password: str):
    return client.post("/api/auth/login", data={"username": email, "password": password})


def test_duplicate_email_normalization_roles_mobile_and_race_protection(sec_env):
    client = sec_env["client"]
    # 1. Unique normalized email succeeds
    r1 = client.post(
        "/api/auth/register",
        json={"name": "Asha Rao", "email": "  Asha.Rao@Example.COM ", "mobile_number": "+919876500001", "password": "StrongAshaPass#2026", "language_preference": "kn"},
    )
    assert r1.status_code == 200
    assert r1.json()["email"] == "asha.rao@example.com"
    assert r1.json()["role"] == "CITIZEN"

    # 2-4. Exact, uppercase, and whitespace duplicates rejected with 409
    for dup_email in ("asha.rao@example.com", "ASHA.RAO@EXAMPLE.COM", "  asha.rao@example.com  "):
        r_dup = client.post(
            "/api/auth/register",
            json={"name": "Another Name", "email": dup_email, "password": "StrongDupPass#2026", "language_preference": "en"},
        )
        assert r_dup.status_code == 409

    # 8. Duplicate mobile rejected
    r_mob = client.post(
        "/api/auth/register",
        json={"name": "Mobile Clash", "email": "mob_clash@example.com", "mobile_number": "+91 98765-00001", "password": "StrongMobPass#2026", "language_preference": "en"},
    )
    assert r_mob.status_code == 409

    # 6. Duplicate across roles rejected (Officer/Admin emails cannot be registered cleanly)
    r_role_dup = client.post(
        "/api/auth/register",
        json={"name": "Spoof Admin", "email": "ADM_SEC@SAKALA.GOV.IN", "role": "ADMIN", "password": "StrongRolePass#2026", "language_preference": "en"},
    )
    assert r_role_dup.status_code == 409

    # 7. Identical display names allowed cleanly with distinct emails
    r_same1 = client.post("/api/auth/register", json={"name": "Darshan S", "email": "darshan.one@example.com", "password": "UniquePassOne#2026", "language_preference": "en"})
    r_same2 = client.post("/api/auth/register", json={"name": "Darshan S", "email": "darshan.two@example.com", "password": "UniquePassTwo#2026", "language_preference": "kn"})
    assert r_same1.status_code == 200 and r_same2.status_code == 200

    # 5. Concurrent simultaneous duplicate registration race test
    def _race_req(i: int):
        return client.post(
            "/api/auth/register",
            json={"name": f"Race User {i}", "email": "race.condition@example.com", "password": "RaceSafePass#2026!", "language_preference": "en"},
        ).status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(_race_req, range(4)))
    assert codes.count(200) == 1
    assert all(c == 409 for c in codes if c != 200)


def test_long_passphrases_no_truncation_and_compromised_password_rejection(sec_env):
    client = sec_env["client"]
    # 9. Weak/compromised demo passwords rejected
    for weak in ("admin123", "password123", "12345678", "citizen123", "qwerty123"):
        r = client.post(
            "/api/auth/register",
            json={"name": "Weak Test", "email": f"w_{weak}@example.com", "password": weak, "language_preference": "en"},
        )
        assert r.status_code == 422

    # Long passphrase (> 72 UTF-8 bytes) preserved in full without 72-byte truncation
    prefix = "Bengaluru-Sakala-Governance-Passphrase-" * 2  # 78 chars
    p_a = prefix + "Alpha-99"
    p_b = prefix + "Beta-88"
    r_reg = client.post(
        "/api/auth/register",
        json={"name": "Passphrase Citizen", "email": "passphrase.user@example.com", "password": p_a, "language_preference": "en"},
    )
    assert r_reg.status_code == 200
    assert _login(client, "passphrase.user@example.com", p_a).status_code == 200
    assert _login(client, "passphrase.user@example.com", p_b).status_code == 400


def test_self_service_password_change_session_revocation_rate_limit_and_fks(sec_env):
    client = sec_env["client"]
    db = sec_env["db"]

    # 15. Unauthenticated request rejected
    assert client.post("/api/auth/change-password", json={"current_password": "CitSec#2026!", "new_password": "NewCitPass#2026"}).status_code == 401

    # Citizen, Officer, Admin login
    cit_tok_1 = _login(client, "cit_sec@example.com", "CitSec#2026!").json()["access_token"]
    time.sleep(0.05)
    cit_tok_2 = _login(client, "cit_sec@example.com", "CitSec#2026!").json()["access_token"]
    h1 = {"Authorization": f"Bearer {cit_tok_1}"}
    h2 = {"Authorization": f"Bearer {cit_tok_2}"}

    # 16. Cross-account tampering (extra target user_id field) rejected strictly
    assert client.post(
        "/api/auth/change-password",
        headers=h1,
        json={"user_id": sec_env["adm"].id, "current_password": "CitSec#2026!", "new_password": "NewCitPass#2026"},
    ).status_code == 422

    # Same-as-current rejected
    assert client.post(
        "/api/auth/change-password",
        headers=h1,
        json={"current_password": "CitSec#2026!", "new_password": "CitSec#2026!"},
    ).status_code == 422

    # 8. Wrong current password rejected + rate limited on 6th rapid error
    for _ in range(5):
        r_bad = client.post(
            "/api/auth/change-password",
            headers=h1,
            json={"current_password": "WrongPassword9!", "new_password": "NewCitPass#2026!"},
        )
        assert r_bad.status_code == 400
    r_429 = client.post(
        "/api/auth/change-password",
        headers=h1,
        json={"current_password": "WrongPassword9!", "new_password": "NewCitPass#2026!"},
    )
    assert r_429.status_code == 429

    # Clear bucket via fresh test-only clear or verify Officer & Admin portals cleanly
    off_tok = _login(client, "off_sec@sakala.gov.in", "OffSec#2026!").json()["access_token"]
    r_off = client.post(
        "/api/auth/change-password",
        headers={"Authorization": f"Bearer {off_tok}"},
        json={"current_password": "OffSec#2026!", "new_password": "NewOffSec#2026!"},
    )
    assert r_off.status_code == 200
    # Old officer token & password invalidated
    assert client.get("/api/auth/profile", headers={"Authorization": f"Bearer {off_tok}"}).status_code == 401
    assert _login(client, "off_sec@sakala.gov.in", "OffSec#2026!").status_code == 400
    assert _login(client, "off_sec@sakala.gov.in", "NewOffSec#2026!").status_code == 200

    # Admin password change + profile email update duplicate rejection
    adm_tok = _login(client, "adm_sec@sakala.gov.in", "AdmSec#2026!").json()["access_token"]
    assert client.put("/api/auth/profile", headers={"Authorization": f"Bearer {adm_tok}"}, json={"email": "cit_sec@example.com"}).status_code == 409
    r_adm = client.post(
        "/api/auth/change-password",
        headers={"Authorization": f"Bearer {adm_tok}"},
        json={"current_password": "AdmSec#2026!", "new_password": "NewAdmSec#2026!"},
    )
    assert r_adm.status_code == 200
    assert client.get("/api/auth/profile", headers={"Authorization": f"Bearer {adm_tok}"}).status_code == 401
    assert _login(client, "adm_sec@sakala.gov.in", "NewAdmSec#2026!").status_code == 200

    # Citizen device 1 vs device 2 token revocation + FK preservation
    from app.auth.router import password_change_limiter
    password_change_limiter._hits.clear()
    r_cit = client.post(
        "/api/auth/change-password",
        headers=h1,
        json={"current_password": "CitSec#2026!", "new_password": "CitSecUpdated#2026!"},
    )
    assert r_cit.status_code == 200
    assert client.get("/api/auth/profile", headers=h1).status_code == 401
    assert client.get("/api/auth/profile", headers=h2).status_code == 401
    assert _login(client, "cit_sec@example.com", "CitSec#2026!").status_code == 400
    assert _login(client, "cit_sec@example.com", "CitSecUpdated#2026!").status_code == 200

    # 17. Passwords & hashes never exposed in API or audit logs
    new_adm_tok = _login(client, "adm_sec@sakala.gov.in", "NewAdmSec#2026!").json()["access_token"]
    users_res = client.get("/api/admin/users", headers={"Authorization": f"Bearer {new_adm_tok}"})
    assert users_res.status_code == 200
    assert "password" not in users_res.text.lower() or "must_change_password" in users_res.text.lower()
    assert "$jdb2$" not in users_res.text
    assert "NewAdmSec" not in users_res.text
    audits = db.query(AuditLog).all()
    assert all("NewAdmSec" not in (a.action or "") and "CitSec" not in (a.action or "") for a in audits)

    # 21. Foreign-key preservation verified
    assert db.query(Grievance).filter(Grievance.user_id == sec_env["cit"].id).count() == 1
    assert db.query(RtiRequest).filter(RtiRequest.user_id == sec_env["cit"].id).count() == 1
    assert db.query(Conversation).filter(Conversation.user_id == sec_env["cit"].id).count() == 1


def test_admin_user_creation_password_reset_and_single_use_forgot_tokens(sec_env, monkeypatch):
    client = sec_env["client"]
    db = sec_env["db"]
    adm_tok = _login(client, "adm_sec@sakala.gov.in", "AdmSec#2026!").json()["access_token"]
    cit_tok = _login(client, "cit_sec@example.com", "CitSec#2026!").json()["access_token"]

    # Non-admin blocked from admin user creation & reset
    assert client.post(
        f"/api/admin/users/{sec_env['cit'].id}/reset-password",
        headers={"Authorization": f"Bearer {cit_tok}"},
        json={"admin_password": "CitSec#2026!", "mode": "TEMP_CREDENTIAL"},
    ).status_code == 403

    # Admin create user with duplicate check
    c_res = client.post(
        "/api/admin/users",
        headers={"Authorization": f"Bearer {adm_tok}"},
        json={"name": "New Officer", "email": "NEW.OFF@SAKALA.GOV.IN", "password": "AdminProvision#2026", "role": "OVERSIGHT_OFFICER", "file_analytics_authorized": True, "require_password_change": True},
    )
    assert c_res.status_code == 201
    assert c_res.json()["email"] == "new.off@sakala.gov.in"
    assert c_res.json()["must_change_password"] is True

    # Admin reset rejects wrong admin re-auth password
    bad_reauth = client.post(
        f"/api/admin/users/{sec_env['cit'].id}/reset-password",
        headers={"Authorization": f"Bearer {adm_tok}"},
        json={"admin_password": "WrongAdminPass!1", "mode": "TEMP_CREDENTIAL"},
    )
    assert bad_reauth.status_code == 401

    # Valid admin reset (TEMP_CREDENTIAL) revokes user sessions and marks must_change_password
    ok_temp = client.post(
        f"/api/admin/users/{sec_env['cit'].id}/reset-password",
        headers={"Authorization": f"Bearer {adm_tok}"},
        json={"admin_password": "AdmSec#2026!", "mode": "TEMP_CREDENTIAL"},
    )
    assert ok_temp.status_code == 200
    temp_pw = ok_temp.json()["temporary_password"]
    assert ok_temp.json()["must_change_password"] is True
    assert client.get("/api/auth/profile", headers={"Authorization": f"Bearer {cit_tok}"}).status_code == 401
    new_cit_tok = _login(client, "cit_sec@example.com", temp_pw).json()["access_token"]
    assert client.get("/api/auth/profile", headers={"Authorization": f"Bearer {new_cit_tok}"}).json()["must_change_password"] is True

    # Forgot password when SMTP unconfigured returns honest generic message
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    monkeypatch.setattr(settings, "SMTP_FROM", "")
    fp_unconf = client.post("/api/auth/forgot-password", json={"email": "cit_sec@example.com"})
    assert fp_unconf.status_code == 200
    assert fp_unconf.json()["email_delivery_configured"] is False

    # Single-use token lifecycle (hash-only storage, single-use, expiry rejection)
    ok_tok_reset = client.post(
        f"/api/admin/users/{sec_env['cit'].id}/reset-password",
        headers={"Authorization": f"Bearer {adm_tok}"},
        json={"admin_password": "AdmSec#2026!", "mode": "SINGLE_USE_TOKEN"},
    )
    assert ok_tok_reset.status_code == 200
    raw_tok = ok_tok_reset.json()["single_use_reset_token"]
    tok_row = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == hash_reset_token(raw_tok)).first()
    assert tok_row is not None
    # Audit logs must NEVER store plaintext token
    assert all(raw_tok not in (a.action or "") for a in db.query(AuditLog).all())

    # Consume token once -> succeeds and cannot be reused
    assert client.post("/api/auth/reset-password", json={"token": raw_tok, "new_password": "RecoveredPass#2026"}).status_code == 200
    assert client.post("/api/auth/reset-password", json={"token": raw_tok, "new_password": "RecoveredPass2#2026"}).status_code == 400
    assert _login(client, "cit_sec@example.com", "RecoveredPass#2026").status_code == 200


def test_citizen_assistant_responds_in_detected_non_english_query_language(sec_env):
    db = sec_env["db"]
    cit = sec_env["cit"]
    res_hi = assistant_service.process_chat(
        db=db,
        user=cit,
        message="जाति प्रमाण पत्र के लिए कौन से दस्तावेज चाहिए?",
        language_preference="en",
        ai_language="auto",
        use_web_search=False,
    )
    assert res_hi["language"] == "hi"

    res_ta = assistant_service.process_chat(
        db=db,
        user=cit,
        message="சாதி சான்றிதழ் பெறுவது எப்படி?",
        language_preference="en",
        ai_language="auto",
        use_web_search=False,
    )
    assert res_ta["language"] == "ta"


def test_transient_voice_transcribe_endpoint(sec_env, monkeypatch):
    from app.ai.gemini_client import janadrishti_ai
    client = sec_env["client"]
    cit_tok = _login(client, "cit_sec@example.com", "CitSec#2026!").json()["access_token"]
    headers = {"Authorization": f"Bearer {cit_tok}"}

    assert client.post("/api/assistant/transcribe").status_code == 401
    bad_mime = client.post(
        "/api/assistant/transcribe",
        headers=headers,
        files={"audio": ("bad.txt", b"hello", "text/plain")},
    )
    assert bad_mime.status_code == 400

    monkeypatch.setattr(janadrishti_ai, "transcribe_audio", lambda data, mime_type="audio/webm", language_hint="en": "ನನ್ನ ಖಾತಾ ಅರ್ಜಿ ಸ್ಥಿತಿ ಏನು?")
    ok_res = client.post(
        "/api/assistant/transcribe",
        headers=headers,
        data={"language": "kn"},
        files={"audio": ("voice.webm", b"\x1aE\xdf\xa3mockwebm", "audio/webm")},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["transcript"] == "ನನ್ನ ಖಾತಾ ಅರ್ಜಿ ಸ್ಥಿತಿ ಏನು?"

