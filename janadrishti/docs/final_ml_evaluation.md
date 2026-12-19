# Janadrishti — Final Machine Learning Evaluation Report (Module B)

**Data Provenance Notice:** All quantitative ML benchmarks reported below were evaluated strictly on reproducible synthetic multilingual evaluation datasets (`synthetic_complaints_v2.json`, `synthetic_rti_v2.json`, `challenge_complaints_eval.json`, and 12 fictional synthetic Karnataka office cohorts) — **not** live Government of Karnataka Seva Sindhu or eOffice records. Classification accuracy does not measure real-world corruption detection.

## 1. Complaint Category Classification (12 Categories)
- **Dataset:** `1,440` synthetic multilingual grievance records (`Train: 878`, `Validation: 281`, `Test: 281` via zero-overlap `GroupShuffleSplit` on `template_family`).
- **Validation Model Selection ([benchmark_summary.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/evaluation/benchmark_summary.json)):**

| Algorithm | Val Accuracy | Val Macro F1 | Val Weighted F1 | Train Time (s) | Infer (ms/doc) |
|---|---:|---:|---:|---:|---:|
| **`TFIDF_CALIBRATED_LINEAR_SVC` (Selected)** | **0.7616** | **0.7191** | **0.7467** | 0.5308 | 0.0843 |
| `TFIDF_LOGISTIC_REGRESSION` | 0.7082 | 0.6955 | 0.7118 | 0.1693 | 0.0771 |
| `SEMANTIC_EMBEDDING_LOGISTIC_REGRESSION` (`local-hash-256`) | 0.6335 | 0.5766 | 0.5800 | 0.0084 | 0.0004 |
| `TFIDF_MULTINOMIAL_NB` | 0.6121 | 0.5643 | 0.5742 | 0.0668 | 0.0772 |

- **Held-Out Synthetic Test (`n=281`):** `Accuracy = 1.0000`, `Macro F1 = 1.0000` (`en`: 266, `kn`: 15).
- **Leakage Audit & Separately Authored Challenge Set ([phase6_followup_challenge.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/evaluation/phase6_followup_challenge.json)):**
  - Verified `0` `template_family` or exact-text hash overlap between Train and Val/Test.
  - Explained why Test (`1.0`) exceeded Val (`0.7191`): low surface variation per Test template (`2.05` avg copies), asymmetric landing of minority Indic scripts (`hi`, `ta`, `te`, `ur`, `ml`, `mr`, `kn-latn`) into Validation, and `_MULTILINGUAL_CONCEPT_HINTS` boosting `with_hints` vs `without_hints` (`1.0000` vs `0.6953` on v2 Test).
  - **Independent Challenge Set (`n=36`, 12 categories × EN/KN/KN-LATN):**
    - With concept hints: **Accuracy `0.8333` (`83.33%`), Macro F1 `0.8310`** (`en`: `0.75`, `kn`: `0.8333`, `kn-latn`: `0.9167`).
    - Pure TF-IDF ablation (no hints): **Accuracy `0.7222` (`72.22%`), Macro F1 `0.7246`** (`en`: `0.6667`, `kn`: `0.6667`, `kn-latn`: `0.8333`).

## 2. RTI Transparency-Intent NLP Classification (7 Categories)
- **Dataset:** `Train: 228`, `Validation: 96`, `Test: 96`.
- **Selected Model:** `TFIDF_LOGISTIC_REGRESSION` (`Accuracy = 1.0000`, `Macro F1 = 1.0000` on held-out synthetic Test across `FILE_STATUS`, `PROCESSING_DELAY`, `ADMIN_REASONS`, `FILE_MOVEMENT`, `PROCEDURE_INFO`, `ADMIN_TRANSPARENCY`, `GENERAL_INFO`).
- **Comparison vs Phase 5 Rule-Based Fallback:** Binary transparency accuracy improved from `0.8438` (`F1 = 0.9020`) to `1.0000` (`+0.1562` gain on synthetic evaluation), with automatic Phase 5 rule fallback retained on low-confidence/cold states.

## 3. Semantic Complaint Clustering (`n = 202`)
| Algorithm | Clusters Found | Cosine Silhouette | Davies-Bouldin | Noise Count | 2D PCA Variance Explained |
|---|---:|---:|---:|---:|---|
| **`KMeans` (Selected)** | **6** | **0.8057** | **0.6405** | 0 | `[32.64%, 25.57%]` |
| `AgglomerativeClustering` (average) | 6 | 0.8057 | 0.6405 | 0 | `[32.64%, 25.57%]` |
| `DBSCAN` (`eps=0.18, min_samples=3`) | 5 | 0.8022 | 0.6873 | 0 | `[32.64%, 25.57%]` |

## 4. Administrative Delay & Outlier Anomaly Screening (`n = 1,995`)
- **Eligible Valid Records:** `1,995` across `43` cohorts (`6` invalid excluded, `2` MAD==0 zero-variance guards triggered cleanly).
- **Method:** Service-normalized `IsolationForest` + statistical IQR/Modified-Z/P90 (`MIN_IF_SAMPLES = 20` safeguard enforced in Phase 8 to prevent small-cohort Instability).
- **Anomalies Surfaced:** `4` synthetic office-service outliers (`anomaly_score` `0.5007–0.5986`) labeled strictly as *statistical process outliers for administrative review* — **never** misconduct or corruption accusations.
