# Sakala Deterministic Deadline Engine & Holiday Calendar Governance

**File:** `backend/app/services/sakala_checker.py`  
**Timezone:** `Asia/Kolkata` (`ist_today()`)  

## 1. Zero Unsupported Assumptions Policy

- Unknown or unverified services return `status = "Insufficient information"` with `rule_verified = False` and `sla_days = None`.
- Janadrishti never assumes a default 15-day statutory SLA when a verified rule is missing.
- Estimated delay compensation (`Rs 20/day`, `max Rs 500` where verified under the Karnataka Sakala Services Act, 2011) is always labeled **indicative estimation** — never represented as an approved government payout.

## 2. Day-Counting Rules

1. **Calendar Days (`day_basis = "calendar_days"`):** Counts consecutive calendar days after submission date across month-end, year-end, and leap-year (`Feb 29`) boundaries.
2. **Working Days (`day_basis = "working_days_mon_sat"`):** Excludes Sundays and `VERIFIED` public holidays from `holiday_calendars`. Saturdays are counted as working days unless a service rule sets `exclude_second_fourth_saturday = True`.
3. **Completed vs Pending Applications:** When `is_completed = True` or `actual_completion_date` is supplied, delay calculation freezes on `actual_completion_date`, separating `historical_delay_days` from active `overdue_days = 0`.
4. **Verified Extensions:** Optional `verified_extension_days` are applied only when paired with a non-empty `extension_reference`.

## 3. Government Holiday Calendar Governance

- Table: `holiday_calendars` (`holiday_id`, `holiday_date`, `holiday_name`, `applicable_year`, `state_or_region`, `holiday_classification`, `official_notification_ref`, `verification_status`, `effective_date`, `last_verified_date`).
- **Admin Import (`POST /api/admin/holidays/import`):** Stages entries strictly in `PENDING_VERIFICATION` status.
- **Admin Review (`PATCH /api/admin/holidays/{holiday_id}/status`):** Transitions entries to `VERIFIED`, `REJECTED`, or `ARCHIVED`.
- **Citizen Evaluation:** `load_verified_holidays()` loads only `VERIFIED` entries matching `Karnataka` or the selected region. If no verified holidays exist for the spanned years, `holiday_calendar_verified` is `False` and `holiday_uncertainty_note` explains the limitation.

## 4. Compensation Assessment Outcomes

- `Potential eligibility`: Verified rate/cap exists, overdue days > 0, and holiday calendar is verified.
- `Requires official determination`: Delayed service lacks a verified daily compensation rate in local rules, or holiday calendar is unverified.
- `Not eligible under the verified rule`: Zero overdue days (`overdue_days <= 0`).
- `Insufficient information`: Unverified service rule or missing/invalid dates.
