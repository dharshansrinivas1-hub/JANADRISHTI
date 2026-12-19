# Janadrishti — Backup & Disaster Recovery Specification

## 1. Implemented Tooling ([scripts/manage_backups.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/scripts/manage_backups.py))
- **Consistent Snapshot Capture:** Uses SQLite's native online `sqlite3.Connection.backup()` API so consistent backups can be captured safely without corrupting active WAL/journal transactions.
- **Integrity & Checksum Verification:** Computes SHA-256 checksums, runs `PRAGMA integrity_check`, counts rows across all `46` database tables, and executes an automated **non-destructive test restore** into an isolated temporary database file on every backup run.
- **Manifest Auditing:** Appends verified backup metadata to `backups/manifest.json`.
- **Retention Guardrails:** Rotates only automated backups (`janadrishti_auto_*.db`, configurable `--keep-auto`, default `10`) while **permanently preserving milestone snapshots** (`janadrishti_baseline_*` and `janadrishti_pre_phase*`).

## 2. Verified Phase 10 Backup Execution
- **Pre-Phase-10 Baseline Snapshot:** `backups/janadrishti_pre_phase10_2026-12-09.db` (`1,912,832` bytes, SHA-256 `a6bdfc131b350813f05b3518e7c64578c0029c1e5fc31be3f753165cf92124a1`).
- **Verified Online Backup & Restore Drill (`2026-12-09T11:41:16Z`):** `backups/janadrishti_phase10_verified_20261209T114116Z.db` (`1,912,832` bytes, SHA-256 `2c838b7eb57cd0177045070ea4fa713e23454b6ee88fb1b9901757a1e3a8d462`, `integrity_check: ok`, `table_count: 46`, `non_destructive_restore_verified: true`).

## 3. Operational Recovery Objectives (Proposed Production Targets)
| Scenario | Proposed RPO Target | Proposed RTO Target | Recovery Mechanism |
|---|---|---|---|
| **Single-Host Accidental Write / Schema Rollback** | <= 24 hours (daily automated cron backup) | <= 15 minutes | Restore verified snapshot + Alembic `downgrade`/`upgrade` |
| **MySQL Primary Node Loss (Production Deployment)** | <= 1 hour (binary log / scheduled snapshot) | <= 30 minutes | Provision `mysql:8.0` container, apply `008` schema, restore dump + SHA-256 verify |
| **External Gemini API Outage** | 0 data loss (stateless LLM calls) | Immediate (< 200 ms) | Automatic jittered retry, circuit breaker `OPEN`, deterministic Sakala/RAG/Analytics fallback |

> **Encryption Honest Limitation:** Local macOS prototype SQLite backups inside `backups/` are stored unencrypted on FileVault-protected developer storage. Encrypted backup archives (e.g., KMS-managed AES-256/GPG envelope encryption) and strict `0700`/`0600` POSIX permissions are **required deployment prerequisites** before production rollout.
