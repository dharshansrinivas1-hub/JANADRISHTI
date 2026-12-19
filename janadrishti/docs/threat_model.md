# STRIDE Threat Model & Remediation Register

## Trust Boundaries & Assets
- **Assets:** Citizen personal profiles/grievances/RTI drafts, JWT signing secret, `GEMINI_API_KEY`, Module C internal workflow telemetry, `MLModelRegistry` artifacts, SQLite/MySQL databases & backups.
- **Trust Boundaries:** Browser SPA ↔ FastAPI API (`:8000`); FastAPI ↔ SQLite/MySQL DB; FastAPI ↔ External Google Gemini Cloud API; Citizen ↔ Oversight (`Module C`) ↔ Admin role boundaries.

## STRIDE Analysis & Controls
| Category | Threat Scenario | Implemented Safeguard | Residual Risk / Action |
| :--- | :--- | :--- | :--- |
| **Spoofing** | Credential brute force or stolen revoked JWT | `bcrypt` hashing, login rate limit (`429`), `jti` revocation (`RevokedToken`), `token_valid_after_ts` | Add MFA for Admin/Oversight prior to public launch |
| **Tampering** | Dataset CSV formula injection, tampered ML `.joblib` artifact, mass assignment | Formula-prefix neutralization, SHA-256 artifact checksum verification (`ml_model_registry`), strict Pydantic schemas | Never load untrusted serialized ML artifacts; sign artifacts with institutional KMS in production |
| **Repudiation** | Disputed consent withdrawal or admin config change | Immutable timestamped `audit_logs`, `consent_records`, `privacy_requests`, `governance_reports` | Ship logs to append-only SIEM in production |
| **Information Disclosure** | Citizen accessing Module C, SQL leakage, small-sample differencing, secret in JS bundle | Cross-Module Auth Gateway, `k=5` + complementary suppression, `sourcemap: false` (`0` secrets in `dist/`), SQL/schema regex scrub | Localhost runs HTTP (TLS/HTTPS + DB encryption-at-rest required for production) |
| **Denial of Service** | Oversized uploads, Gemini 503 storms, repeated heavy queries | `2 MB` body cap (`413`), rate limiting, Gemini circuit breaker (`OPEN` after 3 failures) | Add Redis-backed distributed rate limiting & reverse-proxy WAF |
| **Elevation of Privilege** | Citizen/Admin accessing Module C, IDOR on citizen chats/grievances, prompt injection overriding RBAC | Server-side `RoleChecker` + `file_analytics_authorized`, per-user ownership checks (`404`/`403`), deterministic pre-LLM tool gate | Independent external VAPT prior to production deployment |
