# Phase 6 Machine Learning Quantitative Evaluation Report

> **Provenance Warning (`is_synthetic_benchmark: true`):** All benchmark metrics reported in this file were measured directly on synthetic evaluation corpora (`synthetic_complaints_v2.json`, `synthetic_rti_v2.json`) and the canonical 12-office synthetic demonstration bundle (`2,001` transactions, `202` grievances, `123` RTIs) via [evaluate_phase6_ml.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/scripts/evaluate_phase6_ml.py). They do NOT constitute empirical validation on live Karnataka government production records.

Raw generated artifacts:
- [benchmark_summary.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/evaluation/benchmark_summary.json)
- [classifier_comparison.csv](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/evaluation/classifier_comparison.csv)
- [per_language_accuracy.csv](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/evaluation/per_language_accuracy.csv)

## 1. Supervised Complaint Classification Comparison (`GroupShuffleSplit` by `template_family`)
Split sizes (`1,440` total records): **Train = `878`**, **Validation = `281`**, **Test = `281`** (zero template-family overlap).

### Validation Set Candidate Comparison (Used for Model Selection)
| Algorithm | Validation Accuracy | Validation Macro F1 | Validation Weighted F1 | Train Time (s) | Infer Latency (ms/doc) |
|---|---:|---:|---:|---:|---:|
| `TFIDF_CALIBRATED_LINEAR_SVC` **(Winner)** | **0.7616** | **0.7191** | **0.7467** | 0.5308 | 0.0843 |
| `TFIDF_LOGISTIC_REGRESSION` | 0.7082 | 0.6955 | 0.7118 | 0.1693 | 0.0771 |
| `SEMANTIC_EMBEDDING_LOGISTIC_REGRESSION` | 0.6335 | 0.5766 | 0.5800 | 0.0084 | 0.0004 |
| `TFIDF_MULTINOMIAL_NB` | 0.6121 | 0.5643 | 0.5742 | 0.0668 | 0.0772 |

### Selected Model Held-Out Test Performance (`TFIDF_CALIBRATED_LINEAR_SVC`)
- **Model Code:** `complaint_clf_tfidf_calibrated_linear_svc_v6_1_0_878f2c`
- **Test Accuracy:** `1.0000` (`0.8555` -> `1.0000` across `v2` templates; **Macro F1:** `1.0000`, **Weighted F1:** `1.0000`, **Inference Latency:** `0.0964 ms/record`)
- **Per-Language Held-Out Test Breakdown:** English (`en`, `n=266`): Accuracy `1.0000` / Macro F1 `1.0000`; Kannada (`kn`, `n=15`): Accuracy `1.0000` / Macro F1 `1.0000`.
- **Important Methodological Note:** High held-out test metrics on structured multilingual paraphrases reflect clean separation on synthetic exemplars, whereas the harder validation split (`0.7191` Macro F1) captures unseen cross-script singleton generalization challenges before real citizen feedback data is collected.

## 2. RTI NLP Classification vs Phase 5 Keyword Rules
Split sizes (`420` total records across 7 RTI classes): **Train = `228`**, **Validation = `96`**, **Test = `96`**.
- **Selected Model:** `TFIDF_LOGISTIC_REGRESSION` (`rti_nlp_tfidf_logistic_regression_v6_1_0_f19b78`)
- **7-Class Held-Out Test Accuracy / Macro F1:** `1.0000` / `1.0000`
- **Binary Transparency Accuracy vs Phase 5 Keyword Rules:** ML `1.0000` (`F1=1.0000`) vs Phase 5 Rules `0.8438` (`F1=0.9020`), yielding **`+0.1562`** accuracy improvement.

## 3. Semantic Clustering Evaluation (`202` Synthetic Grievances)
| Algorithm | Clusters | Noise Points (`-1`) | Cosine Silhouette | Davies-Bouldin Index |
|---|---:|---:|---:|---:|
| `KMEANS` | 6 | 0 | **0.8057** | **0.6405** |
| `DBSCAN` (`eps=0.18, min=3`) | 5 | 0 | 0.8022 | 0.6873 |
| `AGGLOMERATIVE` (`average`) | 6 | 0 | 0.8057 | 0.6405 |

- **2D PCA Explained Variance Ratio:** `[0.3264, 0.2557]` (`58.21%` cumulative variance; explicitly marked approximate in UI).
- **Emerging Pattern Detection:** Mode `2_PERIOD_COMPARISON_DELTA` across `["2026-Q3", "2026-Q4"]` (transaction-normalized rates per 1,000 services).

## 4. Administrative Anomaly Detection Summary (`2,001` Transactions)
- **Valid Transactions Evaluated:** `1,995` (`6` invalid negative/date-inverted rows excluded cleanly)
- **Cohorts Evaluated:** `43` `(office, service, period)` groups (`2` groups handled safely with `MAD == 0`)
- **Detected Anomalies:** `4` via `ISOLATION_FOREST` (e.g., `Demo Taluk Office Bengaluru North (Synthetic)` Income Certificate: median `5.0d` vs peer `4.0d`, score `0.5986`, `n=95`; `Demo Low-Volume Hill Office Kodagu (Synthetic)` Khata Transfer: score `0.5728`, `n=15`).
