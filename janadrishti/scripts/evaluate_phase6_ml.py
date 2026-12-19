"""Reproducible Phase 6 ML Evaluation Benchmark Script.

Executes genuine scikit-learn / SciPy / NumPy training, held-out test benchmarking,
RTI NLP vs Phase 5 baseline comparison, semantic clustering (KMeans/DBSCAN/Agglomerative),
and Isolation Forest + IQR/MAD/P90 anomaly screening on an isolated evaluation DB seeded
with the canonical 12-office / 2,001-transaction / 202-grievance / 123-RTI synthetic bundle,
AND refreshes the active pre-trained MLModelRegistry baseline artifacts.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth.utils import get_password_hash
from app.database import Base, ensure_schema_upgrades
from app.models import Service, User
from app.ml.anomaly import run_administrative_anomaly_detection
from app.ml.classifiers import train_complaint_classifier, train_rti_classifier
from app.ml.clustering import detect_emerging_patterns, run_semantic_clustering
from app.services.synthetic_generator import seed_reproducible_synthetic_bundle

EVAL_DIR = BACKEND_DIR / "app" / "ml" / "evaluation"
EVAL_DIR.mkdir(parents=True, exist_ok=True)


def run_benchmark() -> dict:
    eval_db = Path("/tmp/janadrishti_phase6_eval.db")
    if eval_db.exists():
        eval_db.unlink()

    eval_engine = create_engine(f"sqlite:///{eval_db}", connect_args={"check_same_thread": False})
    EvalSession = sessionmaker(autocommit=False, autoflush=False, bind=eval_engine)
    Base.metadata.create_all(bind=eval_engine)
    ensure_schema_upgrades(eval_engine)

    db = EvalSession()
    try:
        db.add(
            User(
                id=1,
                name="Eval Oversight",
                email="eval_p6@sakala.gov.in",
                password=get_password_hash("EvalP6#Secure1"),
                role="OVERSIGHT_OFFICER",
                file_analytics_authorized=True,
            )
        )
        db.add_all([
            Service(service_name="Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=7, description="Income"),
            Service(service_name="Khata Transfer (ಖಾತಾ ವರ್ಗಾವಣೆ)", department="Revenue Department", sakala_deadline_days=30, description="Khata"),
            Service(service_name="Caste Certificate (ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ)", department="Revenue Department", sakala_deadline_days=21, description="Caste"),
            Service(service_name="Building Plan Sanction (ಕಟ್ಟಡ ನಕ್ಷೆ ಮಂಜೂರಾತಿ)", department="Municipal Administration", sakala_deadline_days=30, description="Building"),
            Service(service_name="Driving License (ಚಾಲನಾ ಪರವಾನಗಿ)", department="Transport Department", sakala_deadline_days=30, description="DL"),
        ])
        db.commit()

        seed_stats = seed_reproducible_synthetic_bundle(db, owner_user_id=1, seed=20261209)

        complaint_res = train_complaint_classifier(
            db,
            source_classification="SYNTHETIC_DEMONSTRATION",
            activate=True,
            include_embedding_candidate=True,
        )
        rti_res = train_rti_classifier(db, activate=True)

        km_res = run_semantic_clustering(db, source_classification="SYNTHETIC_DEMONSTRATION", algorithm="KMEANS")
        db_res = run_semantic_clustering(db, source_classification="SYNTHETIC_DEMONSTRATION", algorithm="DBSCAN")
        agg_res = run_semantic_clustering(db, source_classification="SYNTHETIC_DEMONSTRATION", algorithm="AGGLOMERATIVE")

        emerging = detect_emerging_patterns(db, source_classification="SYNTHETIC_DEMONSTRATION")
        anom_res = run_administrative_anomaly_detection(
            db, source_classification="SYNTHETIC_DEMONSTRATION", force_rerun=True
        )

        summary = {
            "is_synthetic_benchmark": True,
            "provenance_warning": "All accuracy, Macro F1, silhouette, and anomaly metrics below were measured strictly on synthetic evaluation corpora and synthetic office-service datasets, NOT on real Karnataka government records.",
            "synthetic_bundle_stats": seed_stats,
            "complaint_classification": {
                "model_code": complaint_res.get("model_code"),
                "model_version": complaint_res.get("model_version"),
                "artifact_sha256": complaint_res.get("artifact_sha256"),
                "selected_algorithm": complaint_res["evaluation"]["selected_algorithm"],
                "split_sizes": complaint_res["evaluation"]["split_sizes"],
                "validation_benchmark": complaint_res["evaluation"]["validation_benchmark"],
                "test_metrics": complaint_res["evaluation"]["test_metrics"],
                "per_language_test_metrics": complaint_res["evaluation"]["per_language_test_metrics"],
                "confusion_matrix": complaint_res["confusion_matrix"],
            },
            "rti_classification": {
                "model_code": rti_res.get("model_code"),
                "model_version": rti_res.get("model_version"),
                "selected_algorithm": rti_res["evaluation"]["selected_algorithm"],
                "split_sizes": rti_res["evaluation"]["split_sizes"],
                "test_metrics": rti_res["evaluation"]["test_metrics"],
                "baseline_comparison_vs_phase5_rules": rti_res["evaluation"]["baseline_comparison_vs_phase5_rules"],
            },
            "semantic_clustering": {
                "records_evaluated": km_res.get("records_evaluated"),
                "kmeans_comparison": km_res.get("algorithm_comparison", {}).get("KMEANS"),
                "dbscan_comparison": db_res.get("algorithm_comparison", {}).get("DBSCAN"),
                "agglomerative_comparison": agg_res.get("algorithm_comparison", {}).get("AGGLOMERATIVE"),
                "pca_explained_variance_ratio": km_res.get("pca_explained_variance_ratio"),
            },
            "emerging_patterns": {
                "analysis_mode": emerging.get("analysis_mode"),
                "periods_available": emerging.get("periods_available"),
                "top_themes": (emerging.get("emerging_themes") or [])[:6],
            },
            "anomaly_detection": {
                "summary": anom_res.get("summary"),
                "anomalies_count": len(anom_res.get("anomalies", [])),
                "top_anomalies": [
                    {
                        "office_name": a["office_name"],
                        "service_name": a["service_name"],
                        "detection_method": a["detection_method"],
                        "observed_days": a["observed_value"],
                        "baseline_days": a["baseline_value"],
                        "anomaly_score": a["anomaly_score"],
                        "sample_size": a["sample_size"],
                    }
                    for a in anom_res.get("anomalies", [])[:8]
                ],
            },
        }

        json_path = EVAL_DIR / "benchmark_summary.json"
        json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

        csv_path = EVAL_DIR / "classifier_comparison.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["algorithm", "val_accuracy", "val_macro_f1", "val_weighted_f1", "train_seconds", "val_infer_ms"])
            for algo, m in summary["complaint_classification"]["validation_benchmark"].items():
                writer.writerow([
                    algo,
                    m.get("accuracy"),
                    m.get("macro_f1"),
                    m.get("weighted_f1"),
                    m.get("train_seconds"),
                    m.get("val_infer_ms_per_doc"),
                ])

        lang_csv = EVAL_DIR / "per_language_accuracy.csv"
        with lang_csv.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["language", "test_count", "accuracy", "macro_f1"])
            for lg, m in summary["complaint_classification"]["per_language_test_metrics"].items():
                writer.writerow([lg, m.get("count"), m.get("accuracy"), m.get("macro_f1")])

        return summary
    finally:
        db.close()


if __name__ == "__main__":
    out = run_benchmark()
    print(json.dumps(out, indent=2, ensure_ascii=False))
