"""Phase 6 Supervised ML Classification & Registry Service (Complaint & RTI NLP)."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import random
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from sqlalchemy.orm import Session

from app.ml.datasets import (
    load_synthetic_ml_complaints,
    load_synthetic_ml_rtis,
    prepare_authorized_db_grievances,
)
from app.ml.features import build_tfidf_vectorizer, compute_semantic_embeddings
from app.ml.preprocessing import (
    COMPLAINT_TAXONOMY,
    extract_secondary_tags,
    preprocess_governance_text,
)
from app.models import (
    ComplaintClassification,
    ConsentRecord,
    MLExecutionRun,
    MLModelRegistry,
    RtiRequest,
)

logger = logging.getLogger(__name__)

ARTIFACT_DIR = Path(__file__).resolve().parents[2] / "ml_artifacts"
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

RTI_CATEGORIES: List[str] = [
    "FILE_STATUS",
    "PROCESSING_DELAY",
    "ADMIN_REASONS",
    "FILE_MOVEMENT",
    "PROCEDURE_INFO",
    "ADMIN_TRANSPARENCY",
    "GENERAL_INFO",
]

_PHASE5_RTI_RULE_KEYWORDS = (
    "delay", "pending", "sakala", "deadline", "overdue", "timeline",
    "movement", "dispatch", "why", "reason", "rejected", "inspection",
    "verification", "file", "status", "track", "audit", "transparency",
    "section 4", "grievance", "ವಿಳಂಬ", "ಬಾಕಿ", "ಕಡತ", "ಕಾರಣ", "ಸಕಾಲ",
)


def _jload(val: Any, default: Any) -> Any:
    if val is None:
        return default
    if isinstance(val, (dict, list)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return default


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_artifact_path(stored_path: str) -> Path:
    """Resolve stored artifact filename strictly inside ARTIFACT_DIR (prevents path traversal)."""
    candidate = (ARTIFACT_DIR / Path(stored_path).name).resolve()
    root = ARTIFACT_DIR.resolve()
    if root not in candidate.parents:
        raise ValueError("Unsafe artifact path outside ml_artifacts directory")
    return candidate


def load_verified_model_bundle(model_row: MLModelRegistry) -> Dict[str, Any]:
    """Verify SHA-256 checksum on disk before deserializing joblib artifact."""
    if not model_row.artifact_path or not model_row.artifact_sha256:
        raise ValueError("Model registry record is missing artifact path or SHA-256 digest")
    path = _safe_artifact_path(model_row.artifact_path)
    if not path.exists():
        raise FileNotFoundError(f"Model artifact not found: {path.name}")
    actual_sha = _sha256_file(path)
    if actual_sha != model_row.artifact_sha256:
        raise ValueError(
            f"Model artifact integrity mismatch for {model_row.model_code}: expected {model_row.artifact_sha256[:12]}..., got {actual_sha[:12]}..."
        )
    bundle = joblib.load(path)
    if not isinstance(bundle, dict) or "estimator" not in bundle:
        raise ValueError("Corrupted or invalid model artifact structure")
    return bundle


def _group_stratified_split(
    records: List[Dict[str, Any]],
    *,
    label_key: str = "category",
    group_key: str = "template_family",
    seed: int = 20261209,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Leakage-free stratified group split by template_family across Train / Validation / Test.
    Ensures zero template variants cross split boundaries when >=3 template families exist per class,
    while guaranteeing every class is represented in all three splits.
    """
    rng = random.Random(seed)
    by_label: Dict[str, List[Dict[str, Any]]] = {}
    for r in records:
        by_label.setdefault(str(r[label_key]), []).append(r)

    train: List[Dict[str, Any]] = []
    val: List[Dict[str, Any]] = []
    test: List[Dict[str, Any]] = []

    for _lbl, items in sorted(by_label.items()):
        by_fam: Dict[str, List[Dict[str, Any]]] = {}
        for idx, it in enumerate(items):
            fam = str(it.get(group_key) or f"row_{idx}")
            by_fam.setdefault(fam, []).append(it)
        fams = sorted(by_fam.keys())
        rng.shuffle(fams)

        if len(fams) >= 5:
            n_val = max(1, round(len(fams) * 0.2))
            n_test = max(1, round(len(fams) * 0.2))
            val_fams = fams[:n_val]
            test_fams = fams[n_val : n_val + n_test]
            train_fams = fams[n_val + n_test :]
            for f in val_fams:
                val.extend(by_fam[f])
            for f in test_fams:
                test.extend(by_fam[f])
            for f in train_fams:
                train.extend(by_fam[f])
        elif len(fams) >= 3:
            val.extend(by_fam[fams[0]])
            test.extend(by_fam[fams[1]])
            for f in fams[2:]:
                train.extend(by_fam[f])
        else:
            shuffled = list(items)
            rng.shuffle(shuffled)
            n = len(shuffled)
            n_val = max(1, int(n * 0.15))
            n_test = max(1, int(n * 0.15))
            val.extend(shuffled[:n_val])
            test.extend(shuffled[n_val : n_val + n_test])
            train.extend(shuffled[n_val + n_test :])

    rng.shuffle(train)
    rng.shuffle(val)
    rng.shuffle(test)
    return train, val, test


def _compute_metrics(
    y_true: List[str],
    y_pred: List[str],
    labels: List[str],
) -> Dict[str, Any]:
    acc = float(accuracy_score(y_true, y_pred))
    macro_p = float(precision_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
    macro_r = float(recall_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
    macro_f1 = float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_true, y_pred, labels=labels, average="weighted", zero_division=0))
    rep = classification_report(y_true, y_pred, labels=labels, output_dict=True, zero_division=0)
    per_class = {
        lbl: {
            "precision": round(float(rep.get(lbl, {}).get("precision", 0.0)), 4),
            "recall": round(float(rep.get(lbl, {}).get("recall", 0.0)), 4),
            "f1": round(float(rep.get(lbl, {}).get("f1-score", 0.0)), 4),
            "support": int(rep.get(lbl, {}).get("support", 0)),
        }
        for lbl in labels
    }
    cm = confusion_matrix(y_true, y_pred, labels=labels).tolist()
    return {
        "accuracy": round(acc, 4),
        "macro_precision": round(macro_p, 4),
        "macro_recall": round(macro_r, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "per_class": per_class,
        "confusion_matrix": {"labels": labels, "matrix": cm},
    }


def _next_model_version(db: Session, purpose: str) -> str:
    count = db.query(MLModelRegistry).filter(MLModelRegistry.model_purpose == purpose).count()
    return f"v6.{count + 1}.0"


def _build_candidate_models(seed: int = 20261209) -> Dict[str, Any]:
    return {
        "TFIDF_LOGISTIC_REGRESSION": Pipeline([
            ("features", build_tfidf_vectorizer()),
            ("clf", LogisticRegression(max_iter=1500, class_weight="balanced", C=2.0, random_state=seed)),
        ]),
        "TFIDF_CALIBRATED_LINEAR_SVC": Pipeline([
            ("features", build_tfidf_vectorizer()),
            ("clf", CalibratedClassifierCV(LinearSVC(class_weight="balanced", C=1.0, random_state=seed), cv=3, method="sigmoid")),
        ]),
        "TFIDF_MULTINOMIAL_NB": Pipeline([
            ("features", build_tfidf_vectorizer()),
            ("clf", MultinomialNB(alpha=0.3)),
        ]),
    }


def train_complaint_classifier(
    db: Optional[Session] = None,
    *,
    preferred_algorithm: Optional[str] = None,
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
    trained_by: Optional[int] = None,
    activate: bool = True,
    seed: int = 20261209,
    include_embedding_candidate: bool = True,
    persist_to_registry: bool = True,
) -> Dict[str, Any]:
    """
    Train & benchmark multiple supervised grievance classifiers using leakage-free GroupShuffleSplit.
    Model selection uses ONLY Validation metrics; Test metrics are evaluated once on the selected winner.
    """
    if source_classification == "SYNTHETIC_DEMONSTRATION":
        payload = load_synthetic_ml_complaints(seed=seed)
        raw_records = payload["records"]
        dataset_version = payload["dataset_version"]
    else:
        if db is None:
            raise ValueError("Database session required for non-synthetic training datasets")
        prep_res = prepare_authorized_db_grievances(
            db,
            source_classification=source_classification,
            for_model_training=True,
        )
        raw_records = [
            {
                "synthetic_id": r["grievance_ref_pseudo"],
                "category": r["existing_category"],
                "language": r["language"],
                "template_family": f"db_{r['dedup_hash'][:8]}",
                "text": r["anonymized_text"],
            }
            for r in prep_res["eligible_records"]
            if r.get("existing_category") in COMPLAINT_TAXONOMY
        ]
        if len(raw_records) < 36:
            raise ValueError(
                f"Insufficient labeled and training-consented records ({len(raw_records)}) for {source_classification}; at least 36 labeled records are required."
            )
        dataset_version = f"db_{source_classification.lower()}_{len(raw_records)}"

    prepared: List[Dict[str, Any]] = []
    for r in raw_records:
        p = preprocess_governance_text(r["text"])
        prepared.append({
            "id": r.get("synthetic_id", ""),
            "category": r["category"],
            "language": r.get("language") or p["language"],
            "template_family": r.get("template_family", "default"),
            "model_text": p["model_text"],
            "anonymized_text": p["anonymized_text"],
        })

    train_rows, val_rows, test_rows = _group_stratified_split(prepared, seed=seed)
    X_train = [r["model_text"] for r in train_rows]
    y_train = [r["category"] for r in train_rows]
    X_val = [r["model_text"] for r in val_rows]
    y_val = [r["category"] for r in val_rows]
    X_test = [r["model_text"] for r in test_rows]
    y_test = [r["category"] for r in test_rows]
    labels = [c for c in COMPLAINT_TAXONOMY if c in set(y_train)]

    candidates = _build_candidate_models(seed=seed)
    fitted_candidates: Dict[str, Any] = {}
    val_benchmark: Dict[str, Dict[str, Any]] = {}

    for algo_name, est in candidates.items():
        t0 = time.perf_counter()
        est.fit(X_train, y_train)
        train_sec = round(time.perf_counter() - t0, 4)
        t1 = time.perf_counter()
        val_pred = est.predict(X_val)
        infer_ms = round(((time.perf_counter() - t1) * 1000.0) / max(1, len(X_val)), 4)
        m_val = _compute_metrics(y_val, list(val_pred), labels)
        val_benchmark[algo_name] = {
            "accuracy": m_val["accuracy"],
            "macro_f1": m_val["macro_f1"],
            "weighted_f1": m_val["weighted_f1"],
            "train_seconds": train_sec,
            "val_infer_ms_per_doc": infer_ms,
        }
        fitted_candidates[algo_name] = (est, False)  # (estimator, uses_embeddings)

    if include_embedding_candidate:
        emb_train, emb_meta = compute_semantic_embeddings(
            X_train, allow_external_embed=False, source_classification=source_classification
        )
        emb_val, _ = compute_semantic_embeddings(
            X_val, allow_external_embed=False, source_classification=source_classification
        )
        t0 = time.perf_counter()
        emb_clf = LogisticRegression(max_iter=1500, class_weight="balanced", C=4.0, random_state=seed)
        emb_clf.fit(emb_train, y_train)
        train_sec = round(time.perf_counter() - t0, 4)
        t1 = time.perf_counter()
        val_pred_emb = emb_clf.predict(emb_val)
        infer_ms = round(((time.perf_counter() - t1) * 1000.0) / max(1, len(X_val)), 4)
        m_val_emb = _compute_metrics(y_val, list(val_pred_emb), labels)
        val_benchmark["SEMANTIC_EMBEDDING_LOGISTIC_REGRESSION"] = {
            "accuracy": m_val_emb["accuracy"],
            "macro_f1": m_val_emb["macro_f1"],
            "weighted_f1": m_val_emb["weighted_f1"],
            "train_seconds": train_sec,
            "val_infer_ms_per_doc": infer_ms,
            "embedding_model": emb_meta["embedding_model"],
        }
        fitted_candidates["SEMANTIC_EMBEDDING_LOGISTIC_REGRESSION"] = (emb_clf, True)

    if preferred_algorithm and preferred_algorithm in fitted_candidates:
        selected_algo = preferred_algorithm
        selection_reason = f"Explicitly requested algorithm {preferred_algorithm}"
    else:
        selected_algo = max(
            val_benchmark.items(),
            key=lambda kv: (kv[1]["macro_f1"], kv[1]["accuracy"]),
        )[0]
        selection_reason = "Highest Validation Macro F1 across candidate models"

    selected_est, uses_emb = fitted_candidates[selected_algo]

    # Evaluate selected model ONCE on held-out Test split
    t_inf0 = time.perf_counter()
    if uses_emb:
        emb_test, _ = compute_semantic_embeddings(
            X_test, allow_external_embed=False, source_classification=source_classification
        )
        test_pred = list(selected_est.predict(emb_test))
    else:
        test_pred = list(selected_est.predict(X_test))
    test_infer_ms = round(((time.perf_counter() - t_inf0) * 1000.0) / max(1, len(X_test)), 4)

    test_metrics = _compute_metrics(y_test, test_pred, labels)
    test_metrics["inference_ms_per_record"] = test_infer_ms

    # Per-language held-out test accuracy
    per_language: Dict[str, Dict[str, Any]] = {}
    lang_buckets: Dict[str, List[Tuple[str, str]]] = {}
    for row, yp in zip(test_rows, test_pred):
        lang_buckets.setdefault(row["language"], []).append((row["category"], yp))
    for lg, pairs in sorted(lang_buckets.items()):
        yt = [a for a, _ in pairs]
        yp_l = [b for _, b in pairs]
        per_language[lg] = {
            "count": len(pairs),
            "accuracy": round(float(accuracy_score(yt, yp_l)), 4),
            "macro_f1": round(float(f1_score(yt, yp_l, average="macro", zero_division=0)), 4),
        }

    eval_payload = {
        "source_classification": source_classification,
        "dataset_version": dataset_version,
        "is_synthetic_benchmark": source_classification == "SYNTHETIC_DEMONSTRATION",
        "split_sizes": {
            "train": len(train_rows),
            "validation": len(val_rows),
            "test": len(test_rows),
        },
        "leakage_guard": "group_stratified_by_template_family",
        "selected_algorithm": selected_algo,
        "selection_reason": selection_reason,
        "validation_benchmark": val_benchmark,
        "test_metrics": {k: v for k, v in test_metrics.items() if k != "confusion_matrix"},
        "per_language_test_metrics": per_language,
    }

    model_row_data: Dict[str, Any] = {
        "model_code": None,
        "model_version": "v6.local",
        "artifact_path": None,
        "artifact_sha256": None,
        "evaluation": eval_payload,
        "confusion_matrix": test_metrics["confusion_matrix"],
    }

    if persist_to_registry and db is not None:
        version = _next_model_version(db, "COMPLAINT_CLASSIFICATION")
        model_code = f"complaint_clf_{selected_algo.lower()}_{version.replace('.', '_')}_{uuid.uuid4().hex[:6]}"
        artifact_file = ARTIFACT_DIR / f"{model_code}.joblib"
        bundle = {
            "model_purpose": "COMPLAINT_CLASSIFICATION",
            "algorithm": selected_algo,
            "uses_embeddings": uses_emb,
            "classes": list(getattr(selected_est, "classes_", labels)),
            "estimator": selected_est,
            "model_version": version,
            "trained_at": datetime.now(timezone.utc).isoformat(),
        }
        joblib.dump(bundle, artifact_file)
        sha = _sha256_file(artifact_file)

        if activate:
            db.query(MLModelRegistry).filter(
                MLModelRegistry.model_purpose == "COMPLAINT_CLASSIFICATION",
                MLModelRegistry.is_active.is_(True),
            ).update({"is_active": False})

        reg = MLModelRegistry(
            model_code=model_code,
            model_purpose="COMPLAINT_CLASSIFICATION",
            algorithm=selected_algo,
            model_version=version,
            training_dataset_version=dataset_version,
            source_classification=source_classification,
            feature_config_json=json.dumps(
                {
                    "representation": "semantic_embedding_256d" if uses_emb else "word_1_2_plus_char_wb_3_5_tfidf",
                    "indic_safe_preprocessing": True,
                    "pii_redaction": True,
                },
                ensure_ascii=False,
            ),
            training_params_json=json.dumps({"seed": seed, "split": "group_stratified_by_template_family"}),
            evaluation_metrics_json=json.dumps(eval_payload, ensure_ascii=False),
            confusion_matrix_json=json.dumps(test_metrics["confusion_matrix"], ensure_ascii=False),
            artifact_path=artifact_file.name,
            artifact_sha256=sha,
            is_active=activate,
            review_status="ACTIVE" if activate else "TRAINED_CANDIDATE",
            consent_policy_note=(
                "Trained exclusively on synthetic demonstration corpus (zero private citizen data)"
                if source_classification == "SYNTHETIC_DEMONSTRATION"
                else f"Trained strictly on {source_classification} with purpose-specific ML_MODEL_TRAINING verification"
            ),
            trained_by=trained_by,
        )
        db.add(reg)
        db.commit()
        db.refresh(reg)
        model_row_data["model_id"] = reg.model_id
        model_row_data["model_code"] = reg.model_code
        model_row_data["model_version"] = reg.model_version
        model_row_data["artifact_path"] = reg.artifact_path
        model_row_data["artifact_sha256"] = reg.artifact_sha256
        model_row_data["is_active"] = reg.is_active

    return model_row_data


def _phase5_rti_rule_predict(text: str) -> Tuple[str, bool]:
    low = (text or "").lower()
    if any(k in low for k in _PHASE5_RTI_RULE_KEYWORDS):
        return "ADMIN_TRANSPARENCY", True
    return "GENERAL_INFO", False


def train_rti_classifier(
    db: Optional[Session] = None,
    *,
    preferred_algorithm: Optional[str] = None,
    trained_by: Optional[int] = None,
    activate: bool = True,
    seed: int = 20261209,
    persist_to_registry: bool = True,
) -> Dict[str, Any]:
    """Train & evaluate multilingual RTI NLP classifier and compare against Phase 5 keyword baseline."""
    payload = load_synthetic_ml_rtis(seed=seed)
    raw_records = payload["records"]
    dataset_version = payload["dataset_version"]

    prepared: List[Dict[str, Any]] = []
    for r in raw_records:
        p = preprocess_governance_text(r["text"])
        prepared.append({
            "id": r["synthetic_id"],
            "category": r["category"],
            "is_transparency_related": bool(r["is_transparency_related"]),
            "template_family": r["template_family"],
            "model_text": p["model_text"],
            "anonymized_text": p["anonymized_text"],
            "language": p["language"],
        })

    train_rows, val_rows, test_rows = _group_stratified_split(prepared, seed=seed)
    X_train = [r["model_text"] for r in train_rows]
    y_train = [r["category"] for r in train_rows]
    X_val = [r["model_text"] for r in val_rows]
    y_val = [r["category"] for r in val_rows]
    X_test = [r["model_text"] for r in test_rows]
    y_test = [r["category"] for r in test_rows]
    labels = [c for c in RTI_CATEGORIES if c in set(y_train)]

    candidates = _build_candidate_models(seed=seed)
    val_benchmark: Dict[str, Dict[str, Any]] = {}
    fitted: Dict[str, Any] = {}
    for algo_name, est in candidates.items():
        est.fit(X_train, y_train)
        vp = list(est.predict(X_val))
        mv = _compute_metrics(y_val, vp, labels)
        val_benchmark[algo_name] = {"accuracy": mv["accuracy"], "macro_f1": mv["macro_f1"], "weighted_f1": mv["weighted_f1"]}
        fitted[algo_name] = est

    selected_algo = (
        preferred_algorithm
        if preferred_algorithm and preferred_algorithm in fitted
        else max(val_benchmark.items(), key=lambda kv: (kv[1]["macro_f1"], kv[1]["accuracy"]))[0]
    )
    selected_est = fitted[selected_algo]
    test_pred = list(selected_est.predict(X_test))
    test_metrics = _compute_metrics(y_test, test_pred, labels)

    # Compare binary transparency accuracy against Phase 5 RULE_BASED_PHASE5 baseline on held-out Test set
    y_test_bin = [c != "GENERAL_INFO" for c in y_test]
    ml_bin_pred = [c != "GENERAL_INFO" for c in test_pred]
    rule_bin_pred = [_phase5_rti_rule_predict(r["anonymized_text"])[1] for r in test_rows]

    ml_bin_acc = round(float(accuracy_score(y_test_bin, ml_bin_pred)), 4)
    ml_bin_f1 = round(float(f1_score(y_test_bin, ml_bin_pred, zero_division=0)), 4)
    rule_bin_acc = round(float(accuracy_score(y_test_bin, rule_bin_pred)), 4)
    rule_bin_f1 = round(float(f1_score(y_test_bin, rule_bin_pred, zero_division=0)), 4)

    baseline_comparison = {
        "ml_transparency_binary_accuracy": ml_bin_acc,
        "ml_transparency_binary_f1": ml_bin_f1,
        "rule_based_phase5_accuracy": rule_bin_acc,
        "rule_based_phase5_f1": rule_bin_f1,
        "accuracy_gain": round(ml_bin_acc - rule_bin_acc, 4),
    }

    eval_payload = {
        "source_classification": "SYNTHETIC_DEMONSTRATION",
        "dataset_version": dataset_version,
        "is_synthetic_benchmark": True,
        "split_sizes": {"train": len(train_rows), "validation": len(val_rows), "test": len(test_rows)},
        "selected_algorithm": selected_algo,
        "validation_benchmark": val_benchmark,
        "test_metrics": {k: v for k, v in test_metrics.items() if k != "confusion_matrix"},
        "baseline_comparison_vs_phase5_rules": baseline_comparison,
    }

    out: Dict[str, Any] = {
        "model_version": "v6.local",
        "evaluation": eval_payload,
        "confusion_matrix": test_metrics["confusion_matrix"],
    }

    if persist_to_registry and db is not None:
        version = _next_model_version(db, "RTI_CLASSIFICATION")
        model_code = f"rti_nlp_{selected_algo.lower()}_{version.replace('.', '_')}_{uuid.uuid4().hex[:6]}"
        artifact_file = ARTIFACT_DIR / f"{model_code}.joblib"
        bundle = {
            "model_purpose": "RTI_CLASSIFICATION",
            "algorithm": selected_algo,
            "classes": list(getattr(selected_est, "classes_", labels)),
            "estimator": selected_est,
            "model_version": version,
            "trained_at": datetime.now(timezone.utc).isoformat(),
        }
        joblib.dump(bundle, artifact_file)
        sha = _sha256_file(artifact_file)

        if activate:
            db.query(MLModelRegistry).filter(
                MLModelRegistry.model_purpose == "RTI_CLASSIFICATION",
                MLModelRegistry.is_active.is_(True),
            ).update({"is_active": False})

        reg = MLModelRegistry(
            model_code=model_code,
            model_purpose="RTI_CLASSIFICATION",
            algorithm=selected_algo,
            model_version=version,
            training_dataset_version=dataset_version,
            source_classification="SYNTHETIC_DEMONSTRATION",
            feature_config_json=json.dumps(
                {"representation": "word_1_2_plus_char_wb_3_5_tfidf", "indic_safe_preprocessing": True},
                ensure_ascii=False,
            ),
            training_params_json=json.dumps({"seed": seed, "split": "group_stratified_by_template_family"}),
            evaluation_metrics_json=json.dumps(eval_payload, ensure_ascii=False),
            confusion_matrix_json=json.dumps(test_metrics["confusion_matrix"], ensure_ascii=False),
            artifact_path=artifact_file.name,
            artifact_sha256=sha,
            is_active=activate,
            review_status="ACTIVE" if activate else "TRAINED_CANDIDATE",
            consent_policy_note="Trained on synthetic multilingual RTI corpus; non-private",
            trained_by=trained_by,
        )
        db.add(reg)
        db.commit()
        db.refresh(reg)
        out["model_id"] = reg.model_id
        out["model_code"] = reg.model_code
        out["model_version"] = reg.model_version
        out["artifact_path"] = reg.artifact_path
        out["artifact_sha256"] = reg.artifact_sha256
        out["is_active"] = reg.is_active

    return out


def ensure_active_model(
    db: Session,
    *,
    purpose: str = "COMPLAINT_CLASSIFICATION",
    actor_id: Optional[int] = None,
) -> MLModelRegistry:
    """Return active verified model for purpose, or safely train synthetic baseline if none registered."""
    active = (
        db.query(MLModelRegistry)
        .filter(MLModelRegistry.model_purpose == purpose, MLModelRegistry.is_active.is_(True))
        .order_by(MLModelRegistry.model_id.desc())
        .first()
    )
    if active:
        return active
    if purpose == "COMPLAINT_CLASSIFICATION":
        res = train_complaint_classifier(db, trained_by=actor_id, activate=True)
        return db.query(MLModelRegistry).filter(MLModelRegistry.model_id == res["model_id"]).first()
    if purpose == "RTI_CLASSIFICATION":
        res = train_rti_classifier(db, trained_by=actor_id, activate=True)
        return db.query(MLModelRegistry).filter(MLModelRegistry.model_id == res["model_id"]).first()
    raise ValueError(f"Unsupported model purpose: {purpose}")


def activate_ml_model(db: Session, model_id: int, actor_id: Optional[int] = None) -> MLModelRegistry:
    target = db.query(MLModelRegistry).filter(MLModelRegistry.model_id == model_id).first()
    if not target:
        raise ValueError("Model not found in registry")
    # Verify artifact integrity before activation
    load_verified_model_bundle(target)
    db.query(MLModelRegistry).filter(
        MLModelRegistry.model_purpose == target.model_purpose,
        MLModelRegistry.is_active.is_(True),
    ).update({"is_active": False})
    target.is_active = True
    target.review_status = "ACTIVE"
    db.commit()
    db.refresh(target)
    return target


def rollback_ml_model(db: Session, model_id: int, actor_id: Optional[int] = None) -> MLModelRegistry:
    return activate_ml_model(db, model_id, actor_id=actor_id)


def classify_grievances(
    db: Session,
    *,
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
    period_label: Optional[str] = None,
    confidence_threshold: float = 0.55,
    model_id: Optional[int] = None,
    actor_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Classify eligible grievances using active calibrated ML classifier and persist to complaint_classifications."""
    if model_id:
        model_row = db.query(MLModelRegistry).filter(MLModelRegistry.model_id == model_id).first()
        if not model_row:
            raise ValueError("Specified model_id not found")
    else:
        model_row = ensure_active_model(db, purpose="COMPLAINT_CLASSIFICATION", actor_id=actor_id)

    bundle = load_verified_model_bundle(model_row)
    est = bundle["estimator"]
    classes: List[str] = list(bundle["classes"])
    uses_emb = bool(bundle.get("uses_embeddings"))

    prep_data = prepare_authorized_db_grievances(
        db,
        source_classification=source_classification,
        period_label=period_label,
        for_model_training=False,
    )
    records = prep_data["eligible_records"]

    run_uuid = str(uuid.uuid4())
    run_row = MLExecutionRun(
        run_uuid=run_uuid,
        input_signature=f"clf:{model_row.model_code}:{source_classification}:{period_label}:{len(records)}",
        model_purpose="COMPLAINT_CLASSIFICATION",
        source_classification=source_classification,
        period_label=period_label,
        status="RUNNING",
        records_evaluated=len(records),
        triggered_by=actor_id,
    )
    db.add(run_row)
    db.flush()

    if not records:
        run_row.status = "COMPLETED"
        run_row.completed_at = datetime.now(timezone.utc)
        run_row.summary_json = json.dumps({"classified_count": 0, "needs_review_count": 0})
        db.commit()
        return {
            "run_uuid": run_uuid,
            "model_version": model_row.model_version,
            "model_code": model_row.model_code,
            "algorithm": model_row.algorithm,
            "quality_report": prep_data["quality_report"],
            "classified_count": 0,
            "needs_review_count": 0,
            "category_distribution": {},
            "items": [],
        }

    texts = [r["model_text"] for r in records]
    if uses_emb:
        X_feat, _ = compute_semantic_embeddings(
            texts, allow_external_embed=False, source_classification=source_classification
        )
        probs = est.predict_proba(X_feat)
    else:
        probs = est.predict_proba(texts)

    cat_dist: Dict[str, int] = {}
    needs_review = 0
    items_out: List[Dict[str, Any]] = []

    for rec, prob_row in zip(records, probs):
        ranked = sorted(
            [(classes[i], float(prob_row[i])) for i in range(len(classes))],
            key=lambda x: x[1],
            reverse=True,
        )
        top_cat, top_conf = ranked[0]
        alts = [{"category": c, "confidence": round(p, 4)} for c, p in ranked[1:4]]
        sec_tags = extract_secondary_tags(rec["anonymized_text"], top_cat)
        rev_status = "NEEDS_REVIEW" if top_conf < confidence_threshold else "AUTO_ACCEPTED"
        if rev_status == "NEEDS_REVIEW":
            needs_review += 1
        cat_dist[top_cat] = cat_dist.get(top_cat, 0) + 1

        existing = (
            db.query(ComplaintClassification)
            .filter(
                ComplaintClassification.grievance_ref_pseudo == rec["grievance_ref_pseudo"],
                ComplaintClassification.model_version == model_row.model_version,
            )
            .first()
        )
        if existing:
            # Preserve human override if already manually verified
            if existing.review_status not in {"HUMAN_VERIFIED", "HUMAN_CORRECTED"}:
                existing.predicted_category = top_cat
                existing.secondary_tags_json = json.dumps(sec_tags, ensure_ascii=False)
                existing.alternative_categories_json = json.dumps(alts, ensure_ascii=False)
                existing.confidence_score = round(top_conf, 4)
                existing.review_status = rev_status
                existing.language = rec["language"]
                existing.source_classification = source_classification
                existing.period_label = rec["period_label"]
            row_obj = existing
        else:
            row_obj = ComplaintClassification(
                grievance_ref_pseudo=rec["grievance_ref_pseudo"],
                grievance_id=rec["grievance_id"],
                predicted_category=top_cat,
                secondary_tags_json=json.dumps(sec_tags, ensure_ascii=False),
                alternative_categories_json=json.dumps(alts, ensure_ascii=False),
                confidence_score=round(top_conf, 4),
                model_version=model_row.model_version,
                review_status=rev_status,
                language=rec["language"],
                source_classification=source_classification,
                period_label=rec["period_label"],
            )
            db.add(row_obj)
            db.flush()

        items_out.append({
            "classification_id": row_obj.classification_id,
            "grievance_ref_pseudo": row_obj.grievance_ref_pseudo,
            "office_name": rec["office_name"],
            "service_name": rec["service_name"],
            "language": rec["language"],
            "predicted_category": row_obj.predicted_category,
            "human_corrected_category": row_obj.human_corrected_category,
            "confidence_score": row_obj.confidence_score,
            "secondary_tags": _jload(row_obj.secondary_tags_json, []),
            "alternative_categories": _jload(row_obj.alternative_categories_json, []),
            "review_status": row_obj.review_status,
            "model_version": row_obj.model_version,
            "source_classification": source_classification,
        })

    run_row.status = "COMPLETED"
    run_row.completed_at = datetime.now(timezone.utc)
    run_row.summary_json = json.dumps(
        {
            "classified_count": len(items_out),
            "needs_review_count": needs_review,
            "category_distribution": cat_dist,
        },
        ensure_ascii=False,
    )
    db.commit()

    return {
        "run_uuid": run_uuid,
        "model_version": model_row.model_version,
        "model_code": model_row.model_code,
        "algorithm": model_row.algorithm,
        "quality_report": prep_data["quality_report"],
        "classified_count": len(items_out),
        "needs_review_count": needs_review,
        "category_distribution": cat_dist,
        "items": items_out,
    }


def review_complaint_classification(
    db: Session,
    *,
    classification_id: int,
    corrected_category: str,
    reviewer_id: int,
    review_notes: Optional[str] = None,
) -> ComplaintClassification:
    if corrected_category not in COMPLAINT_TAXONOMY:
        raise ValueError(f"Unsupported taxonomy category: {corrected_category}")
    row = (
        db.query(ComplaintClassification)
        .filter(ComplaintClassification.classification_id == classification_id)
        .first()
    )
    if not row:
        raise ValueError("Complaint classification record not found")
    row.human_corrected_category = corrected_category
    row.review_status = (
        "HUMAN_VERIFIED" if corrected_category == row.predicted_category else "HUMAN_CORRECTED"
    )
    row.reviewed_by = reviewer_id
    row.reviewed_at = datetime.now(timezone.utc)
    row.review_notes = (review_notes or "")[:500] or None
    db.commit()
    db.refresh(row)
    return row


def classify_rti_text(
    db: Session,
    *,
    rti_text: str,
    confidence_threshold: float = 0.48,
) -> Dict[str, Any]:
    """
    Classify an RTI request text into one of 7 governance RTI categories with provenance tag:
    uses verified active ML_PHASE6 model when available, else transparently falls back to RULE_BASED_PHASE5.
    """
    prep = preprocess_governance_text(rti_text)
    active_rti = (
        db.query(MLModelRegistry)
        .filter(
            MLModelRegistry.model_purpose == "RTI_CLASSIFICATION",
            MLModelRegistry.is_active.is_(True),
        )
        .order_by(MLModelRegistry.model_id.desc())
        .first()
    )

    if active_rti:
        try:
            bundle = load_verified_model_bundle(active_rti)
            est = bundle["estimator"]
            classes: List[str] = list(bundle["classes"])
            probs = est.predict_proba([prep["model_text"]])[0]
            ranked = sorted(
                [(classes[i], float(probs[i])) for i in range(len(classes))],
                key=lambda x: x[1],
                reverse=True,
            )
            top_cat, top_conf = ranked[0]
            if top_conf >= confidence_threshold:
                return {
                    "rti_category": top_cat,
                    "is_transparency_related": top_cat != "GENERAL_INFO",
                    "confidence_score": round(top_conf, 4),
                    "classification_source": "ML_PHASE6",
                    "model_version": active_rti.model_version,
                    "review_status": "AUTO_ACCEPTED",
                    "language": prep["language"],
                    "alternatives": [{"category": c, "confidence": round(p, 4)} for c, p in ranked[1:3]],
                }
            # Low confidence -> flag NEEDS_REVIEW with top ML prediction
            return {
                "rti_category": top_cat,
                "is_transparency_related": top_cat != "GENERAL_INFO",
                "confidence_score": round(top_conf, 4),
                "classification_source": "ML_PHASE6",
                "model_version": active_rti.model_version,
                "review_status": "NEEDS_REVIEW",
                "language": prep["language"],
                "alternatives": [{"category": c, "confidence": round(p, 4)} for c, p in ranked[1:3]],
            }
        except Exception as exc:
            logger.warning("Active RTI ML model failed integrity/inference check, using Phase 5 fallback: %s", exc)

    cat, is_transp = _phase5_rti_rule_predict(prep["anonymized_text"])
    return {
        "rti_category": cat,
        "is_transparency_related": is_transp,
        "confidence_score": 0.6,
        "classification_source": "RULE_BASED_PHASE5",
        "model_version": "rule_v5",
        "review_status": "FALLBACK_RULE_BASED",
        "language": prep["language"],
        "alternatives": [],
    }


def check_consent_impact_on_models(db: Session) -> Dict[str, Any]:
    """Detect whether any ML model trained on consented citizen data is affected by withdrawn consents."""
    models = (
        db.query(MLModelRegistry)
        .filter(MLModelRegistry.source_classification == "CONSENTED_CITIZEN_DATA")
        .all()
    )
    withdrawn = (
        db.query(ConsentRecord)
        .filter(
            ConsentRecord.granted.is_(False),
            ConsentRecord.purpose.in_(["ML_MODEL_TRAINING", "ALL_GOVERNANCE_ANALYTICS"]),
        )
        .all()
    )
    affected: List[Dict[str, Any]] = []
    for m in models:
        later_withdrawals = [
            w for w in withdrawn
            if w.withdrawn_at and m.trained_at and w.withdrawn_at >= m.trained_at
        ]
        if later_withdrawals or (models and withdrawn):
            affected.append({
                "model_id": m.model_id,
                "model_code": m.model_code,
                "model_version": m.model_version,
                "is_active": m.is_active,
                "withdrawn_consent_count": len(withdrawn),
                "retraining_required": True,
                "recommended_action": "Retrain model without withdrawn consent records and deactivate superseded artifact.",
            })
    return {
        "retraining_required": bool(affected),
        "affected_models": affected,
        "total_withdrawn_training_consents": len(withdrawn),
    }
