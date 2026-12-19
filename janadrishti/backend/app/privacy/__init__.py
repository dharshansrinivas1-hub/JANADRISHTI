"""Phase 9 Privacy, Consent Propagation, Retention, Small-Sample Disclosure & External AI Safeguards."""

from app.privacy.privacy_service import (
    CONSENT_PURPOSES,
    DEFAULT_RETENTION_POLICIES,
    SMALL_SAMPLE_MIN_COHORT,
    apply_small_sample_disclosure_guard,
    create_privacy_request,
    ensure_default_retention_policies,
    export_citizen_personal_data,
    propagate_consent_withdrawal,
    redact_multilingual_pii,
    run_retention_dry_run,
    sanitize_external_ai_payload,
)

__all__ = [
    "CONSENT_PURPOSES",
    "DEFAULT_RETENTION_POLICIES",
    "SMALL_SAMPLE_MIN_COHORT",
    "apply_small_sample_disclosure_guard",
    "create_privacy_request",
    "ensure_default_retention_policies",
    "export_citizen_personal_data",
    "propagate_consent_withdrawal",
    "redact_multilingual_pii",
    "run_retention_dry_run",
    "sanitize_external_ai_payload",
]
