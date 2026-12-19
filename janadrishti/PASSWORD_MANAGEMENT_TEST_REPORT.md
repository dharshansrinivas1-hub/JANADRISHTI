# JANADRISHTI — Password Management & Security Test Report (`v1.0.2-academic`)

**Generated:** 2026-12-10  
**Executed Automated Suites (After Final Edits):**
- Backend `pytest -q` (`backend/tests/`): **`100 passed`**, 0 failures (`108.67s`, `268` Python `datetime.utcnow()` deprecation warnings in pre-existing Phase 8 module).
- Dedicated Security & Password Suite ([test_account_security_and_password.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/tests/test_account_security_and_password.py)): Included in the `100 passed` run above.
- Frontend `npm run lint`: **`0` errors** (`8` warnings in pre-existing unused variables / mixed helper exports).
- Frontend Vitest (`npm test -- --run`): **`32 passed (32)`**, 0 failures (`1.65s`, covering `620 / 620` keys across all `25` language packs).

## 1. Scenario Coverage Matrix (Task 10)

| # | Scenario Verified | Test Location | Observed Result |
|---:|---|---|---|
| 1 | Unique email registration succeeds (normalized) | `test_account_security_and_password.py`, `verify_security_and_password_e2e.py` | Passed (`200`, lowercase trimmed stored) |
| 2 | Exact duplicate email rejected | `test_account_security_and_password.py` | Passed (`HTTP 409`) |
| 3 | Uppercase email duplicate rejected | `test_account_security_and_password.py`, `verify_security_and_password_e2e.py` | Passed (`HTTP 409` + localized banner) |
| 4 | Whitespace email duplicate rejected | `test_account_security_and_password.py`, `verify_security_and_password_e2e.py` | Passed (`HTTP 409`) |
| 5 | Concurrent duplicate registrations rejected cleanly | `test_account_security_and_password.py` (`ThreadPoolExecutor(max_workers=4)`) | Passed (`1` HTTP `200`, `3` HTTP `409`, `0` 500s) |
| 6 | Duplicate accounts across roles rejected | `test_account_security_and_password.py` | Passed (`HTTP 409`, public `role` tampering ignored) |
| 7 | Different users with identical names allowed | `test_account_security_and_password.py` | Passed (2 users named `"Darshan S"` registered) |
| 8 | Incorrect current password rejected + rate-limited | `test_account_security_and_password.py` | Passed (`400` x5, `429` on 6th attempt) |
| 9 | Weak/compromised demo passwords & long passphrase truncation prevented | `test_account_security_and_password.py` | Passed (`422` on weak/compromised; `78+` char passphrases distinct) |
| 10 | Password confirmation mismatch blocked in UI | `app.test.jsx` (`CitizenProfile`), Chrome E2E | Passed (`update-password-btn` disabled on mismatch) |
| 11–13 | Valid change succeeds; old password fails; new password works | `test_account_security_and_password.py`, Chrome E2E | Passed across Citizen, Officer, Admin |
| 14 | Previously issued tokens across sessions/devices revoked | `test_account_security_and_password.py`, Chrome E2E | Passed (`HTTP 401` on old tokens) |
| 15 | Unauthenticated password change rejected | `test_account_security_and_password.py` | Passed (`HTTP 401`) |
| 16 | Cross-account tampering (`user_id` body injection) rejected | `test_account_security_and_password.py` | Passed (`HTTP 422`) |
| 17 | Passwords, `$jdb2$` hashes, & tokens omitted from API & audit logs | `test_account_security_and_password.py` | Passed |
| 18–20 | Citizen, Oversight Officer, & Admin self-service password change | `test_account_security_and_password.py`, Chrome E2E (`/citizen/profile`, `/oversight/profile`, `/admin/profile`) | Passed across all 3 portals |
| 21 | Existing records & foreign keys preserved | `test_account_security_and_password.py` | Passed (`Grievance`, `RtiRequest`, `Conversation` intact) |
| 22 | Light/Dark theme + Kannada + Urdu RTL UI compatibility | `verify_security_and_password_e2e.py` (`04_profile_dark_rtl_ur.png`) | Passed (`rtl_dark_profile_ok: true`) |
| 23 | Reset tokens single-use, hashed in DB, expired/reused rejected | `test_account_security_and_password.py` | Passed |

## 2. Honest Configuration & Recovery Limitation

- **Email Delivery (`SMTP_HOST` / `SMTP_FROM`):** Outbound SMTP is not configured in the local `.env`; therefore `POST /api/auth/forgot-password` returns a truthful, non-enumerating status (`email_delivery_configured: false`) and does not claim emails are sent. Email transmission paths will activate once SMTP environment credentials are supplied.
