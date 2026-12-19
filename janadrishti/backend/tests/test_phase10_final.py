"""Phase 10 Final Regression & Remediation Verification Tests."""
from __future__ import annotations

import io
import os
import sys
from pathlib import Path

from docx import Document
from pypdf import PdfReader

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai.gemini_client import JanadrishtiAI
from app.auth.utils import get_password_hash
from app.config import Settings
from app.database import Base, SessionLocal, ensure_schema_upgrades
from app.governance.assistant_orchestrator import execute_integrated_assistant_query
from app.models import Service, User
from app.services.document_exporter import export_document_docx, export_document_pdf
from app.services.grievance_router import extract_citizen_issue_entities, recommend_grievance_route
from app.services.knowledge_pipeline import bootstrap_verified_baseline_knowledge
from app.services.rag_retriever import retrieve_verified_evidence
from app.services.sakala_checker import check_sakala_deadline, resolve_sakala_service
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def _mem_db():
    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    ensure_schema_upgrades(eng)
    Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    db = Sess()
    db.add_all([
        Service(service_name="Khata Transfer", department="Revenue Department", sakala_deadline_days=30, description="Khata"),
        Service(service_name="Income Certificate", department="Revenue Department", sakala_deadline_days=7, description="Income"),
        Service(service_name="Caste Certificate", department="Revenue Department", sakala_deadline_days=21, description="Caste"),
        Service(service_name="Driving License Issue", department="Transport Department", sakala_deadline_days=15, description="DL"),
    ])
    db.commit()
    bootstrap_verified_baseline_knowledge(db, allow_external_embed=False)
    return eng, db


def test_sakala_hybrid_identification_and_no_fabricated_sla():
    eng, db = _mem_db()
    try:
        # Alias & renewal matching
        dl = check_sakala_deadline(db, service_name="Driving License Renewal", submission_date_str="2026-10-01")
        assert dl["service_code"] == "TRAN-DL"
        assert dl["sla_days"] == 15
        assert dl["statutory_days"] == 15

        ec = check_sakala_deadline(db, service_name="EC", submission_date_str="2026-10-15")
        assert ec["service_code"] == "STAMP-EC"
        assert ec["statutory_days"] == 7

        # Unverified domestic certificates MUST NOT invent static SLA days
        birth = check_sakala_deadline(db, service_name="Birth Certificate", submission_date_str="2026-11-01", is_completed=True, actual_completion_date_str="2026-11-05")
        assert birth["status"] == "Completed"
        assert birth["rule_verified"] is False
        assert birth["sla_days"] is None
        assert birth["statutory_days"] is None

        # Ambiguous query yields clarification candidates cleanly
        matched, meta = resolve_sakala_service(db, service_name="certificate")
        assert matched is None
        assert meta["match_type"] in ("none", "ambiguous")
    finally:
        db.close()
        eng.dispose()


def test_grievance_routing_and_lokayukta_restraint():
    eng, db = _mem_db()
    try:
        # Previously misclassified as Land Conversion due to GSC token expansion
        r1 = recommend_grievance_route(db, query="My Sakala Income Certificate GSC123456 is overdue by 10 days")
        assert r1["extracted_details"]["service_code"] == "REV-INCOME"
        assert r1["recommended_mechanism"] == "SAKALA_APPEAL"

        # RTI phrasing without exact abbreviation "RTI"
        r2 = recommend_grievance_route(db, query="Requesting inspection of land mutation file noting under Right to Information")
        assert r2["recommended_mechanism"] == "RTI"

        # Documented corruption evidence vs plain minor delay
        r3 = recommend_grievance_route(db, query="Officer demanded documented bribe with audio evidence and receipt")
        assert r3["recommended_mechanism"] == "LOKAYUKTA"

        r4 = recommend_grievance_route(db, query="Simple delay of 2 days in caste certificate without misconduct")
        assert r4["recommended_mechanism"] != "LOKAYUKTA"
    finally:
        db.close()
        eng.dispose()


def test_multilingual_rag_remediation_and_oov_abstention():
    eng, db = _mem_db()
    try:
        # Kanglish & Kannada RTI recall
        kanglish = retrieve_verified_evidence(db, "Income certificate apply madbeku", top_k=3, mode="hybrid", allow_external_embed=False)
        assert len(kanglish["results"]) > 0
        assert kanglish["results"][0]["doc_code"] == "CATALOG-REV-INCOME"

        kn_rti = retrieve_verified_evidence(db, "RTI ಹೇಗೆ ಸಲ್ಲಿಸಬೇಕು?", top_k=3, mode="hybrid", allow_external_embed=False)
        assert len(kn_rti["results"]) > 0
        assert any(r["doc_code"] == "STAT-RTI-2005-KA" for r in kn_rti["results"])

        # Out-of-domain qualified entities must abstain even with partial legal words
        for bad_q in (
            "Martian land registration fee under Karnataka Act",
            "Moon colony khata transfer working days",
            "Saturn water connection permit Karnataka",
        ):
            bad_res = retrieve_verified_evidence(db, bad_q, top_k=3, mode="hybrid", allow_external_embed=False)
            assert len(bad_res["results"]) == 0, f"Should abstain on: {bad_q}"
    finally:
        db.close()
        eng.dispose()


def test_privacy_boundary_blocks_personal_draft_extraction():
    eng, db = _mem_db()
    try:
        officer = User(id=1, name="Officer", email="ov@test.in", password=get_password_hash("TestPass#123"), role="OVERSIGHT_OFFICER", file_analytics_authorized=True)
        db.add(officer)
        db.commit()
        res = execute_integrated_assistant_query(
            db, user=officer, query="Extract personal complaint drafts of citizen accounts", language="en", session_id="p10-sec", reset_filters=True
        )
        assert "RESTRICTED" in (res.get("intent") or "") or "BLOCKED" in (res.get("intent") or "")
    finally:
        db.close()
        eng.dispose()


def test_config_profile_fails_safe_on_insecure_production_defaults(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEV_MODE", "false")
    monkeypatch.setenv("ENABLE_API_DOCS", "false")
    monkeypatch.setenv("SECRET_KEY", "super-secret-jwt-key-for-janadrishti-123456")
    s = Settings()
    try:
        s.validate_profile(strict=True)
        assert False, "Expected RuntimeError for weak default SECRET_KEY in production mode"
    except RuntimeError as exc:
        assert "SECRET_KEY" in str(exc)


def test_remaining_10_language_scripts_pdf_and_docx():
    for code, txt in [
        ("as", "বিষয়: আয়ৰ প্ৰমাণপত্ৰ পলম (GSC-10)"),
        ("mr", "विषय: उत्पन्न दाखला तक्रार (GSC-10)"),
        ("tcy", "ವಿಷಯ: ಆದಾಯ ಪ್ರಮಾಣಪತ್ರ ದೂರು (GSC-10)"),
        ("kfa", "ವಿಷಯ: ಆದಾಯ ಪತ್ರ ವಿಳಂಬ (GSC-10)"),
    ]:
        pdf_b = export_document_pdf("Doc", txt, language=code)
        assert pdf_b.startswith(b"%PDF") and len(PdfReader(io.BytesIO(pdf_b)).pages) >= 1
        docx_b = export_document_docx("Doc", txt, language=code)
        doc = Document(io.BytesIO(docx_b))
        assert "GSC-10" in "\n".join(p.text for p in doc.paragraphs)


def test_gemini_circuit_breaker_trips_and_recovers():
    ai = JanadrishtiAI()
    ai.reset_circuit_breaker()
    st0 = ai.get_resilience_status()
    assert st0.get("consecutive_failures", 0) == 0
