# Citizen Workflow Evaluation & Verification Report (Phase 4)

**Dataset:** `backend/tests/data/phase4_synthetic_scenarios.json` (`SYNTHETIC_DEMONSTRATION`)  
**Automated Test Suites:** `backend/tests/test_phase4_citizen.py`, `frontend/src/tests/app.test.jsx`  

## 1. Synthetic Demonstration Scenarios Verified

All 10 scenarios are strictly labeled `SYNTHETIC_DEMONSTRATION` to prevent mixing with official government records:
- **SCN-01:** Overdue verified `Income Certificate` (`REV-INCOME`, 7 working days) -> routes to `SAKALA_APPEAL`.
- **SCN-02:** Unlisted municipal service -> returns `Insufficient information` (no invented 15-day rule) and routes to `IPGRS`.
- **SCN-03:** Unexplained rejection of `Caste Certificate` (`REV-CASTE`) -> routes to `IPGRS` with `RTI` alternative.
- **SCN-04:** Citizen requesting file movement / inspecting officer -> routes to `RTI` (strictly distinct from complaint workflow).
- **SCN-05:** Simple delay without prior escalation history -> excludes `LOKAYUKTA`.
- **SCN-06:** Persistent maladministration + prior grievance history (`previous_grievances_count >= 1`) -> `LOKAYUKTA`.
- **SCN-07:** Leap-year (`2024-02-26` to `2024-03-04`) historical completed check -> freezes delay at `actual_completion_date`.
- **SCN-08:** Kannada problem input (`ನನ್ನ ಜಾತಿ ಪ್ರಮಾಣಪತ್ರ ಅರ್ಜಿ...`) -> cross-language drafting + Unicode exports (`PDF`, `DOCX`, `TXT`).
- **SCN-09:** Gazette Republic Day (`2026-01-26`) staged as `PENDING_VERIFICATION` and promoted to `VERIFIED` -> excludes verified holiday while ignoring unverified holidays.
- **SCN-10:** RTI 30-day deadline calculation (`2026-01-01` -> `2026-01-31`) & Section 19(1) First Appeal trigger.

## 2. Observed Behavioral Outcomes

- **No Unsupported 15-Day Assumptions:** Verified across both unit and API levels.
- **DPDP Record-Level Isolation:** Citizens with active general analytics consent can still save `is_anonymized_consented = False` private drafts without exposure to oversight monitoring; withdrawing consent detaches `consent_id` and disables analytics sharing.
- **IDOR & Portal Separation:** Cross-citizen edits/deletes return `404`/`403`; Admin/Oversight users receive `403` on citizen dashboard summaries, reminders, and drafts.
- **Live Notification Channel Discipline:** `citizen_reminders` remains `in_app_only` without claiming external SMS or email delivery.
