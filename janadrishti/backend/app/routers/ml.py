"""Phase 6 Machine Learning, NLP, Semantic Clustering & Administrative Anomaly Detection API."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.utils import (
    get_admin_or_oversight_user,
    get_admin_user,
    get_oversight_user,
)
from app.database import get_db
from app.ml.anomaly import _serialize_anomaly, run_administrative_anomaly_detection
from app.ml.classifiers import (
    activate_ml_model,
    check_consent_impact_on_models,
    classify_grievances,
    classify_rti_text,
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
from app.ml.datasets import load_synthetic_ml_complaints, load_synthetic_ml_rtis, prepare_authorized_db_grievances
from app.ml.preprocessing import COMPLAINT_TAXONOMY
from app.models import (
    AdministrativeAnomaly,
    AuditLog,
    ComplaintClassification,
    ComplaintCluster,
    MLExecutionRun,
    MLModelRegistry,
    User,
)

router = APIRouter(prefix="/ml", tags=["Phase 6 Machine Learning & Intelligence"])

BENCHMARK_SUMMARY_PATH = (
    Path(__file__).resolve().parents[1] / "ml" / "evaluation" / "benchmark_summary.json"
)


class TrainClassifierRequest(BaseModel):
    preferred_algorithm: Optional[str] = None
    source_classification: str = Field(default="SYNTHETIC_DEMONSTRATION")
    activate: bool = True
    include_embedding_candidate: bool = True


class TrainRtiRequest(BaseModel):
    preferred_algorithm: Optional[str] = None
    activate: bool = True


class ClassifyComplaintsRequest(BaseModel):
    source_classification: str = Field(default="SYNTHETIC_DEMONSTRATION")
    period_label: Optional[str] = None
    confidence_threshold: float = Field(default=0.55, ge=0.1, le=0.99)
    model_id: Optional[int] = None


class ClassificationReviewRequest(BaseModel):
    corrected_category: str
    review_notes: Optional[str] = None


class RtiClassifyRequest(BaseModel):
    rti_text: str = Field(..., min_length=4, max_length=4000)
    confidence_threshold: float = Field(default=0.48, ge=0.1, le=0.99)


class ClusteringRunRequest(BaseModel):
    source_classification: str = Field(default="SYNTHETIC_DEMONSTRATION")
    period_label: Optional[str] = None
    algorithm: Optional[str] = None  # KMEANS | DBSCAN | AGGLOMERATIVE | None (auto best)
    allow_external_embed: bool = False
    use_gemini_summary: bool = False


class SimilaritySearchRequest(BaseModel):
    query_text: str = Field(..., min_length=4, max_length=3000)
    source_classification: str = Field(default="SYNTHETIC_DEMONSTRATION")
    recurring_threshold: float = Field(default=0.72, ge=0.1, le=0.99)
    near_duplicate_threshold: float = Field(default=0.92, ge=0.5, le=0.999)
    top_k: int = Field(default=8, ge=1, le=30)


class AnomalyRunRequest(BaseModel):
    source_classification: str = Field(default="SYNTHETIC_DEMONSTRATION")
    period_label: Optional[str] = None
    use_gemini_explanation: bool = False
    force_rerun: bool = False


class AnomalyReviewRequest(BaseModel):
    review_status: str = Field(..., pattern="^(ACKNOWLEDGED|UNDER_VERIFICATION|DISMISSED_FALSE_POSITIVE|RESOLVED|REQUIRES_ADMINISTRATIVE_REVIEW)$")


def _jload(val: Any, default: Any) -> Any:
    if val is None:
        return default
    if isinstance(val, (dict, list)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return default


def _serialize_model(m: MLModelRegistry) -> Dict[str, Any]:
    return {
        "model_id": m.model_id,
        "model_code": m.model_code,
        "model_purpose": m.model_purpose,
        "algorithm": m.algorithm,
        "model_version": m.model_version,
        "training_dataset_version": m.training_dataset_version,
        "source_classification": m.source_classification,
        "feature_config": _jload(m.feature_config_json, {}),
        "training_params": _jload(m.training_params_json, {}),
        "evaluation_metrics": _jload(m.evaluation_metrics_json, {}),
        "confusion_matrix": _jload(m.confusion_matrix_json, {}),
        "is_active": bool(m.is_active),
        "review_status": m.review_status,
        "consent_policy_note": m.consent_policy_note,
        "trained_at": m.trained_at.isoformat() if m.trained_at else None,
    }


@router.get("/datasets/quality")
def get_ml_dataset_quality(
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    for_model_training: bool = Query(True),
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Admin-only dataset quality, provenance, and ML training consent boundary report."""
    syn_comp = load_synthetic_ml_complaints()
    syn_rti = load_synthetic_ml_rtis()
    db_prep = prepare_authorized_db_grievances(
        db,
        source_classification=source_classification,
        for_model_training=for_model_training,
    )
    consent_impact = check_consent_impact_on_models(db)
    return {
        "requested_scope": source_classification,
        "for_model_training": for_model_training,
        "db_dataset_quality": db_prep["quality_report"],
        "synthetic_corpora": {
            "complaints_version": syn_comp["dataset_version"],
            "complaints_count": len(syn_comp["records"]),
            "rti_version": syn_rti["dataset_version"],
            "rti_count": len(syn_rti["records"]),
            "source_classification": "SYNTHETIC_DEMONSTRATION",
        },
        "consent_impact": consent_impact,
        "taxonomy": COMPLAINT_TAXONOMY,
    }


@router.get("/models")
def list_registered_models(
    purpose: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_admin_or_oversight_user),
):
    """List registered ML models across versions (Admin & Oversight read-only visibility)."""
    q = db.query(MLModelRegistry)
    if purpose:
        q = q.filter(MLModelRegistry.model_purpose == purpose)
    rows = q.order_by(MLModelRegistry.model_id.desc()).all()
    return {
        "total": len(rows),
        "models": [_serialize_model(m) for m in rows],
    }


@router.post("/train/complaints")
def train_complaint_model_endpoint(
    payload: TrainClassifierRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Admin-only supervised complaint classification training with leakage-free GroupShuffleSplit."""
    try:
        res = train_complaint_classifier(
            db,
            preferred_algorithm=payload.preferred_algorithm,
            source_classification=payload.source_classification,
            trained_by=admin.id,
            activate=payload.activate,
            include_embedding_candidate=payload.include_embedding_candidate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    db.add(AuditLog(user_id=admin.id, action=f"ML_TRAIN_COMPLAINT_MODEL:{res.get('model_code')}"))
    db.commit()
    return res


@router.post("/train/rti")
def train_rti_model_endpoint(
    payload: TrainRtiRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    """Admin-only RTI NLP classifier training with Phase 5 rule-baseline comparison."""
    res = train_rti_classifier(
        db,
        preferred_algorithm=payload.preferred_algorithm,
        trained_by=admin.id,
        activate=payload.activate,
    )
    db.add(AuditLog(user_id=admin.id, action=f"ML_TRAIN_RTI_MODEL:{res.get('model_code')}"))
    db.commit()
    return res


@router.post("/models/{model_id}/activate")
def activate_model_endpoint(
    model_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    try:
        m = activate_ml_model(db, model_id, actor_id=admin.id)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.add(AuditLog(user_id=admin.id, action=f"ML_ACTIVATE_MODEL:{m.model_code}"))
    db.commit()
    return _serialize_model(m)


@router.post("/models/{model_id}/rollback")
def rollback_model_endpoint(
    model_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    try:
        m = rollback_ml_model(db, model_id, actor_id=admin.id)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.add(AuditLog(user_id=admin.id, action=f"ML_ROLLBACK_MODEL:{m.model_code}"))
    db.commit()
    return _serialize_model(m)


@router.post("/classify/complaints")
def run_complaint_classification_endpoint(
    payload: ClassifyComplaintsRequest,
    db: Session = Depends(get_db),
    officer: User = Depends(get_oversight_user),
):
    """Oversight-only batch ML classification over authorized/anonymized grievance records."""
    try:
        res = classify_grievances(
            db,
            source_classification=payload.source_classification,
            period_label=payload.period_label,
            confidence_threshold=payload.confidence_threshold,
            model_id=payload.model_id,
            actor_id=officer.id,
        )
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.add(AuditLog(user_id=officer.id, action=f"ML_CLASSIFY_COMPLAINTS:{payload.source_classification}"))
    db.commit()
    from app.governance.assessment import invalidate_cross_module_cache
    invalidate_cross_module_cache(db, reason=f"ML classification run ({payload.source_classification})", actor_id=officer.id)
    return res


@router.get("/classifications")
def list_complaint_classifications(
    source_classification: Optional[str] = Query(None),
    review_status: Optional[str] = Query(None),
    predicted_category: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    officer: User = Depends(get_oversight_user),
):
    """Oversight-only view of persisted ML grievance classifications."""
    q = db.query(ComplaintClassification)
    if source_classification:
        q = q.filter(ComplaintClassification.source_classification == source_classification)
    if review_status:
        q = q.filter(ComplaintClassification.review_status == review_status)
    if predicted_category:
        q = q.filter(ComplaintClassification.predicted_category == predicted_category)

    rows = q.order_by(ComplaintClassification.classification_id.desc()).limit(limit).all()
    cat_dist: Dict[str, int] = {}
    needs_rev = 0
    for r in rows:
        cat = r.human_corrected_category or r.predicted_category
        cat_dist[cat] = cat_dist.get(cat, 0) + 1
        if r.review_status == "NEEDS_REVIEW":
            needs_rev += 1

    return {
        "total_returned": len(rows),
        "needs_review_count": needs_rev,
        "category_distribution": cat_dist,
        "taxonomy": COMPLAINT_TAXONOMY,
        "items": [
            {
                "classification_id": r.classification_id,
                "grievance_ref_pseudo": r.grievance_ref_pseudo,
                "predicted_category": r.predicted_category,
                "human_corrected_category": r.human_corrected_category,
                "confidence_score": r.confidence_score,
                "secondary_tags": _jload(r.secondary_tags_json, []),
                "alternative_categories": _jload(r.alternative_categories_json, []),
                "model_version": r.model_version,
                "review_status": r.review_status,
                "language": r.language,
                "source_classification": r.source_classification,
                "period_label": r.period_label,
                "review_notes": r.review_notes,
                "classified_at": r.classified_at.isoformat() if r.classified_at else None,
            }
            for r in rows
        ],
    }


@router.patch("/classifications/{classification_id}/review")
def review_classification_endpoint(
    classification_id: int,
    payload: ClassificationReviewRequest,
    db: Session = Depends(get_db),
    officer: User = Depends(get_oversight_user),
):
    """Oversight human-in-the-loop review/correction of ML complaint classification."""
    try:
        row = review_complaint_classification(
            db,
            classification_id=classification_id,
            corrected_category=payload.corrected_category,
            reviewer_id=officer.id,
            review_notes=payload.review_notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.add(AuditLog(user_id=officer.id, action=f"ML_REVIEW_CLASSIFICATION:{classification_id}:{payload.corrected_category}"))
    db.commit()
    return {
        "classification_id": row.classification_id,
        "predicted_category": row.predicted_category,
        "human_corrected_category": row.human_corrected_category,
        "review_status": row.review_status,
        "review_notes": row.review_notes,
    }


@router.post("/rti/classify")
def classify_rti_endpoint(
    payload: RtiClassifyRequest,
    db: Session = Depends(get_db),
    officer: User = Depends(get_oversight_user),
):
    """Oversight RTI NLP classification with ML_PHASE6 and RULE_BASED_PHASE5 provenance."""
    return classify_rti_text(
        db,
        rti_text=payload.rti_text,
        confidence_threshold=payload.confidence_threshold,
    )


@router.post("/clustering/run")
def run_clustering_endpoint(
    payload: ClusteringRunRequest,
    db: Session = Depends(get_db),
    officer: User = Depends(get_oversight_user),
):
    """Oversight-only semantic complaint clustering (KMeans/DBSCAN/Agglomerative + PCA projection)."""
    res = run_semantic_clustering(
        db,
        source_classification=payload.source_classification,
        period_label=payload.period_label,
        algorithm=payload.algorithm,
        allow_external_embed=payload.allow_external_embed,
        use_gemini_summary=payload.use_gemini_summary,
        actor_id=officer.id,
    )
    db.add(AuditLog(user_id=officer.id, action=f"ML_SEMANTIC_CLUSTERING:{res.get('selected_algorithm', 'NONE')}"))
    db.commit()
    from app.governance.assessment import invalidate_cross_module_cache
    invalidate_cross_module_cache(db, reason=f"ML clustering run ({payload.source_classification})", actor_id=officer.id)
    return res


@router.get("/clusters")
def list_complaint_clusters(
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    period_label: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    officer: User = Depends(get_oversight_user),
):
    """Oversight-only view of persisted semantic complaint clusters with small-sample protection."""
    q = db.query(ComplaintCluster).filter(ComplaintCluster.source_classification == source_classification)
    if period_label:
        q = q.filter(ComplaintCluster.period_label == period_label)
    rows = q.order_by(ComplaintCluster.member_count.desc()).all()
    return {
        "total_clusters": len(rows),
        "clusters": [
            {
                "cluster_id": r.cluster_id,
                "cluster_code": r.cluster_code,
                "cluster_summary": r.cluster_summary,
                "member_count": r.member_count,
                "clustering_algorithm": r.clustering_algorithm,
                "model_version": r.model_version,
                "period_label": r.period_label,
                "source_classification": r.source_classification,
                "dominant_categories": _jload(r.dominant_categories_json, {}),
                "service_categories": _jload(r.service_categories_json, {}),
                "office_groups": [] if r.is_small_sample_suppressed else _jload(r.office_groups_json, []),
                "representative_themes": _jload(r.representative_themes_json, []),
                "cohesion_score": r.cohesion_score,
                "is_small_sample_suppressed": bool(r.is_small_sample_suppressed),
                "evaluation_metadata": _jload(r.evaluation_metadata_json, {}),
            }
            for r in rows
        ],
    }


@router.post("/similarity")
def similarity_search_endpoint(
    payload: SimilaritySearchRequest,
    db: Session = Depends(get_db),
    officer: User = Depends(get_oversight_user),
):
    """Oversight cosine similarity search over authorized grievances (advisory near-duplicate flag only)."""
    return find_similar_complaints(
        db,
        query_text=payload.query_text,
        source_classification=payload.source_classification,
        recurring_threshold=payload.recurring_threshold,
        near_duplicate_threshold=payload.near_duplicate_threshold,
        top_k=payload.top_k,
    )


@router.get("/emerging-patterns")
def get_emerging_patterns_endpoint(
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    db: Session = Depends(get_db),
    officer: User = Depends(get_oversight_user),
):
    """Detect emerging complaint themes normalized by service transaction volume."""
    return detect_emerging_patterns(db, source_classification=source_classification)


@router.post("/anomalies/run")
def run_anomaly_detection_endpoint(
    payload: AnomalyRunRequest,
    db: Session = Depends(get_db),
    officer: User = Depends(get_oversight_user),
):
    """Run Isolation Forest + IQR/MAD/P90 administrative anomaly detection with idempotency."""
    res = run_administrative_anomaly_detection(
        db,
        source_classification=payload.source_classification,
        period_label=payload.period_label,
        use_gemini_explanation=payload.use_gemini_explanation,
        actor_id=officer.id,
        force_rerun=payload.force_rerun,
    )
    db.add(AuditLog(user_id=officer.id, action=f"ML_ANOMALY_DETECTION:{payload.source_classification}"))
    db.commit()
    from app.governance.assessment import invalidate_cross_module_cache
    invalidate_cross_module_cache(db, reason=f"ML anomaly run ({payload.source_classification})", actor_id=officer.id)
    return res


@router.get("/anomalies")
def list_anomalies_endpoint(
    source_classification: str = Query("SYNTHETIC_DEMONSTRATION"),
    office_name: Optional[str] = Query(None),
    service_name: Optional[str] = Query(None),
    period_label: Optional[str] = Query(None),
    method: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    officer: User = Depends(get_oversight_user),
):
    """Filter persisted administrative anomalies by office, service, period, source, or detection method."""
    q = db.query(AdministrativeAnomaly).filter(
        AdministrativeAnomaly.source_classification == source_classification
    )
    if office_name:
        q = q.filter(AdministrativeAnomaly.office_name.ilike(f"%{office_name}%"))
    if service_name:
        q = q.filter(AdministrativeAnomaly.service_name.ilike(f"%{service_name}%"))
    if period_label:
        q = q.filter(AdministrativeAnomaly.period_label == period_label)
    if method:
        q = q.filter(AdministrativeAnomaly.detection_method.ilike(f"%{method}%"))

    rows = q.order_by(AdministrativeAnomaly.anomaly_score.desc()).all()
    return {
        "total": len(rows),
        "anomalies": [_serialize_anomaly(r) for r in rows],
    }


@router.patch("/anomalies/{anomaly_id}/review")
def review_anomaly_endpoint(
    anomaly_id: int,
    payload: AnomalyReviewRequest,
    db: Session = Depends(get_db),
    officer: User = Depends(get_oversight_user),
):
    row = db.query(AdministrativeAnomaly).filter(AdministrativeAnomaly.anomaly_id == anomaly_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Anomaly record not found")
    row.review_status = payload.review_status
    row.reviewed_by = officer.id
    from datetime import datetime, timezone
    row.reviewed_at = datetime.now(timezone.utc)
    db.add(AuditLog(user_id=officer.id, action=f"ML_REVIEW_ANOMALY:{anomaly_id}:{payload.review_status}"))
    db.commit()
    return _serialize_anomaly(row)


@router.get("/runs")
def list_ml_execution_runs(
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_admin_or_oversight_user),
):
    rows = db.query(MLExecutionRun).order_by(MLExecutionRun.ml_run_id.desc()).limit(limit).all()
    return {
        "runs": [
            {
                "ml_run_id": r.ml_run_id,
                "run_uuid": r.run_uuid,
                "model_purpose": r.model_purpose,
                "source_classification": r.source_classification,
                "period_label": r.period_label,
                "status": r.status,
                "records_evaluated": r.records_evaluated,
                "summary": _jload(r.summary_json, {}),
                "started_at": r.started_at.isoformat() if r.started_at else None,
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            }
            for r in rows
        ]
    }


@router.get("/evaluation/benchmark")
def get_benchmark_summary(
    db: Session = Depends(get_db),
    user: User = Depends(get_admin_or_oversight_user),
):
    """Return latest reproducible ML benchmark evaluation metrics (clearly flagged as synthetic vs live DB)."""
    if BENCHMARK_SUMMARY_PATH.exists():
        try:
            data = json.loads(BENCHMARK_SUMMARY_PATH.read_text(encoding="utf-8"))
            return {"available": True, "source": "saved_benchmark", "benchmark": data}
        except Exception:
            pass
    active_models = db.query(MLModelRegistry).filter(MLModelRegistry.is_active.is_(True)).all()
    return {
        "available": bool(active_models),
        "source": "active_registry",
        "benchmark": {
            "active_models": [_serialize_model(m) for m in active_models],
            "note": "Run scripts/evaluate_phase6_ml.py for complete benchmark JSON & CSV artifacts.",
        },
    }
