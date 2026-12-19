# Semantic Complaint Clustering, Cosine Similarity & Emerging Issues

## 1. Clustering Algorithms (`clustering.py`)
`run_semantic_clustering()` embeds eligible anonymized complaints into L2-normalized vectors (`compute_semantic_embeddings`) and evaluates three algorithms side-by-side in `_evaluate_clustering_algorithms()`:
- `KMeans`: Sweeps `k` across candidate cluster counts selecting maximum cosine Silhouette Score.
- `DBSCAN`: Uses `metric="cosine"`, `min_samples=3`, sweeps `eps` (`0.18`, `0.25`, `0.34`, `0.45`), and preserves label `-1` for genuine unclustered noise outliers.
- `AgglomerativeClustering`: Uses `metric="cosine"` and `linkage="average"`.

Metrics persisted in `complaint_clusters.evaluation_metadata_json` include Silhouette Score (`metric="cosine"`) and Davies-Bouldin Index. A 2-component PCA projection (`PCA(n_components=2)`) supplies scatter coordinates solely for UI plotting with an explicit warning that 2D PCA compresses high-dimensional embedding distances.

## 2. Privacy & Non-Destructive Similarity Guarantees
- **Small-Sample Suppression:** Clusters with `< 3` non-noise records set `is_small_sample_suppressed = True` and suppress granular office-level counts (`office_groups = []`).
- **Cosine Similarity Search:** `find_similar_complaints()` highlights recurring matches (`cosine >= 0.72`) and advisory near-duplicates (`cosine >= 0.92`, `auto_action_taken = "NONE_READ_ONLY_FLAG"`). Citizen grievances are never automatically merged or deleted.

## 3. Emerging Pattern Detection
`detect_emerging_patterns()` compares category frequencies across reporting periods normalized per 1,000 service transactions where transaction volumes exist. It explicitly labels two-period differences as `2_PERIOD_COMPARISON_DELTA` and reserves `MULTI_PERIOD_TREND` for `>= 3` distinct periods.
