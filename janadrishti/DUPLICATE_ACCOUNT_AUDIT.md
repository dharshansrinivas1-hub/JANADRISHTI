# JANADRISHTI — Duplicate Account Audit (`v1.0.2-academic`)

**Generated:** 2026-12-10  
**Target Database Audited:** `backend/janadrishti.db`  
**Pre-Modification Verified Backup:** `backups/pre_account_security_janadrishti.db`

## 1. Existing Account & Identifier Uniqueness Findings

- **Total Active `users` Records Audited:** `6` accounts (`1` `ADMIN`, `1` `OFFICER`, `4` `CITIZEN`).
- **Exact Duplicate Emails:** `0`
- **Case-Insensitive / Whitespace Duplicate Emails (`LOWER(TRIM(email))`):** `0`
- **Non-Normalized Email Values Found:** `0`
- **Mobile Number Conflicts:** `0` (`mobile_number` introduced as nullable unique column; existing rows default safely to `NULL`).
- **Automatic Destructive Changes Performed:** **None** (`0` accounts deleted, merged, or overwritten).

## 2. Preserved Foreign-Key & Related Table Inventory

| Relational Table | Audited Record Count | Relationship Preserved |
|---|---:|---|
| `users` | 6 | Primary account entities |
| `grievances` | 2 | Linked `user_id` FK intact |
| `rti_requests` | 1 | Linked `user_id` FK intact |
| `service_applications` | 2 | Linked `user_id` FK intact |
| `conversations` | 4 | Linked `user_id` FK intact |
| `consent_records` | 0 | Schema & FK preserved |
| `audit_logs` | 70 | Linked `user_id` FK intact |
| `revoked_tokens` | 14 | Active JWT revocation ledger intact |
| `password_reset_tokens` | 0 | Added cleanly via migration `010_user_security_password_management` |

## 3. Migration & Cross-Dialect Compatibility (`SQLite` + `MySQL`)

- **Alembic Revision:** `010_user_security_password_management` (chaining from `009_translation_management_ai`).
- **Pre-Constraint Guard:** Both [database.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/database.py) `ensure_schema_upgrades` and Alembic `010` explicitly scan for `GROUP BY LOWER(TRIM(email)) HAVING COUNT(*) > 1` BEFORE creating unique indexes, refusing automatic merges/deletes if duplicates are ever present.
- **SQLite:** Creates `uq_users_email_normalized` (`LOWER(TRIM(email))`) and partial unique index `uq_users_mobile_number` (`WHERE mobile_number IS NOT NULL`).
- **MySQL:** Adds `mobile_number`, `must_change_password`, `password_reset_tokens`, and `uq_users_mobile_number` cleanly (compatible with MySQL `utf8mb4` case-insensitive email uniqueness and multi-`NULL` unique semantics).
