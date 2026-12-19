# Security Architecture — Janadrishti

## Defense-in-Depth Controls
1. **Authentication & Session Hygiene:** Bcrypt password hashing, password complexity policy, brute-force login throttle (`429`), JWT `jti` revocation on `/api/auth/logout`, `token_valid_after_ts` pre-rotation invalidation, and zero demo credentials in UI or locale bundles.
2. **Server-Side RBAC & Object-Level Authorization:** Enforced on every protected FastAPI dependency (`get_citizen_user`, `get_oversight_user`, `get_admin_user`, `get_file_analytics_user`) plus `backend/app/governance/authorization.py` (`PUBLIC_CITIZEN`, `OVERSIGHT_STANDARD`, `OVERSIGHT_MODULE_C`, `ADMIN_MONITORING`).
3. **API & Input Security:** Parameterized SQLAlchemy ORM queries, `2 MB` payload cap, sensitive path probe blocker (`.env`, `.git`, `.py`, `.db`, `.sql`, `..` -> `403`), SSRF URL validation for webpage imports, CSV formula-injection neutralization, and strict CORS allowlist (no wildcard `*` with credentials).
4. **Browser Headers & Build Hardening:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, CSP, `Cache-Control: no-store` on sensitive paths, Vite `sourcemap: false`, and `DEV_MODE=false` disabling public `/docs` and `/openapi.json`.
5. **Database & Backup Security:** SQLite backups verified via `PRAGMA integrity_check` (`backups/janadrishti_pre_phase9_2026-12-09.db`). *Honest Note: Local SQLite files and backups are NOT encrypted at rest in this development environment; filesystem encryption/KMS + HTTPS/TLS are required for production.*
