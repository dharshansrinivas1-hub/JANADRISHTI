# RTI NLP Classification & Phase 5 Baseline Comparison — Phase 6

## 1. Domain Categories
Defined in `RTI_CATEGORIES` ([classifiers.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/classifiers.py#L56-L64)):
- **Transparency-Relevant (`is_transparency_related = True`):**
  1. `FILE_STATUS`
  2. `PROCESSING_DELAY`
  3. `ADMIN_REASONS`
  4. `FILE_MOVEMENT`
  5. `PROCEDURE_INFO`
  6. `ADMIN_TRANSPARENCY`
- **Non-Transparency Administrative (`is_transparency_related = False`):**
  7. `GENERAL_INFO` (directories, staff strength, maintenance budgets, workshops)

## 2. Provenance & Automatic Phase 5 Fallback
`classify_rti_text()` ([classifiers.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/classifiers.py#L597-L664)) returns explicit provenance:
- When a SHA-256-verified active `RTI_CLASSIFICATION` artifact is registered in `ml_model_registry`, predictions carry `classification_source = "ML_PHASE6"`.
- If no ML model is registered or integrity verification fails, `classify_rti_text()` automatically falls back to `_phase5_rti_rule_predict` and labels output `classification_source = "RULE_BASED_PHASE5"`.

## 3. Observed Held-Out Comparison vs Phase 5 Keyword Rules
On the held-out RTI benchmark split (`train=228`, `validation=96`, `test=96` on `synthetic_rti_v2.json`, evaluated by `scripts/evaluate_phase6_ml.py`):
- **Selected Model:** `TFIDF_LOGISTIC_REGRESSION` (`rti_nlp_tfidf_logistic_regression_v6_1_0_f19b78`)
- **7-Class Held-Out Test Accuracy / Macro F1:** `1.0000` / `1.0000`
- **Binary Transparency Accuracy vs Phase 5 Keyword Rules:**
  - `ML_PHASE6` Binary Accuracy: `1.0000` (F1 `1.0000`)
  - `RULE_BASED_PHASE5` Binary Accuracy: `0.8438` (F1 `0.9020`)
  - Measured Gain: `+0.1562` (`+15.62` percentage points) on the synthetic benchmark.
