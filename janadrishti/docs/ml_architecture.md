# Phase 6 Machine Learning & NLP Architecture — JANADRISHTI (ಜನದೃಷ್ಟಿ)

## 1. Objective & Separation from Module B Index Weights
Phase 6 strengthens **Module B (Transparency Diagnostic)** using genuine scikit-learn, SciPy, NumPy, and pandas pipelines for:
1. Multilingual supervised grievance classification across 12 taxonomy classes.
2. Multilingual RTI NLP classification across 7 governance categories with fallback to `RULE_BASED_PHASE5`.
3. Semantic complaint clustering (`KMeans`, `DBSCAN`, `AgglomerativeClustering`) and cosine similarity search.
4. Statistical and multi-feature administrative anomaly detection (`IsolationForest`, IQR, Modified Robust Z-Score / MAD, and 90th-percentile service baselines).

**Architectural Guarantee:** Phase 6 ML insights enrich [transparency_engine.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/services/transparency_engine.py#L890-L962) (`ml_insights`) and [GovernanceAnalyticsAssistant](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/routers/admin_assistant.py) without modifying or inflating the deterministic 5-indicator Transparency Index weighting (`30% / 25% / 15% / 15% / 15%`).

## 2. Core Python Modules
- [preprocessing.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/preprocessing.py): NFKC Unicode normalization, DPDP PII redaction (`anonymize_citizen_text`), script detection (`en`, `kn`, `kn-latn`, `hi`, `ta`, `te`, `ur`, `ml`, `mr`), Indic-safe regex tokenization preserving native scripts without English Porter stemming, cross-lingual concept bridging, and 24-hex SHA-256 deduplication fingerprints.
- [features.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/features.py): `build_tfidf_vectorizer()` combining word `(1, 2)` and `char_wb` `(3, 5)` n-grams via `FeatureUnion`, plus `compute_semantic_embeddings()` enforcing external API privacy gates.
- [datasets.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/datasets.py): Reproducible synthetic ML corpora (`synthetic_complaints_v2.json`, `synthetic_rti_v2.json`) and consent/provenance-gated database preparation (`prepare_authorized_db_grievances`).
- [classifiers.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/classifiers.py): Leakage-free group-stratified Train/Validation/Test splits by `template_family`, Validation-based model selection, calibrated probability inference (`NEEDS_REVIEW` flagging), SHA-256-verified `joblib` model registry (`MLModelRegistry`), RTI fallback, and consent-withdrawal tracking.
- [clustering.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/clustering.py): `KMeans`, `DBSCAN` (cosine distance preserving `-1` outliers), `AgglomerativeClustering`, approximate 2D PCA coordinates, small-sample suppression (`< 3`), cosine similarity search, and period delta emerging issue detection.
- [anomaly.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/anomaly.py): Service-normalized `IsolationForest`, IQR, Modified Robust Z-Score (`MAD == 0` zero-division safe), 90th-percentile cohort analysis, invalid-duration filtering, and `MLExecutionRun` idempotency.
- [ml.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/routers/ml.py): Role-separated REST API (`/api/ml/*`).

## 3. Role-Based Access Separation
- **Citizen Portal (`CITIZEN`):** Blocked (`HTTP 403`) from all `/api/ml/*` training and intelligence APIs.
- **Oversight Officer Portal (`OVERSIGHT_OFFICER` / `OFFICER`):** Authorized for batch classification, human review corrections (`PATCH /api/ml/classifications/{id}/review`), clustering, similarity search, anomaly screening, and anomaly review (`PATCH /api/ml/anomalies/{id}/review`). Blocked (`HTTP 403`) from Admin training/activation/rollback.
- **System Admin Portal (`ADMIN`):** Authorized for dataset quality inspection, training complaints/RTI classifiers, version activation, and artifact rollback inside [AdminMLPanel.jsx](file:///Users/darshansrinivas/Desktop/Main/janadrishti/frontend/src/components/AdminMLPanel.jsx).
