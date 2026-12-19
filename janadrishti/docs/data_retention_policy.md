# Configurable Data Retention & Dry-Run Deletion Policy

Stored in `retention_policies` (`GET /api/privacy/admin/retention-policies`) and evaluated non-destructively via `POST /api/privacy/admin/retention-dry-run` (`auto_delete_enabled = False` by default during development).

| Category Code | Retention Window | Deletion / Archival Method | Policy Basis (Internal Engineering Policy) |
| :--- | :---: | :--- | :--- |
| `VOICE_RECORDINGS` | **0 days** | `NOT_STORED_EPHEMERAL_MEMORY` | Zero raw audio storage on server |
| `EXPIRED_SESSIONS` | **1 day** | `MEMORY_EVICTION` | Ephemeral assistant filter cache |
| `REVOKED_TOKENS` | **7 days** | `PURGE_PAST_JWT_EXPIRY` | Purged after original JWT expiry passes |
| `TEMP_UPLOADS` | **14 days** | `PURGE_STAGED_FILES` | Short-lived dataset staging buffer |
| `CONVERSATION_HISTORY` | **90 days** | `CASCADE_DELETE_MESSAGES` | Immediate citizen deletion also supported |
| `DATABASE_BACKUPS` | **90 days** | `MANUAL_OPERATOR_ROTATION` | Local migration recovery checkpoints |
| `PRIVATE_DRAFTS` | **180 days** | `CITIZEN_DELETE_OR_EXPIRE_DRAFT` | Unsubmitted drafts; citizen-deletable anytime |
| `GENERATED_REPORTS` | **365 days** | `METADATA_ARCHIVE` | Oversight export auditability |
| `AUDIT_LOGS` | **365 days** | `ARCHIVE_NO_PII` | Security accountability without citizen narratives |
| `SYNTHETIC_DATASETS` | **365 days** | `ADMIN_EXPLICIT_RESET` | Reproducible academic benchmark fixtures |
| `SUPERSEDED_KB_DOCS` | **730 days** | `ARCHIVE_EXCLUDED_FROM_RAG` | Historical legal traceability; excluded from active RAG |

*Note: Retention durations reflect prototype data-minimization decisions rather than claimed statutory mandates; institutional legal review is required before public deployment.*
