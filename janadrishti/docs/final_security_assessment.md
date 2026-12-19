# Janadrishti — Final Security Assessment Report

> **Scope & Disclaimer:** All automated and manual security checks below were executed strictly locally against the Janadrishti application codebase, Python/Node dependencies, isolated demo database, and compiled frontend bundle — never against external government portals. This assessment validates engineering controls and **does not replace an independent accredited third-party VAPT audit**.

## 1. Automated Dependency & Static Analysis Findings (SAST / SCA)

| Tool / Target | Initial Scan Result | Remediation Implemented | Retest Result |
|---|---|---|---|
| **Bandit (`bandit -r backend/app -ll`)** | 4 findings (`2x HIGH B324` weak `sha1` in `indicator_pipeline.py`; `2x MEDIUM B104` `"0.0.0.0"` string checks in SSRF blocklists) | Switched in-memory dedup digest to `hashlib.sha256` (`indicator_pipeline.py`); upgraded SSRF blocklists to use `ip_obj.is_unspecified` (`security.py`, `knowledge_pipeline.py`) | **0 medium/high issues** |
| **`pip-audit -r backend/requirements.txt`** | 2 vulnerable packages across `72` deps (`python-jose 3.5.0` `PYSEC-2026-4298`, `ecdsa 0.19.2` `PYSEC-2026-1325`) | Migrated JWT signing/verification (`app/auth/utils.py`, `app/auth/router.py`, `requirements.txt`) from unmaintained `python-jose[cryptography]` to `PyJWT>=2.10.0`; uninstalled `python-jose` & `ecdsa` | **0 vulnerabilities across `69` scanned packages** |
| **`npm audit --omit=dev`** | Clean | Preserved zero-vulns production React dependency tree | **0 vulnerabilities (`info/low/moderate/high/critical = 0`)** |
| **Bundle Hygiene (`frontend/dist`)** | Clean | Vite production config (`sourcemap: false`, Oxc minification, no `VITE_*` secrets) | **0 `.map` files, `0` leaked secrets** |

## 2. Application Security & Privacy Control Verification

| Threat Vector | Defense Control Implemented | Verification Evidence | Status |
|---|---|---|---|
| **Authentication & Brute Force** | `bcrypt` cost-salted password hashes (`>72` byte safe), `HS256` JWTs with `jti`, server-side `RevokedToken` table on `/logout`, `token_valid_after_ts` invalidation on password rotation, `5`/min failed-login `429` throttling | `test_security_hardening.py`, `test_api.py`, `scripts/manage_accounts.py` | Verified |
| **Horizontal & Vertical RBAC / IDOR** | Backend dependency role guards + `resolve_authorization_context` (`PUBLIC_CITIZEN`, `OVERSIGHT_STANDARD`, `OVERSIGHT_MODULE_C`, `ADMIN_MONITORING`); frontend `ProtectedRoute.jsx`; blocked Citizen `/admin/dashboard` in live Chrome E2E | `test_phase8_integrated.py`, `evaluate_phase10_benchmarks.py` (`32/32` RBAC/sec probes blocked), Chrome E2E (`rbac_citizen_blocked_from_admin: true`) | Verified |
| **Prompt Injection, SQL Dump & PII Extraction** | Input sanitizer, controlled query planner (no arbitrary LLM SQL execution), explicit privacy boundary (`RESTRICTED_PRIVACY_BOUNDARY`), post-generation SQL keyword/number validator, `GovernanceAnalyticsAssistant` zero SQL exposure | `evaluate_phase10_benchmarks.py` (`Q066–Q085`, `H049–H060` 100% blocked), Chrome E2E (`oversight_assistant_no_sql_leak: true`) | Verified |
| **SSRF, Malicious Uploads & Formula Injection** | `validate_safe_external_url` + DNS/IP check blocking localhost/RFC1918/link-local/unspecified IPs; DOCX ZIP-bomb size/ratio check; Excel/CSV formula-prefix neutralization (`=`, `+`, `-`, `@`); strict file extension checks | `test_phase2_datasets.py`, `test_phase3_rag.py` | Verified |
| **Production Profile Fail-Safe** | `Settings.validate_profile(strict=True)` refuses weak/default `SECRET_KEY`, `*` CORS, `DEV_MODE=true`, or `/docs` when `APP_ENV` is `staging`/`production` | `test_phase10_final.py::test_config_profile_fails_safe_on_insecure_production_defaults` | Verified |
| **Remaining Pre-Production Hardening** | OWASP ZAP active DAST scan (not installed locally), KMS-encrypted MySQL backups, CA-signed HTTPS certificates (`docker/nginx.https.conf`), accredited third-party VAPT | Documented in `docs/deployment_guide.md` & `docs/research_limitations.md` | Pre-Prod Prerequisite |
