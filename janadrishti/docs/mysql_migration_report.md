# Janadrishti — MySQL Migration Readiness, Execution Checklist & Rollback Report

## 1. Executive Summary
- **Active Runtime Engine (Current):** SQLite (`backend/janadrishti.db`) — **preserved untouched** as required (`no live cutover performed without explicit user approval`).
- **ORM Schema Audited:** **46 relational tables**, **51 foreign keys**, **147 indexes**, **754 columns**.
- **Migration Readiness Status:** `COMPATIBLE_AND_STAGED` (SQLAlchemy + Alembic `008_phase9_privacy_security (head)` + `scripts/migrate_sqlite_to_mysql.py --dry-run` verified).
- **Local MySQL Detection:** `mysqld` observed listening on TCP `:3306`; credentials / dedicated application DB (`janadrishti`) not provisioned for automated cutover in this session without explicit operator configuration.

## 2. Dry-Run Verification Output
Command executed:
```bash
cd backend && PYTHONPATH=. ../.venv/bin/python ../scripts/migrate_sqlite_to_mysql.py --dry-run
```
Observed output:
```text
008_phase9_privacy_security (head)
[compat] ORM tables=46 FKs=51 indexes=147 compatible=True
[dry-run] Source SQLite: sqlite:////Users/darshansrinivas/Desktop/Main/janadrishti/backend/janadrishti.db
[dry-run] MySQL migration script ready. Pass --target-mysql or set MYSQL_DATABASE_URL to execute live transfer.
```

## 3. MySQL `utf8mb4` Compatibility Checklist
- **Character Encoding & Kannada Support:** All tables use SQLAlchemy `String`/`Text` mapped to MySQL `utf8mb4` (`utf8mb4_unicode_ci` collation configured in `docker-compose.prod.yml` and `migrate_sqlite_to_mysql.py`) to preserve Kannada (`kn`), Devanagari, Urdu/Kashmiri RTL, Tulu, Kodava, and 25 supported locales without surrogate truncation.
- **Primary Keys & Cascades:** 46/46 tables have explicit primary keys (`autoincrement=True` integer keys or UUID/string keys); foreign-key cascades verified via SQLAlchemy metadata inspection.
- **Least-Privilege Provisioning Template (For Cutover Approval):**
  ```sql
  CREATE DATABASE janadrishti CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
  CREATE USER 'janadrishti_app'@'localhost' IDENTIFIED BY '<STRONG_RANDOM_SECRET>';
  GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES ON janadrishti.* TO 'janadrishti_app'@'localhost';
  FLUSH PRIVILEGES;
  ```

## 4. Controlled Cutover & Rollback Procedure
1. **Pre-Cutover Freeze & Backup:** Stop backend via `./Stop_Janadrishti.command`; run `python scripts/manage_backups.py --tag pre_mysql_cutover` and confirm `integrity_check: ok` and `non_destructive_restore_verified: true`.
2. **Execute Migration:** Export `MYSQL_DATABASE_URL="mysql+pymysql://janadrishti_app:<SECRET>@localhost:3306/janadrishti?charset=utf8mb4"` and run `python scripts/migrate_sqlite_to_mysql.py`.
3. **Post-Migration Reconciliation:** Verify exact table counts (`46`), row counts across `users`, `grievances`, `rti_requests`, `consent_records`, `knowledge_documents`, `ml_model_registry`, `workflow_events`, `governance_assessments`, and `audit_logs`, plus bcrypt login verification across Citizen/Oversight/Admin roles.
4. **Update Runtime Config:** Point `backend/.env` `DATABASE_URL` to MySQL, retain original `backend/janadrishti.db` read-only in `backups/` for 30 days (prevent accidental dual-writes by moving or renaming stale local SQLite copy once MySQL is confirmed), and run `./Restart_Janadrishti.command`.
5. **Rollback (< 5 min RTO):** Stop backend, restore `DATABASE_URL=sqlite:///./janadrishti.db` in `backend/.env`, restore verified pre-cutover SQLite snapshot if any writes occurred, and restart backend.
