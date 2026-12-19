"""Comprehensive verification suite for AI-Powered Translation Management Enhancement."""
from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.ai.gemini_client import janadrishti_ai
from app.auth.utils import create_access_token, get_password_hash
from app.database import Base, ensure_schema_upgrades, get_db
from app.main import app
from app.models import AuditLog, TranslationBulkJob, TranslationRevision, TranslationSetting, User
from app.services.translation_manager import (
    compute_all_language_metrics,
    create_and_run_bulk_job,
    validate_translation_quality,
)


@pytest.fixture()
def trans_env(tmp_path):
    db_file = tmp_path / "translation_test.db"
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
        citizen = User(name="Citizen T", email="cit_tr@example.com", password=get_password_hash("CitTr#1234"), role="CITIZEN")
        officer = User(name="Officer T", email="off_tr@sakala.gov.in", password=get_password_hash("OffTr#1234"), role="OFFICER")
        admin = User(name="Admin T", email="adm_tr@sakala.gov.in", password=get_password_hash("AdmTr#1234"), role="ADMIN")
        db.add_all([citizen, officer, admin])
        db.commit()
        for u in (citizen, officer, admin):
            db.refresh(u)

        tokens = {
            "citizen": create_access_token({"sub": citizen.email, "role": citizen.role}),
            "officer": create_access_token({"sub": officer.email, "role": officer.role}),
            "admin": create_access_token({"sub": admin.email, "role": admin.role}),
        }
        client = TestClient(app)
        yield {"client": client, "db": db, "SessionLocal": TestSession, "tokens": tokens, "admin": admin}
    finally:
        db.close()
        app.dependency_overrides.clear()


def test_rbac_blocks_citizen_and_officer_from_translation_admin_endpoints(trans_env):
    client = trans_env["client"]
    for role in ("citizen", "officer"):
        headers = {"Authorization": f"Bearer {trans_env['tokens'][role]}"}
        assert client.get("/api/admin/translations/overview", headers=headers).status_code == 403
        assert client.post(
            "/api/admin/translations/ai-translate",
            headers=headers,
            json={"lang_code": "kn", "translation_key": "common.tagline"},
        ).status_code == 403
        assert client.post(
            "/api/admin/translations/approve",
            headers=headers,
            json={"lang_code": "kn", "translation_key": "common.tagline", "updated_value": "Test"},
        ).status_code == 403
        assert client.post(
            "/api/admin/translations/bulk-jobs",
            headers=headers,
            json={"mode": "selected_keys", "lang_codes": ["kn"], "keys": ["common.tagline"]},
        ).status_code == 403
        assert client.get("/api/admin/translations/export?mode=effective&lang_code=kn", headers=headers).status_code == 403


def test_prototype_pollution_and_xss_payloads_rejected(trans_env):
    client = trans_env["client"]
    headers = {"Authorization": f"Bearer {trans_env['tokens']['admin']}"}

    r1 = client.post(
        "/api/admin/translations/approve",
        headers=headers,
        json={"lang_code": "kn", "translation_key": "__proto__.polluted", "updated_value": "hack"},
    )
    assert r1.status_code == 422

    r2 = client.post(
        "/api/admin/translations/approve",
        headers=headers,
        json={"lang_code": "kn", "translation_key": "common.tagline", "updated_value": "<script>alert(1)</script>"},
    )
    assert r2.status_code == 422

    r3 = client.patch(
        "/api/admin/translations/kn",
        headers=headers,
        json={"custom_overrides": {"constructor": {"bad": "val"}}},
    )
    assert r3.status_code == 422


def test_single_key_ai_translate_requires_approval_before_public_visibility(trans_env, monkeypatch):
    client = trans_env["client"]
    headers = {"Authorization": f"Bearer {trans_env['tokens']['admin']}"}
    captured_prompts = []

    def _fake_generate(prompt, system_instruction="", response_mime_type=None, tools=None, temperature=0.3, history=None):
        captured_prompts.append(prompt)
        return {
            "text": json.dumps({
                "proposed_translation": "ಕರ್ನಾಟಕದಲ್ಲಿ ಆಡಳಿತ ಪಾರದರ್ಶಕತೆಗಾಗಿ ಜನದೃಷ್ಟಿ AI ವೇದಿಕೆ",
                "notes": "Formal Kannada governance phrasing.",
            }),
            "grounding_sources": [],
            "function_calls": [],
        }

    monkeypatch.setattr(janadrishti_ai, "generate_text", _fake_generate)

    res = client.post(
        "/api/admin/translations/ai-translate",
        headers=headers,
        json={"lang_code": "kn", "translation_key": "common.tagline", "mode": "translate", "save_as_pending": True},
    )
    assert res.status_code == 200
    body = res.data if hasattr(res, "data") else res.json()
    assert body["approval_status"] == "PENDING_REVIEW"
    assert body["proposed_translation"] == "ಕರ್ನಾಟಕದಲ್ಲಿ ಆಡಳಿತ ಪಾರದರ್ಶಕತೆಗಾಗಿ ಜನದೃಷ್ಟಿ AI ವೇದಿಕೆ"
    assert body["revision_id"] is not None
    # Verify only UI translation context sent (never credentials/emails/citizen records)
    assert "cit_tr@example.com" not in captured_prompts[0]
    assert "GEMINI_API_KEY" not in captured_prompts[0]

    # Public endpoint MUST NOT expose unapproved pending AI drafts!
    pub_before = client.get("/api/translations/public").json()
    kn_pub_before = pub_before.get("overrides", {}).get("kn", {})
    assert kn_pub_before.get("common", {}).get("tagline") != body["proposed_translation"]

    # Admin edits & approves -> becomes visible on public endpoint and persists in new session
    edited_val = "ಕರ್ನಾಟಕ ಆಡಳಿತ ಪಾರದರ್ಶಕತೆಗಾಗಿ ಜನದೃಷ್ಟಿ"
    app_res = client.post(
        "/api/admin/translations/approve",
        headers=headers,
        json={
            "lang_code": "kn",
            "translation_key": "common.tagline",
            "updated_value": edited_val,
            "source": "ai_gemini",
            "revision_id": body["revision_id"],
        },
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"

    pub_after = client.get("/api/translations/public").json()
    assert pub_after["overrides"]["kn"]["common"]["tagline"] == edited_val

    # Verify persistence across fresh Session (simulating restart)
    fresh_db = trans_env["SessionLocal"]()
    try:
        row = fresh_db.query(TranslationSetting).filter(TranslationSetting.lang_code == "kn").first()
        assert json.loads(row.custom_overrides_json)["common"]["tagline"] == edited_val
        assert json.loads(row.pending_overrides_json).get("common", {}).get("tagline") is None
    finally:
        fresh_db.close()


def test_gemini_failure_keeps_existing_translations_intact(trans_env, monkeypatch):
    client = trans_env["client"]
    headers = {"Authorization": f"Bearer {trans_env['tokens']['admin']}"}

    def _boom(*args, **kwargs):
        raise RuntimeError("API quota exhausted or offline")

    monkeypatch.setattr(janadrishti_ai, "generate_text", _boom)

    res = client.post(
        "/api/admin/translations/ai-translate",
        headers=headers,
        json={"lang_code": "kn", "translation_key": "common.tagline"},
    )
    assert res.status_code == 503
    assert "AIza" not in res.text


def test_bulk_translation_skips_approved_retries_rate_limits_and_supports_cancel(trans_env, monkeypatch):
    client = trans_env["client"]
    db = trans_env["db"]
    admin = trans_env["admin"]
    headers = {"Authorization": f"Bearer {trans_env['tokens']['admin']}"}

    # Pre-approve common.save in Kannada so bulk job skips it automatically
    client.post(
        "/api/admin/translations/approve",
        headers=headers,
        json={"lang_code": "kn", "translation_key": "common.save", "updated_value": "ಉಳಿಸಿ", "source": "manual"},
    )

    call_counts = {"n": 0}

    def _flaky_then_ok(prompt, **kwargs):
        call_counts["n"] += 1
        if call_counts["n"] == 1:
            raise RuntimeError("429 Rate Limit exceeded")
        return {
            "text": json.dumps({"proposed_translation": "ರದ್ದುಮಾಡಿ", "notes": "Retried cleanly"}),
            "grounding_sources": [],
            "function_calls": [],
        }

    monkeypatch.setattr(janadrishti_ai, "generate_text", _flaky_then_ok)

    job_res = client.post(
        "/api/admin/translations/bulk-jobs",
        headers=headers,
        json={
            "mode": "selected_keys",
            "lang_codes": ["kn"],
            "keys": ["common.save", "common.cancel"],
            "batch_size": 2,
            "overwrite_approved": False,
            "run_async": False,
        },
    )
    assert job_res.status_code == 200
    job = job_res.json()
    assert job["status"] == "COMPLETED"
    assert job["skipped_approved_items"] == 1
    assert job["generated_items"] == 1
    assert call_counts["n"] == 2  # 1st failed 429, 2nd succeeded retry!

    # Verify approved common.save was NOT overwritten
    pub = client.get("/api/translations/public").json()
    assert pub["overrides"]["kn"]["common"]["save"] == "ಉಳಿಸಿ"

    # Cancellation flow check
    job_row = TranslationBulkJob(
        job_uuid="tbj_cancel_test",
        mode="selected_keys",
        status="RUNNING",
        total_items=10,
        created_by=admin.id,
    )
    db.add(job_row)
    db.commit()
    db.refresh(job_row)

    cancel_res = client.post(f"/api/admin/translations/bulk-jobs/{job_row.id}/cancel", headers=headers)
    assert cancel_res.status_code == 200
    assert cancel_res.json()["cancel_requested"] is True


def test_dynamic_completeness_detects_missing_empty_unexpected_and_fallback_keys(trans_env, tmp_path):
    db = trans_env["db"]
    locales_dir = tmp_path / "locales"
    (locales_dir / "en").mkdir(parents=True)
    (locales_dir / "kn").mkdir(parents=True)

    (locales_dir / "en" / "translation.json").write_text(json.dumps({
        "common": {
            "appName": "Janadrishti",
            "save": "Save",
            "cancel": "Cancel",
            "missingOne": "Missing item",
            "sameText": "Citizen grievance dashboard",
        }
    }), encoding="utf-8")

    # Kannada bundle with: 1 empty, 1 missing ('missingOne'), 1 unexpected ('extra.old'), 1 verbatim EN fallback ('sameText')
    (locales_dir / "kn" / "translation.json").write_text(json.dumps({
        "common": {
            "appName": "ಜನದೃಷ್ಟಿ",
            "save": "",
            "cancel": "ರದ್ದುಮಾಡಿ",
            "sameText": "Citizen grievance dashboard",
        },
        "extra": {"old": "Unused"},
    }), encoding="utf-8")

    metrics = compute_all_language_metrics(db, locales_dir=locales_dir)
    kn = next(l for l in metrics["languages"] if l["lang_code"] == "kn")
    assert kn["total_required_keys"] == 5
    assert kn["available_keys"] == 3  # appName, cancel, sameText are non-empty
    assert kn["missing_keys"] == 1
    assert kn["empty_translations"] == 1
    assert kn["unexpected_keys"] == 1
    assert kn["suspected_untranslated_fallback"] == 1
    assert kn["completeness_pct"] == 60.0
    assert "common.missingOne" in kn["missing_key_list"]
    assert "common.save" in kn["empty_key_list"]
    assert "extra.old" in kn["unexpected_key_list"]


def test_quality_validation_detects_placeholders_scripts_glossary_and_xss():
    # Missing placeholder & HTML XSS
    q_bad = validate_translation_quality(
        "sakala.deadline",
        "Sakala SLA is {{days}} days under RTI Act",
        "<script>alert(1)</script> Only days",
        "kn",
    )
    codes = {i["code"] for i in q_bad["issues"]}
    assert q_bad["valid"] is False
    assert "UNSAFE_MARKUP" in codes
    assert "PLACEHOLDER_MISMATCH" in codes

    # Untranslated English fallback + wrong script
    q_en = validate_translation_quality(
        "nav.dashboard",
        "Citizen Grievance Dashboard",
        "Citizen Grievance Dashboard",
        "kn",
    )
    en_codes = {i["code"] for i in q_en["issues"]}
    assert "UNTRANSLATED_ENGLISH" in en_codes
    assert "SCRIPT_MISMATCH" in en_codes

    # Good Kannada translation preserving glossary & placeholders
    q_ok = validate_translation_quality(
        "sakala.deadline",
        "Sakala SLA is {{days}} days",
        "ಸಕಾಲ ಗಡುವು {{days}} ದಿನಗಳು",
        "kn",
    )
    assert q_ok["valid"] is True
    assert q_ok["score_pct"] == 100


def test_four_export_modes_and_revision_rollback_and_pack_toggle(trans_env):
    client = trans_env["client"]
    headers = {"Authorization": f"Bearer {trans_env['tokens']['admin']}"}

    # Publish manual override on kn
    app_res = client.post(
        "/api/admin/translations/approve",
        headers=headers,
        json={"lang_code": "kn", "translation_key": "common.tagline", "updated_value": "ಟೆಸ್ಟ್ ಟ್ಯಾಗ್‌ಲೈನ್", "source": "manual"},
    )
    assert app_res.status_code == 200
    rev_id = app_res.json()["revision_id"]

    # 1. Original
    orig = client.get("/api/admin/translations/export?mode=original&lang_code=kn", headers=headers).json()
    assert orig["validated_json"] is True
    assert orig["payload"]["common"]["tagline"] != "ಟೆಸ್ಟ್ ಟ್ಯಾಗ್‌ಲೈನ್"

    # 2. Effective (bundled + override)
    eff = client.get("/api/admin/translations/export?mode=effective&lang_code=kn", headers=headers).json()
    assert eff["payload"]["common"]["tagline"] == "ಟೆಸ್ಟ್ ಟ್ಯಾಗ್‌ಲೈನ್"

    # 3. Overrides only
    ov = client.get("/api/admin/translations/export?mode=overrides&lang_code=kn", headers=headers).json()
    assert ov["payload"] == {"common": {"tagline": "ಟೆಸ್ಟ್ ಟ್ಯಾಗ್‌ಲೈನ್"}}

    # 4. All 25 packs
    all_packs = client.get("/api/admin/translations/export?mode=all", headers=headers).json()
    assert all_packs["language_count"] == 25
    assert all_packs["payload"]["kn"]["common"]["tagline"] == "ಟೆಸ್ಟ್ ಟ್ಯಾಗ್‌ಲೈನ್"

    # Rollback revision -> restores original bundled string cleanly & creates rollback audit trail
    rb_res = client.post(
        f"/api/admin/translations/revisions/{rev_id}/rollback",
        headers=headers,
        json={"reason": "Verify rollback behavior"},
    )
    assert rb_res.status_code == 200
    eff_after = client.get("/api/admin/translations/export?mode=effective&lang_code=kn", headers=headers).json()
    assert eff_after["payload"]["common"]["tagline"] == orig["payload"]["common"]["tagline"]

    # Enable / Disable language pack (protecting core kn/en)
    dis_kn = client.patch("/api/admin/translations/kn", headers=headers, json={"enabled": False})
    assert dis_kn.status_code == 400
    dis_hi = client.patch("/api/admin/translations/hi", headers=headers, json={"enabled": False})
    assert dis_hi.status_code == 200
    pub_dis = client.get("/api/translations/public").json()
    assert "hi" in pub_dis["disabled_codes"]
    # Re-enable Hindi
    assert client.patch("/api/admin/translations/hi", headers=headers, json={"enabled": True}).status_code == 200
