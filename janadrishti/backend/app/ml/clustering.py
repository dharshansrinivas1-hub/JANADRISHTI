"""Phase 6 Semantic Complaint Clustering, Cosine Similarity & Emerging Pattern Detection."""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.cluster import AgglomerativeClustering, DBSCAN, KMeans
from sklearn.decomposition import PCA
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import davies_bouldin_score, silhouette_score
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.ai.gemini_client import janadrishti_ai
from app.ml.classifiers import classify_grievances
from app.ml.datasets import prepare_authorized_db_grievances
from app.ml.features import compute_semantic_embeddings
from app.ml.preprocessing import preprocess_governance_text
from app.models import (
    ComplaintClassification,
    ComplaintCluster,
    MLExecutionRun,
    Service,
    ServiceTransaction,
)

logger = logging.getLogger(__name__)


def _extract_top_keywords(texts: List[str], top_n: int = 5) -> List[str]:
    if not texts:
        return []
    try:
        vec = TfidfVectorizer(
            max_features=400,
            stop_words="english",
            token_pattern=r"(?u)[\w\u0600-\u0DFF\-]{3,}",
        )
        mat = vec.fit_transform(texts)
        scores = np.asarray(mat.mean(axis=0)).ravel()
        terms = vec.get_feature_names_out()
        top_idx = np.argsort(-scores)[:top_n]
        return [str(terms[i]) for i in top_idx if scores[i] > 0]
    except Exception:
        return []


def _cluster_cohesion(vectors: np.ndarray, indices: List[int]) -> float:
    if len(indices) <= 1:
        return 1.0
    sub = vectors[indices]
    centroid = sub.mean(axis=0, keepdims=True)
    sims = cosine_similarity(sub, centroid).ravel()
    return round(float(np.mean(sims)), 4)


def _optional_gemini_cluster_summary(
    *,
    keywords: List[str],
    top_categories: Dict[str, int],
    member_count: int,
    source_classification: str,
) -> Optional[str]:
    """Generate an optional concise theme summary from anonymized aggregate counts only (never raw private text)."""
    if (
        source_classification == "AUTHORIZED_INTERNAL_GOVERNMENT"
        or not janadrishti_ai.has_api
        or janadrishti_ai.client is None
    ):
        return None
    prompt = (
        "Summarize this governance complaint cluster in one neutral non-accusatory administrative sentence "
        "(under 24 words, no allegations, based strictly on counts & keywords): "
        f"members={member_count}, categories={top_categories}, keywords={keywords}."
    )
    try:
        resp = janadrishti_ai.client.models.generate_content(
            model=janadrishti_ai.model_name,
            contents=prompt,
        )
        txt = (getattr(resp, "text", None) or "").strip()
        if txt:
            return txt[:240]
    except Exception as exc:
        logger.debug("Optional Gemini cluster summary skipped (%s)", type(exc).__name__)
    return None


def _evaluate_clustering_algorithms(
    vectors: np.ndarray,
    *,
    seed: int = 20261209,
    preferred_algorithm: Optional[str] = None,
) -> Tuple[str, np.ndarray, Dict[str, Any]]:
    """Run KMeans, DBSCAN (cosine), and AgglomerativeClustering; compare via Silhouette & Davies-Bouldin."""
    n = len(vectors)
    eval_table: Dict[str, Any] = {}
    candidate_labels: Dict[str, np.ndarray] = {}

    if n < 4:
        return "SINGLE_GROUP", np.zeros(n, dtype=int), {"note": "Fewer than 4 records; clustering skipped."}

    # 1. KMeans sweep for optimal k via Silhouette
    max_k = min(8, max(3, n // 4))
    best_k, best_k_labels, best_k_sil = 2, None, -2.0
    for k in range(2, max_k + 1):
        if k >= n:
            break
        km = KMeans(n_clusters=k, n_init=10, random_state=seed)
        lbls = km.fit_predict(vectors)
        if len(set(lbls)) < 2:
            continue
        sil = float(silhouette_score(vectors, lbls, metric="cosine"))
        if sil > best_k_sil:
            best_k, best_k_labels, best_k_sil = k, lbls, sil
    if best_k_labels is not None:
        dbi = float(davies_bouldin_score(vectors, best_k_labels))
        eval_table["KMEANS"] = {
            "n_clusters": int(best_k),
            "silhouette_cosine": round(best_k_sil, 4),
            "davies_bouldin_index": round(dbi, 4),
            "noise_count": 0,
        }
        candidate_labels["KMEANS"] = best_k_labels

    # 2. DBSCAN with cosine distance (preserves -1 outliers)
    best_db_eps, best_db_labels, best_db_sil = 0.25, None, -2.0
    for eps in (0.18, 0.25, 0.34, 0.45):
        dbs = DBSCAN(eps=eps, min_samples=3, metric="cosine")
        lbls = dbs.fit_predict(vectors)
        non_noise = [i for i, l in enumerate(lbls) if l != -1]
        unique_non_noise = {l for l in lbls if l != -1}
        if len(unique_non_noise) >= 2 and len(non_noise) > len(unique_non_noise):
            sil = float(silhouette_score(vectors[non_noise], lbls[non_noise], metric="cosine"))
            if sil > best_db_sil:
                best_db_eps, best_db_labels, best_db_sil = eps, lbls, sil
    if best_db_labels is None:
        dbs_fallback = DBSCAN(eps=0.32, min_samples=3, metric="cosine")
        best_db_labels = dbs_fallback.fit_predict(vectors)
        best_db_eps = 0.32
        unique_non_noise = {l for l in best_db_labels if l != -1}
        non_noise = [i for i, l in enumerate(best_db_labels) if l != -1]
        db_sil = (
            round(float(silhouette_score(vectors[non_noise], best_db_labels[non_noise], metric="cosine")), 4)
            if len(unique_non_noise) >= 2 and len(non_noise) > len(unique_non_noise)
            else None
        )
        db_dbi = (
            round(float(davies_bouldin_score(vectors[non_noise], best_db_labels[non_noise])), 4)
            if len(unique_non_noise) >= 2 and len(non_noise) > len(unique_non_noise)
            else None
        )
    else:
        non_noise = [i for i, l in enumerate(best_db_labels) if l != -1]
        db_sil = round(best_db_sil, 4)
        db_dbi = round(float(davies_bouldin_score(vectors[non_noise], best_db_labels[non_noise])), 4)

    eval_table["DBSCAN"] = {
        "eps_cosine": best_db_eps,
        "min_samples": 3,
        "n_clusters": int(len({l for l in best_db_labels if l != -1})),
        "noise_count": int(sum(1 for l in best_db_labels if l == -1)),
        "silhouette_cosine": db_sil,
        "davies_bouldin_index": db_dbi,
    }
    candidate_labels["DBSCAN"] = best_db_labels

    # 3. AgglomerativeClustering (cosine, average linkage)
    agg_k = max(2, min(best_k, n - 1))
    agg = AgglomerativeClustering(n_clusters=agg_k, metric="cosine", linkage="average")
    agg_labels = agg.fit_predict(vectors)
    if len(set(agg_labels)) >= 2:
        agg_sil = round(float(silhouette_score(vectors, agg_labels, metric="cosine")), 4)
        agg_dbi = round(float(davies_bouldin_score(vectors, agg_labels)), 4)
    else:
        agg_sil, agg_dbi = None, None
    eval_table["AGGLOMERATIVE"] = {
        "n_clusters": int(len(set(agg_labels))),
        "linkage": "average",
        "silhouette_cosine": agg_sil,
        "davies_bouldin_index": agg_dbi,
        "noise_count": 0,
    }
    candidate_labels["AGGLOMERATIVE"] = agg_labels

    if preferred_algorithm and preferred_algorithm in candidate_labels:
        chosen = preferred_algorithm
    else:
        scored = [
            (name, info.get("silhouette_cosine") if info.get("silhouette_cosine") is not None else -99.0)
            for name, info in eval_table.items()
        ]
        chosen = max(scored, key=lambda x: x[1])[0]

    return chosen, candidate_labels[chosen], eval_table


def run_semantic_clustering(
    db: Session,
    *,
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
    period_label: Optional[str] = None,
    algorithm: Optional[str] = None,
    allow_external_embed: bool = False,
    use_gemini_summary: bool = False,
    actor_id: Optional[int] = None,
    seed: int = 20261209,
) -> Dict[str, Any]:
    """
    Cluster anonymized grievances using normalized semantic embeddings, KMeans/DBSCAN/Agglomerative,
    approximate 2D PCA coordinates, and small-sample privacy suppression (< 3 records).
    """
    prep = prepare_authorized_db_grievances(
        db,
        source_classification=source_classification,
        period_label=period_label,
        for_model_training=False,
    )
    records = prep["eligible_records"]
    run_uuid = str(uuid.uuid4())

    if len(records) < 4:
        return {
            "run_uuid": run_uuid,
            "source_classification": source_classification,
            "period_label": period_label,
            "status": "INSUFFICIENT_DATA",
            "records_evaluated": len(records),
            "clusters": [],
            "pca_points": [],
            "pca_disclaimer": "Fewer than 4 eligible records available for semantic clustering.",
            "algorithm_comparison": {},
        }

    # Ensure classifications exist so dominant categories reflect real ML predictions
    existing_cls = {
        c.grievance_ref_pseudo: c.human_corrected_category or c.predicted_category
        for c in db.query(ComplaintClassification)
        .filter(ComplaintClassification.source_classification == source_classification)
        .all()
    }
    if not existing_cls:
        clf_out = classify_grievances(
            db,
            source_classification=source_classification,
            period_label=period_label,
            actor_id=actor_id,
        )
        for it in clf_out["items"]:
            existing_cls[it["grievance_ref_pseudo"]] = it["predicted_category"]

    texts = [r["model_text"] for r in records]
    vectors, emb_meta = compute_semantic_embeddings(
        texts,
        allow_external_embed=allow_external_embed,
        source_classification=source_classification,
    )
    chosen_algo, labels, eval_table = _evaluate_clustering_algorithms(
        vectors, seed=seed, preferred_algorithm=algorithm
    )

    # Approximate 2D PCA for UI scatter plot ONLY
    pca = PCA(n_components=2, random_state=seed)
    coords = pca.fit_transform(vectors)
    explained_var = [round(float(v), 4) for v in pca.explained_variance_ratio_]

    # Clear prior clusters for this scope before storing fresh run
    q_del = db.query(ComplaintCluster).filter(
        ComplaintCluster.source_classification == source_classification
    )
    if period_label:
        q_del = q_del.filter(ComplaintCluster.period_label == period_label)
    q_del.delete(synchronize_session=False)

    grouped: Dict[int, List[int]] = {}
    for idx, lbl in enumerate(labels):
        grouped.setdefault(int(lbl), []).append(idx)

    clusters_out: List[Dict[str, Any]] = []
    pca_points: List[Dict[str, Any]] = []
    noise_outliers_count = len(grouped.get(-1, []))

    for cid, idxs in sorted(grouped.items(), key=lambda kv: (kv[0] == -1, -len(kv[1]))):
        member_count = len(idxs)
        is_noise = cid == -1
        is_suppressed = (not is_noise) and (member_count < 3)
        sub_recs = [records[i] for i in idxs]
        sub_texts = [r["anonymized_text"] for r in sub_recs]
        keywords = _extract_top_keywords(sub_texts, top_n=5)

        cat_counts: Dict[str, int] = {}
        svc_counts: Dict[str, int] = {}
        off_counts: Dict[str, int] = {}
        for r in sub_recs:
            cat = existing_cls.get(r["grievance_ref_pseudo"]) or r.get("existing_category") or "UNCLASSIFIED"
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
            svc_counts[r["service_name"]] = svc_counts.get(r["service_name"], 0) + 1
            off_counts[r["office_name"]] = off_counts.get(r["office_name"], 0) + 1

        cohesion = _cluster_cohesion(vectors, idxs) if not is_noise else 0.0
        top_cat = max(cat_counts.items(), key=lambda x: x[1])[0] if cat_counts else "MIXED"

        if is_noise:
            summary_txt = f"Unclustered outlier grievances ({member_count} distinct/noise items detected by DBSCAN)"
        elif is_suppressed:
            summary_txt = f"Small theme cluster suppressed (<3 records) around {top_cat}"
        else:
            llm_sum = (
                _optional_gemini_cluster_summary(
                    keywords=keywords,
                    top_categories=cat_counts,
                    member_count=member_count,
                    source_classification=source_classification,
                )
                if use_gemini_summary
                else None
            )
            summary_txt = llm_sum or (
                f"Recurring theme centered on {top_cat.replace('_', ' ').title()} ({member_count} records; keywords: {', '.join(keywords[:3]) or 'service workflow'})"
            )

        cluster_code = (
            f"CLU-NOISE-{uuid.uuid4().hex[:5]}"
            if is_noise
            else f"CLU-{chosen_algo[:3]}-{cid + 1:02d}-{uuid.uuid4().hex[:4]}"
        )

        # Small-sample suppression suppresses granular office breakdown
        safe_offices = [] if is_suppressed else [
            {"office_name": k, "count": v}
            for k, v in sorted(off_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        ]

        row = ComplaintCluster(
            cluster_code=cluster_code,
            cluster_summary=summary_txt,
            grievance_refs_json=json.dumps([r["grievance_ref_pseudo"] for r in sub_recs], ensure_ascii=False),
            member_count=member_count,
            clustering_algorithm=chosen_algo,
            model_version=emb_meta["embedding_model"],
            period_label=period_label or "ALL_PERIODS",
            source_classification=source_classification,
            dominant_categories_json=json.dumps(cat_counts, ensure_ascii=False),
            service_categories_json=json.dumps(svc_counts, ensure_ascii=False),
            office_groups_json=json.dumps(safe_offices, ensure_ascii=False),
            representative_themes_json=json.dumps(keywords, ensure_ascii=False),
            cohesion_score=cohesion,
            growth_delta_pct=0.0,
            is_small_sample_suppressed=is_suppressed,
            evaluation_metadata_json=json.dumps(eval_table.get(chosen_algo, {}), ensure_ascii=False),
        )
        db.add(row)
        db.flush()

        clusters_out.append({
            "cluster_id": row.cluster_id,
            "cluster_code": cluster_code,
            "cluster_label": -1 if is_noise else cid,
            "is_noise_cluster": is_noise,
            "is_small_sample_suppressed": is_suppressed,
            "member_count": member_count,
            "cluster_summary": summary_txt,
            "cohesion_score": cohesion,
            "representative_themes": keywords,
            "dominant_categories": cat_counts,
            "service_categories": svc_counts,
            "office_groups": safe_offices,
            "clustering_algorithm": chosen_algo,
        })

        for i in idxs:
            pca_points.append({
                "grievance_ref_pseudo": records[i]["grievance_ref_pseudo"],
                "cluster_code": cluster_code,
                "cluster_label": -1 if is_noise else cid,
                "x": round(float(coords[i, 0]), 4),
                "y": round(float(coords[i, 1]), 4),
                "category": existing_cls.get(records[i]["grievance_ref_pseudo"], "UNCLASSIFIED"),
                "service_name": records[i]["service_name"],
            })

    run_row = MLExecutionRun(
        run_uuid=run_uuid,
        input_signature=f"cluster:{chosen_algo}:{source_classification}:{period_label}:{len(records)}",
        model_purpose="SEMANTIC_CLUSTERING",
        source_classification=source_classification,
        period_label=period_label,
        status="COMPLETED",
        records_evaluated=len(records),
        summary_json=json.dumps(
            {
                "algorithm": chosen_algo,
                "cluster_count": len([c for c in clusters_out if not c["is_noise_cluster"]]),
                "noise_outliers_count": noise_outliers_count,
            },
            ensure_ascii=False,
        ),
        triggered_by=actor_id,
        completed_at=datetime.now(timezone.utc),
    )
    db.add(run_row)
    db.commit()

    return {
        "run_uuid": run_uuid,
        "source_classification": source_classification,
        "period_label": period_label or "ALL_PERIODS",
        "status": "COMPLETED",
        "selected_algorithm": chosen_algo,
        "embedding_info": emb_meta,
        "records_evaluated": len(records),
        "cluster_count": len([c for c in clusters_out if not c["is_noise_cluster"]]),
        "noise_outliers_count": noise_outliers_count,
        "algorithm_comparison": eval_table,
        "pca_explained_variance_ratio": explained_var,
        "pca_disclaimer": "2D PCA projection is approximate for visualization only and compresses high-dimensional embedding distances.",
        "clusters": clusters_out,
        "pca_points": pca_points[:300],
    }


def find_similar_complaints(
    db: Session,
    *,
    query_text: str,
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
    recurring_threshold: float = 0.72,
    near_duplicate_threshold: float = 0.92,
    top_k: int = 8,
) -> Dict[str, Any]:
    """
    Find semantically similar grievances using cosine similarity over embeddings.
    Flags near-duplicates (>= 0.92) strictly for review; NEVER merges or deletes grievances automatically.
    """
    prep = prepare_authorized_db_grievances(db, source_classification=source_classification)
    records = prep["eligible_records"]
    if not records:
        return {
            "query_language": "en",
            "records_searched": 0,
            "matches": [],
            "recurring_issue_count": 0,
            "near_duplicate_flag_count": 0,
            "policy_note": "No authorized records available in this source scope.",
        }

    q_prep = preprocess_governance_text(query_text)
    all_texts = [q_prep["model_text"]] + [r["model_text"] for r in records]
    vecs, emb_meta = compute_semantic_embeddings(
        all_texts, allow_external_embed=False, source_classification=source_classification
    )
    q_vec = vecs[0:1]
    corpus_vecs = vecs[1:]
    sims = cosine_similarity(q_vec, corpus_vecs).ravel()
    ranked_idx = np.argsort(-sims)[:top_k]

    matches: List[Dict[str, Any]] = []
    rec_cnt = 0
    dup_cnt = 0
    for idx in ranked_idx:
        sim_val = float(sims[idx])
        is_dup = sim_val >= near_duplicate_threshold
        is_rec = sim_val >= recurring_threshold
        if is_rec:
            rec_cnt += 1
        if is_dup:
            dup_cnt += 1
        r = records[int(idx)]
        matches.append({
            "grievance_ref_pseudo": r["grievance_ref_pseudo"],
            "office_name": r["office_name"],
            "service_name": r["service_name"],
            "period_label": r["period_label"],
            "language": r["language"],
            "similarity_score": round(sim_val, 4),
            "is_recurring_match": is_rec,
            "is_near_duplicate_flag": is_dup,
            "auto_action_taken": "NONE_READ_ONLY_FLAG",
        })

    return {
        "query_language": q_prep["language"],
        "embedding_model": emb_meta["embedding_model"],
        "records_searched": len(records),
        "recurring_threshold": recurring_threshold,
        "near_duplicate_threshold": near_duplicate_threshold,
        "recurring_issue_count": rec_cnt,
        "near_duplicate_flag_count": dup_cnt,
        "matches": matches,
        "policy_note": "Near-duplicate flags are advisory only; original citizen grievances are never auto-deleted or merged.",
    }


def detect_emerging_patterns(
    db: Session,
    *,
    source_classification: str = "SYNTHETIC_DEMONSTRATION",
) -> Dict[str, Any]:
    """
    Detect emerging complaint themes across reporting periods normalized by eligible transaction volume.
    Explicitly distinguishes 2-period comparisons from >=3-period multi-period trends.
    """
    prep = prepare_authorized_db_grievances(db, source_classification=source_classification)
    records = prep["eligible_records"]
    cls_map = {
        c.grievance_ref_pseudo: c.human_corrected_category or c.predicted_category
        for c in db.query(ComplaintClassification)
        .filter(ComplaintClassification.source_classification == source_classification)
        .all()
    }

    # Transaction volumes per period & service for fair volume normalization
    tx_rows = (
        db.query(ServiceTransaction, Service)
        .outerjoin(Service, ServiceTransaction.service_id == Service.service_id)
        .filter(ServiceTransaction.source_classification == source_classification)
        .all()
    )
    tx_by_period: Dict[str, int] = {}
    for tx, _svc in tx_rows:
        d_str = tx.application_date or ""
        p = "2026-Q4"
        if len(d_str) >= 7:
            try:
                y, m = int(d_str[:4]), int(d_str[5:7])
                p = f"{y}-Q{((m - 1) // 3) + 1}"
            except ValueError:
                pass
        tx_by_period[p] = tx_by_period.get(p, 0) + 1

    # Group complaint counts by period -> category
    per_cat: Dict[str, Dict[str, int]] = {}
    per_svc: Dict[str, Dict[str, int]] = {}
    for r in records:
        p = r["period_label"]
        cat = cls_map.get(r["grievance_ref_pseudo"]) or r.get("existing_category") or "UNCLASSIFIED"
        per_cat.setdefault(p, {})
        per_cat[p][cat] = per_cat[p].get(cat, 0) + 1
        per_svc.setdefault(p, {})
        per_svc[p][r["service_name"]] = per_svc[p].get(r["service_name"], 0) + 1

    periods = sorted(per_cat.keys())
    if len(periods) < 2:
        return {
            "source_classification": source_classification,
            "periods_available": periods,
            "analysis_mode": "INSUFFICIENT_PERIODS",
            "emerging_themes": [],
            "limitation": "At least 2 distinct reporting periods are required to compare complaint emergence.",
        }

    analysis_mode = (
        "MULTI_PERIOD_TREND" if len(periods) >= 3 else "2_PERIOD_COMPARISON_DELTA"
    )
    prev_p, curr_p = periods[-2], periods[-1]
    prev_tx = max(1, tx_by_period.get(prev_p, 0))
    curr_tx = max(1, tx_by_period.get(curr_p, 0))
    has_tx_norm = bool(tx_by_period.get(prev_p) and tx_by_period.get(curr_p))

    all_cats = sorted(set(per_cat.get(prev_p, {})) | set(per_cat.get(curr_p, {})))
    themes: List[Dict[str, Any]] = []
    for cat in all_cats:
        c_prev = per_cat.get(prev_p, {}).get(cat, 0)
        c_curr = per_cat.get(curr_p, {}).get(cat, 0)
        rate_prev = (c_prev / prev_tx) * 1000.0 if has_tx_norm else float(c_prev)
        rate_curr = (c_curr / curr_tx) * 1000.0 if has_tx_norm else float(c_curr)
        delta_pct = (
            round(((rate_curr - rate_prev) / max(rate_prev, 0.5)) * 100.0, 2)
            if (rate_prev > 0 or rate_curr > 0)
            else 0.0
        )
        themes.append({
            "category": cat,
            "previous_period": prev_p,
            "current_period": curr_p,
            "previous_count": c_prev,
            "current_count": c_curr,
            "normalized_per_1k_tx_prev": round(rate_prev, 2) if has_tx_norm else None,
            "normalized_per_1k_tx_curr": round(rate_curr, 2) if has_tx_norm else None,
            "growth_delta_pct": delta_pct,
            "is_emerging_spike": delta_pct >= 20.0 and c_curr >= 3,
            "comparison_basis": analysis_mode,
        })

    themes.sort(key=lambda x: (x["growth_delta_pct"], x["current_count"]), reverse=True)
    return {
        "source_classification": source_classification,
        "periods_available": periods,
        "analysis_mode": analysis_mode,
        "volume_normalized_by_transactions": has_tx_norm,
        "emerging_themes": themes,
        "limitation": (
            "Two-period delta shows sequential period change rather than a long-horizon statistical trend."
            if analysis_mode == "2_PERIOD_COMPARISON_DELTA"
            else f"Multi-period comparison computed across {len(periods)} distinct periods."
        ),
    }
