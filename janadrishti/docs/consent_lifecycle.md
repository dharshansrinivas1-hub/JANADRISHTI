# Purpose-Specific Consent Lifecycle & Withdrawal Propagation

## Independent Optional Consent Purposes (`CONSENT_PURPOSES`)
Janadrishti never bundles unrelated optional purposes and never requires optional consent to use core citizen features:
1. `MODULE_B_ANONYMIZED_ANALYTICS` (`v1.1`): Anonymized statistical contribution to transparency indicators.
2. `ML_MODEL_TRAINING` (`v1.1`): PII-redacted text eligibility for supervised ML training.
3. `OPTIONAL_VOICE_PROCESSING` (`v1.0`): Browser-native speech recognition.
4. `OPTIONAL_EXTERNAL_AI` (`v1.0`): PII-minimized Gemini synthesis.

## Withdrawal Propagation (`propagate_consent_withdrawal`)
When a citizen withdraws consent via `/api/citizen/consents/{id}/withdraw` or `/api/privacy/citizen/consents/{id}/withdraw-propagate`:
1. Marks `ConsentRecord.granted = False` with UTC `withdrawn_at` timestamp.
2. Immediately updates linked `Grievance` rows (`is_anonymized_consented = False`, `consent_id = None`).
3. Invalidates persisted cross-module assessments (`invalidate_cross_module_cache` -> `STALE_INVALIDATED`) and triggers safe indicator recalculation.
4. Flags active `MLModelRegistry` models trained on `CONSENTED_CITIZEN_DATA` with `CONSENT_WITHDRAWAL_REVIEW_REQUIRED` for administrative retraining/retirement.
5. **Honest Limitations:** Deleting or excluding source rows does **not** automatically remove influence from already-trained ML model weights, and previously downloaded local PDF/DOCX reports cannot be recalled.
