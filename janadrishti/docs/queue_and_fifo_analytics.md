# Queue Order, FIFO Deviation & Waiting-Time Analytics — Phase 7

## 1. Fair Peer Queue Grouping (`analyze_fifo_queues`)
[reconstruction.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/workflow/reconstruction.py#L417-L485) groups queued items strictly within comparable cohorts `(office_name, stage_id, priority_category)`.

## 2. Statutory Exceptions & Data Protections
- **Authorized Exclusions:** `PRIORITY`, `EMERGENCY`, and `STATUTORY_EXEMPT` cases, as well as `CITIZEN_DEPENDENT` / approved holds (`hold_type`), are excluded cleanly before comparing arrival vs start order so statutory priority handling never triggers false FIFO alarms.
- **Start Order Over Completion Order:** Compares arrival (`assignment_timestamp` or `entry_timestamp`) against `work_start_timestamp` rather than completion order, preventing false violations when simpler files finish sooner.
- **Unavailable Timestamps:** Whenever `work_start_timestamp` is absent across candidate queues, `analyze_fifo_queues()` explicitly returns `status = "INSUFFICIENT_INFORMATION"`.
