# Dwell-Time, Working-Day & Queue Timing Methodology — Phase 7

## 1. Stage Dwell Calculation (`reconstruction.py`)
- **Completed Stages (`exit_timestamp` present):**
  $$\text{Dwell Duration} = \text{exit\_timestamp} - \text{entry\_timestamp}$$
- **Open Pending Stages (`exit_timestamp` absent):**
  $$\text{Elapsed Pending Duration} = \text{reporting\_timestamp} - \text{entry\_timestamp}$$
  Open stages never fabricate a completion timestamp and are persisted separately as `PENDING_CENSORED` observations.
- **Zero-Duration Automated Steps:** Digital e-KYC or automated steps where `exit_timestamp == entry_timestamp` yield `0.0` valid days rather than being rejected as invalid.

## 2. Calendar vs Verified Karnataka Working Days
When `working_day_rule == "KARNATAKA_GOVT_WORKING_DAYS"`, `count_working_days_between()` excludes Sundays, 2nd & 4th Saturdays, and strictly `VERIFIED` entries in `holiday_calendars`. When zero verified holidays exist in the database, the journey appends an explicit `data_quality_notes` limitation instead of inventing gazetted holidays.

## 3. Assignment, Queue Wait & Active Processing Breakdown
- `assignment_wait_days = assignment_timestamp - entry_timestamp` (computed only when `assignment_timestamp` is present).
- `queue_wait_days = work_start_timestamp - assignment_timestamp` (or `entry_timestamp` if un-assigned; computed strictly when `work_start_timestamp` exists).
- `active_processing_days = (completion_timestamp or exit_timestamp) - work_start_timestamp` (strictly `None` / `"Unavailable"` when `work_start_timestamp` is absent; missing work-start timestamps are never invented).
- Hold durations separate `CITIZEN_DEPENDENT` waits from internal review holds.
