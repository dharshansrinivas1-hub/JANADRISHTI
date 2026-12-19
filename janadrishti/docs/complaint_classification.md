# Supervised Multilingual Complaint Classification — Phase 6

## 1. 12-Category Governance Taxonomy
Defined in `COMPLAINT_TAXONOMY` ([preprocessing.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/preprocessing.py#L12-L25)):
1. `SERVICE_DELAY`
2. `REPEATED_OFFICE_VISITS`
3. `APPLICATION_STATUS_UNAVAILABLE`
4. `UNEXPLAINED_REJECTION`
5. `DOCUMENT_VERIFICATION_ISSUE`
6. `TECHNICAL_PORTAL_ISSUE`
7. `PROCEDURAL_COMPLEXITY`
8. `COMMUNICATION_GAP`
9. `SERVICE_ACCESSIBILITY`
10. `MANUAL_PROCESS_DEPENDENCY`
11. `PAYMENT_OR_FEE_ISSUE`
12. `OTHER_ADMINISTRATIVE_ISSUE`

Secondary metadata tags (`extract_secondary_tags`) detect co-occurring issues and mark citizen allegations safely as `REPORTED_ALLEGATION_UNVERIFIED` without attributing corruption.

## 2. Features & Candidate Models
- **Dual TF-IDF `FeatureUnion`**: Word `(1, 2)` n-grams (`token_pattern=r"(?u)[\w\u0600-\u0DFF\-]{2,}"`) + `char_wb` `(3, 5)` n-grams to capture Kannada, Devanagari, Tamil, Telugu, Malayalam, Urdu, and Kanglish roots without destructive stemming.
- **Evaluated Algorithms**:
  - `TFIDF_CALIBRATED_LINEAR_SVC`: `CalibratedClassifierCV(LinearSVC(class_weight="balanced"), cv=3, method="sigmoid")`
  - `TFIDF_LOGISTIC_REGRESSION`: `LogisticRegression(max_iter=1500, class_weight="balanced", C=2.0)`
  - `TFIDF_MULTINOMIAL_NB`: `MultinomialNB(alpha=0.3)`
  - `SEMANTIC_EMBEDDING_LOGISTIC_REGRESSION`: `LogisticRegression` over L2-normalized 256-dimensional local multilingual embeddings.

## 3. Leakage-Free Evaluation & Human-in-the-Loop
`_group_stratified_split` separates template phrasings cleanly by `template_family` into Train (`878`), Validation (`281`), and Test (`281`) splits. Candidate winner selection uses Validation Macro F1 (`0.7191` for `TFIDF_CALIBRATED_LINEAR_SVC`). During inference (`classify_grievances`), predictions below `confidence_threshold` (default `0.55`) are labeled `NEEDS_REVIEW` with top-3 alternatives stored for Oversight Officer verification via `PATCH /api/ml/classifications/{classification_id}/review`.
