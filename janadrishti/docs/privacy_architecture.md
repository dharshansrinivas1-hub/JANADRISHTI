# Privacy Architecture & Data Minimization

## Core Privacy Controls (`backend/app/privacy/privacy_service.py`)
1. **Multilingual PII Redaction (`redact_multilingual_pii`):** Masks email addresses, Indian phone numbers (`+91`/10-digit), 12-digit Aadhaar-like IDs, PAN-like identifiers, labeled citizen names & addresses (English, Kannada, Hindi), and pseudonymizes GSC/SAK/RTI/APP reference numbers while preserving statutory legal references (`Section 6(1)`, `Section 18`). *Pseudonymized data is NOT claimed to be fully anonymous; residual re-identification risk is explicitly documented.*
2. **Centralized Small-Sample Disclosure Protection (`apply_small_sample_disclosure_guard`):** Enforces minimum cohort threshold `k = 5` AND secondary **complementary suppression** so a single suppressed cell cannot be recovered by subtracting visible cells from a published total.
3. **External AI Privacy Boundary (`sanitize_external_ai_payload`):** Blocks `AUTHORIZED_INTERNAL_GOVERNMENT` records from outbound external LLM/embedding transmission and runs PII redaction on eligible outbound prompts.
4. **Citizen Self-Service Privacy Dashboard (`CitizenProfile.jsx`, `/api/privacy/citizen/*`):** Provides independent optional consent toggles, personal data JSON export, conversation deletion (strict IDOR owner guard), and logged erasure/correction requests (`privacy_requests`).
