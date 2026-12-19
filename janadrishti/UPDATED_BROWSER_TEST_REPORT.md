# JANADRISHTI — Updated Browser Test Report (`v1.0.2-academic`)

**Generated:** 2026-12-10  
**Browser Binary:** Google Chrome (`/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`, headless via Playwright)  
**Isolation Environment:** Isolated demo DB (`/tmp/janadrishti_sec_e2e.db`, seeded cleanly via `scripts/reset_demo_db.py`) + FastAPI (`127.0.0.1:8019`) + Vite production build (`127.0.0.1:4179`). Active citizen DB untouched.

## 1. Account Security & Password Management Chrome Verification

- **Unique Citizen Registration (`/register`):** `register_unique_ok: true`
- **Uppercase & Whitespace Duplicate Rejection (`  ASHA.CHROME@EXAMPLE.COM  `):** `register_duplicate_409_rejected: true` (localized Kannada error alert displayed; screenshot `phase12_security_screenshots/01_register_duplicate_blocked.png`)
- **Forgot Password Honest Status Notice (`/login`):** `forgot_password_honest_notice: true` (`[data-testid="email-not-configured-notice"]` visible without fake OTPs; `02_login_forgot_honest.png`)
- **Citizen Portal Self-Service Password Change (`/citizen/profile`):** `citizen_pw_change_ok: true`, `citizen_old_token_revoked: true` (HTTP `401` on revoked JWT), `citizen_new_pw_login_ok: true` (`03_citizen_profile_pw_changed.png`)
- **Dark Mode + Urdu RTL Profile Password Compatibility (`/citizen/profile`):** `rtl_dark_profile_ok: true` (`html.dark` active, `dir="rtl"`, sticky sidebar aligned, `[data-testid="change-password-section"]` visible; `04_profile_dark_rtl_ur.png`)
- **Oversight Officer Portal Self-Service Password Change (`/oversight/profile`):** `officer_pw_change_ok: true`
- **Admin User Provisioning & Password Reset Modal (`/admin/users`):** `admin_create_user_ok: true`, `admin_reset_wrong_reauth_rejected: true`, `admin_reset_temp_cred_issued: true` (`05_admin_reset_temp_cred.png`)
- **Admin Portal Self-Service Password Change (`/admin/profile`):** `admin_pw_change_ok: true`
- **Unexpected Console Errors / PageErrors / HTTP 500s:** `0` (`console_errors: []`, `http_500s: []`, alongside `2` expected browser console entries from the negative `409` duplicate and `401` re-auth tests)

## 2. Carried-Forward Multi-Route UI, Theme & Sidebar Verification Baseline (`v1.0.1-academic`)

- **Full Route & Viewport Suite (`verify_all_43_routes_e2e.py`):** `50 / 50` portal routes/aliases verified (`overflowX: false` across desktop `1440x900`, laptop `1280x800`, tablet `768x1024`, mobile `390x844`), `25 / 25` language switch checks passed (`620 / 620` keys across all packs after `v1.0.2-academic` update), `rbac_403: true`, Light/Dark/System theme persistence, desktop sidebar collapse persistence, mobile drawer + `Escape` dismissal, and `RtiGenerator` form preservation (`form_values_preserved: true`).
