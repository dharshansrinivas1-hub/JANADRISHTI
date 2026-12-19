"""Comprehensive Phase 6 Test Suite: ML Classification, RTI NLP, Clustering, Anomaly Detection, Integrity & RBAC."""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth.utils import get_password_hash
from app.database import Base, ensure_schema_upgrades, get_db
from app.main import app
from app.ml.anomaly import _mad_and_modified_z, run_administrative_anomaly_detection
from app.ml.classifiers import (
    ARTIFACT_DIR,
    check_consent_impact_on_models,
    classify_grievances,
    classify_rti_text,
    load_verified_model_bundle,
    review_complaint_classification,
    rollback_ml_model,
    train_complaint_classifier,
    train_rti_classifier,
)
from app.ml.clustering import (
    detect_emerging_patterns,
    find_similar_complaints,
    run_semantic_clustering,
)
from app.ml.datasets import prepare_authorized_db_grievances
from app.ml.preprocessing import extract_secondary_tags, preprocess_governance_text
from app.models import (
    AdministrativeAnomaly,
    ComplaintClassification,
    ConsentRecord,
    Grievance,
    MLModelRegistry,
    Office,
    RtiRequest,
    Service,
    ServiceTransaction,
    User,
)
from app.services.indicator_pipeline import _compute_input_signature
from app.services.synthetic_generator import seed_reproducible_synthetic_bundle

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_phase6_ml.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="module", autouse=True)
def setup_phase6_db():
    prev_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)

    db = TestingSessionLocal()
    try:
        db.add_all([
            User(id=1, name="P6 Admin", email="p6admin@janadrishti.in", password=get_password_hash("AdminP6#Secure1"), role="ADMIN"),
            User(id=2, name="P6 Officer", email="p6officer@sakala.gov.in", password=get_password_hash("OfficerP6#Sec1"), role="OVERSIGHT_OFFICER", file_analytics_authorized=True),
            User(id=3, name="P6 Citizen", email="p6citizen@gmail.com", password=get_password_hash("CitizenP6#Sec1"), role="CITIZEN"),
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

    if prev_override is not None:
        app.dependency_overrides[get_db] = prev_override
    else:
        app.dependency_overrides.pop(get_db, None)
    try:
        os.remove("test_phase6_ml.db")
    except OSError:
        pass


client = TestClient(app)


def _login(email: str, password: str) -> str:
    res = client.post("/api/auth/login", data={"username": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_phase5_input_signature_detects_in_place_record_mutation():
    """Phase 5 fix verification: in-place field changes without count change must invalidate signature."""
    db = TestingSessionLocal()
    try:
        sig1 = _compute_input_signature(db, "2026-Q4", "SYNTHETIC_DEMONSTRATION", "v1.0-default")
        g = db.query(Grievance).filter(Grievance.source_classification == "SYNTHETIC_DEMONSTRATION").first()
        orig_cat = g.complaint_category
        g.complaint_category = "PROCEDURAL_COMPLEXITY" if orig_cat != "PROCEDURAL_COMPLEXITY" else "SERVICE_DELAY"
        db.commit()
        sig2 = _compute_input_signature(db, "2026-Q4", "SYNTHETIC_DEMONSTRATION", "v1.0-default")
        assert sig1 != sig2
        g.complaint_category = orig_cat
        db.commit()
    finally:
        db.close()


def test_multilingual_preprocessing_and_pii_masking():
    kn_sample = "ನನ್ನ ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ ಅರ್ಜಿ 40 ದಿನದಿಂದ ಬಾಕಿ ಇದೆ, ಫೋನ್ 9876543210 ಹಾಗೂ ಆಧಾರ್ 1234 5678 9012 ಇಲ್ಲ."
    prep = preprocess_governance_text(kn_sample)
    assert prep["language"] == "kn"
    assert "9876543210" not in prep["anonymized_text"]
    assert "1234 5678 9012" not in prep["anonymized_text"]
    assert len(prep["dedup_hash"]) == 24

    tags = extract_secondary_tags("Officer demanded money for status not updating after I visited five times", "SERVICE_DELAY")
    assert "REPORTED_ALLEGATION_UNVERIFIED" in tags
    assert "REPEATED_OFFICE_VISITS" in tags


def test_consent_boundary_blocks_analytics_only_consent_from_training():
    """Consent for MODULE_B_ANONYMIZED_ANALYTICS must NOT permit ML_MODEL_TRAINING."""
    db = TestingSessionLocal()
    try:
        c_analytics = ConsentRecord(
            user_id=3, purpose="MODULE_B_ANONYMIZED_ANALYTICS", granted=True
        )
        c_training = ConsentRecord(
            user_id=3, purpose="ML_MODEL_TRAINING", granted=True
        )
        db.add_all([c_analytics, c_training])
        db.flush()

        g_analytics_only = Grievance(
            user_id=3,
            service_id=1,
            subject="Delay test analytics only",
            grievance_text="My certificate is delayed for 20 days at local office.",
            generated_complaint="Letter",
            status="Submitted",
            is_anonymized_consented=True,
            consent_id=c_analytics.consent_id,
            source_classification="CONSENTED_CITIZEN_DATA",
        )
        g_draft = Grievance(
            user_id=3,
            service_id=1,
            subject="Private draft",
            grievance_text="Private draft complaint must never enter ML",
            generated_complaint="Draft",
            status="Draft",
            is_anonymized_consented=True,
            consent_id=c_training.consent_id,
            source_classification="CONSENTED_CITIZEN_DATA",
        )
        g_training_ok = Grievance(
            user_id=3,
            service_id=1,
            subject="Training eligible",
            grievance_text="My certificate is delayed for 25 days with no status on portal.",
            generated_complaint="Letter",
            status="Submitted",
            is_anonymized_consented=True,
            consent_id=c_training.consent_id,
            source_classification="CONSENTED_CITIZEN_DATA",
        )
        db.add_all([g_analytics_only, g_draft, g_training_ok])
        db.commit()

        prep_train = prepare_authorized_db_grievances(
            db, source_classification="CONSENTED_CITIZEN_DATA", for_model_training=True
        )
        eligible_ids = {r["grievance_id"] for r in prep_train["eligible_records"]}
        assert g_training_ok.grievance_id in eligible_ids
        assert g_analytics_only.grievance_id not in eligible_ids
        assert g_draft.grievance_id not in eligible_ids
    finally:
        db.close()


def test_supervised_training_benchmark_sha256_integrity_and_rollback():
    db = TestingSessionLocal()
    try:
        res1 = train_complaint_classifier(
            db, preferred_algorithm="TFIDF_LOGISTIC_REGRESSION", activate=True
        )
        res2 = train_complaint_classifier(
            db, preferred_algorithm="TFIDF_CALIBRATED_LINEAR_SVC", activate=True
        )
        assert res1["model_id"] != res2["model_id"]
        assert res2["evaluation"]["test_metrics"]["accuracy"] >= 0.75
        assert res2["evaluation"]["test_metrics"]["macro_f1"] >= 0.70

        m1 = db.query(MLModelRegistry).filter(MLModelRegistry.model_id == res1["model_id"]).first()
        m2 = db.query(MLModelRegistry).filter(MLModelRegistry.model_id == res2["model_id"]).first()
        assert m2.is_active is True
        assert m1.is_active is False

        # Rollback back to v1 cleanly
        rolled = rollback_ml_model(db, m1.model_id, actor_id=1)
        assert rolled.is_active is True

        # Tamper-check SHA-256 artifact integrity guard
        tamper_path = ARTIFACT_DIR / m2.artifact_path
        orig_bytes = tamper_path.read_bytes()
        try:
            tamper_path.write_bytes(orig_bytes + b"tampered")
            with pytest.raises(ValueError, match="integrity mismatch"):
                load_verified_model_bundle(m2)
        finally:
            tamper_path.write_bytes(orig_bytes)
    finally:
        db.close()


def test_classification_confidence_review_and_rti_fallback():
    db = TestingSessionLocal()
    try:
        clf_out = classify_grievances(
            db,
            source_classification="SYNTHETIC_DEMONSTRATION",
            confidence_threshold=0.98,  # force many into NEEDS_REVIEW cleanly
            actor_id=2,
        )
        assert clf_out["classified_count"] == 202
        assert clf_out["needs_review_count"] >= 1

        first_id = clf_out["items"][0]["classification_id"]
        updated = review_complaint_classification(
            db,
            classification_id=first_id,
            corrected_category="COMMUNICATION_GAP",
            reviewer_id=2,
            review_notes="Human QA check",
        )
        assert updated.human_corrected_category == "COMMUNICATION_GAP"
        assert updated.review_status in {"HUMAN_VERIFIED", "HUMAN_CORRECTED"}

        # RTI fallback works cleanly before ML model trained -> RULE_BASED_PHASE5
        db.query(MLModelRegistry).filter(MLModelRegistry.model_purpose == "RTI_CLASSIFICATION").delete()
        db.commit()
        fb = classify_rti_text(db, rti_text="Provide total overdue delay days for Khata file at Tahsildar office")
        assert fb["classification_source"] == "RULE_BASED_PHASE5"
        assert fb["is_transparency_related"] is True

        # After training RTI model -> ML_PHASE6
        rti_tr = train_rti_classifier(db, activate=True)
        assert rti_tr["evaluation"]["baseline_comparison_vs_phase5_rules"]["ml_transparency_binary_accuracy"] >= 0.85
        ml_rti = classify_rti_text(db, rti_text="Provide annual building upkeep budget booklet and staff telephone directory")
        assert ml_rti["classification_source"] == "ML_PHASE6"
        assert ml_rti["rti_category"] == "GENERAL_INFO"
        assert ml_rti["is_transparency_related"] is False
    finally:
        db.close()


def test_clustering_dbscan_similarity_without_auto_delete_and_emerging_issues():
    db = TestingSessionLocal()
    try:
        km = run_semantic_clustering(db, source_classification="SYNTHETIC_DEMONSTRATION", algorithm="KMEANS", actor_id=2)
        assert km["cluster_count"] >= 2
        assert "approximate" in km["pca_disclaimer"].lower()
        assert km["algorithm_comparison"]["DBSCAN"]["min_samples"] == 3

        g_count_before = db.query(Grievance).count()
        sim = find_similar_complaints(
            db,
            query_text="No official response after multiple reminders regarding Income Certificate delay",
            source_classification="SYNTHETIC_DEMONSTRATION",
            recurring_threshold=0.4,
            near_duplicate_threshold=0.92,
        )
        assert sim["records_searched"] == 202
        assert len(sim["matches"]) >= 1
        assert db.query(Grievance).count() == g_count_before  # NEVER auto-deletes grievances

        em = detect_emerging_patterns(db, source_classification="SYNTHETIC_DEMONSTRATION")
        assert em["analysis_mode"] == "2_PERIOD_COMPARISON_DELTA"
        assert len(em["emerging_themes"]) >= 1
    finally:
        db.close()


def test_anomaly_detection_mad_zero_guard_invalid_data_and_idempotency():
    # Direct zero-MAD mathematical safety test
    med, mad, zs = _mad_and_modified_z(np.array([5.0, 5.0, 5.0, 5.0, 20.0]))
    assert med == 5.0
    assert mad == 0.0
    assert np.all(np.isfinite(zs))

    db = TestingSessionLocal()
    try:
        # Inject negative duration record -> must be excluded rather than breaking stats
        bad_tx = ServiceTransaction(
            application_ref_pseudo="SYN-BAD-NEG-001",
            service_id=1,
            office_id=1,
            application_date="2026-11-10",
            applicable_deadline_days=7,
            completion_date="2026-11-05",
            application_status="COMPLETED",
            processing_duration_days=-5,
            sla_breached=False,
            source_classification="SYNTHETIC_DEMONSTRATION",
        )
        db.add(bad_tx)
        db.commit()

        r1 = run_administrative_anomaly_detection(
            db, source_classification="SYNTHETIC_DEMONSTRATION", actor_id=2, force_rerun=True
        )
        assert r1["summary"]["excluded_invalid_records"] >= 1
        assert r1["idempotent_cache_hit"] is False

        # Second identical call hits idempotent execution cache cleanly
        r2 = run_administrative_anomaly_detection(
            db, source_classification="SYNTHETIC_DEMONSTRATION", actor_id=2, force_rerun=False
        )
        assert r2["idempotent_cache_hit"] is True
        assert r2["run_uuid"] == r1["run_uuid"]

        # Clean up injected invalid record
        db.delete(bad_tx)
        db.commit()
    finally:
        db.close()


def test_consent_withdrawal_impact_detection():
    db = TestingSessionLocal()
    try:
        m = MLModelRegistry(
            model_code="test_consented_model_impact",
            model_purpose="COMPLAINT_CLASSIFICATION",
            algorithm="TFIDF_LOGISTIC_REGRESSION",
            model_version="v6.impact.1",
            training_dataset_version="db_consented",
            source_classification="CONSENTED_CITIZEN_DATA",
            is_active=False,
        )
        db.add(m)
        db.flush()
        c = ConsentRecord(user_id=3, purpose="ML_MODEL_TRAINING", granted=False)
        db.add(c)
        db.commit()
        impact = check_consent_impact_on_models(db)
        assert impact["retraining_required"] is True
        assert len(impact["affected_models"]) >= 1
    finally:
        db.close()


def test_ml_api_rbac_and_zero_sql_or_accusation_leak():
    citizen_tok = _login("p6citizen@gmail.com", "CitizenP6#Sec1")
    officer_tok = _login("p6officer@sakala.gov.in", "OfficerP6#Sec1")
    admin_tok = _login("p6admin@janadrishti.in", "AdminP6#Secure1")

    # Citizen receives 403 across Admin and Oversight ML endpoints
    for method, url in [
        ("GET", "/api/ml/datasets/quality"),
        ("GET", "/api/ml/models"),
        ("GET", "/api/ml/classifications"),
        ("GET", "/api/ml/anomalies"),
        ("POST", "/api/ml/train/complaints"),
    ]:
        r = client.request(method, url, headers={"Authorization": f"Bearer {citizen_tok}"})
        assert r.status_code == 403

    # Oversight cannot call Admin train endpoint -> 403
    r_train_forbidden = client.post(
        "/api/ml/train/complaints",
        json={"source_classification": "SYNTHETIC_DEMONSTRATION"},
        headers={"Authorization": f"Bearer {officer_tok}"},
    )
    assert r_train_forbidden.status_code == 403

    # Admin can inspect dataset quality & models
    r_qual = client.get("/api/ml/datasets/quality", headers={"Authorization": f"Bearer {admin_tok}"})
    assert r_qual.status_code == 200
    assert "taxonomy" in r_qual.json()

    # Oversight can inspect classifications, anomalies, Diagnostic ml_insights & Governance Assistant with zero SQL leak
    r_diag = client.get("/api/analytics/diagnostic?period=2026-Q4", headers={"Authorization": f"Bearer {officer_tok}"})
    assert r_diag.status_code == 200
    assert "ml_insights" in r_diag.json()

    r_asst = client.post(
        "/api/oversight/assistant/query",
        json={"query": "Show unusual processing duration anomalies and clusters"},
        headers={"Authorization": f"Bearer {officer_tok}"},
    )
    assert r_asst.status_code == 200
    body_txt = r_asst.text.lower()
    assert "select " not in body_txt
    assert "from grievances" not in body_txt
    assert "corrupt" not in body_txt
