# ML Model Registry, Provenance & Artifact Integrity Verification

## 1. Registry Table (`ml_model_registry`)
Implemented in [models.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/models.py#L724-L746), `MLModelRegistry` tracks every supervised model across versions:
- `model_code` & `model_version` (`v6.1.0`, `v6.2.0`, ...)
- `model_purpose` (`COMPLAINT_CLASSIFICATION`, `RTI_CLASSIFICATION`)
- `algorithm` & `training_dataset_version`
- `source_classification` (`SYNTHETIC_DEMONSTRATION`, `AUTHORIZED_INTERNAL_GOVERNMENT`, `CONSENTED_CITIZEN_DATA`)
- `evaluation_metrics_json` & `confusion_matrix_json` (JSON serialized text)
- `artifact_path` & `artifact_sha256`
- `is_active`, `review_status`, and `consent_policy_note`

## 2. SHA-256 Artifact Security Guard (`classifiers.py`)
Serialized `joblib` pipelines are saved exclusively inside `backend/ml_artifacts/` (outside frontend static serving). `_safe_artifact_path()` rejects directory traversal outside `ARTIFACT_DIR`, and `load_verified_model_bundle()` recomputes the SHA-256 digest of the `.joblib` file and verifies equality with `model_row.artifact_sha256` BEFORE invoking `joblib.load()`. Any checksum mismatch raises `ValueError` and blocks execution.

## 3. Activation & Rollback APIs
Admin endpoints (`/api/ml/models/{model_id}/activate` and `/api/ml/models/{model_id}/rollback`) verify artifact integrity first, deactivate superseded models of the same `model_purpose`, activate the verified target version, and record an `AuditLog` event (`ML_ACTIVATE_MODEL` / `ML_ROLLBACK_MODEL`).
