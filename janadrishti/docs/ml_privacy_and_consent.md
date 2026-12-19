# Phase 6 Machine Learning Privacy, Consent & Data Provenance Controls

## 1. Purpose-Specific Consent Separation (DPDP Compliance)
Enforced inside `prepare_authorized_db_grievances()` ([datasets.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/datasets.py#L347-L453)):
- When `for_model_training=False` (inference / analytics), eligible consented records require `MODULE_B_ANONYMIZED_ANALYTICS`, `ML_MODEL_TRAINING`, or `ALL_GOVERNANCE_ANALYTICS`.
- When `for_model_training=True` (model training), `MODULE_B_ANONYMIZED_ANALYTICS` is **insufficient and excluded** (`excluded_by_consent_policy`); training strictly requires `ML_MODEL_TRAINING` or `ALL_GOVERNANCE_ANALYTICS`, an authorized internal government dataset, or clearly labeled `SYNTHETIC_DEMONSTRATION` data.
- Private citizen drafts (`status == "Draft"`) are excluded unconditionally (`excluded_private_drafts`).

## 2. Consent Withdrawal Retraining Audit
`check_consent_impact_on_models()` inspects `MLModelRegistry` entries with `source_classification == "CONSENTED_CITIZEN_DATA"`. Whenever an active training consent is withdrawn (`granted = False`), the Admin ML Management Console displays a mandatory **Consent Withdrawal Impact Notice** flagging affected models for retraining.

## 3. External API & Small-Sample Privacy Gates
- `compute_semantic_embeddings()` ([features.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/features.py#L56-L140)) blocks external Gemini embedding API transmission whenever `source_classification == "AUTHORIZED_INTERNAL_GOVERNMENT"` or `allow_external_embed=False`, executing purely on local deterministic vectors.
- Clusters with `< 3` non-noise members suppress office-level attribution (`is_small_sample_suppressed = True`, `office_groups = []`).
- Unverified citizen claims of staff demands are redacted for personal identifiers and tagged passively as `REPORTED_ALLEGATION_UNVERIFIED` rather than accusing individuals.
