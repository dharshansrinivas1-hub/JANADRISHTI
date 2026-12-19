# Security Incident Response Procedure

## Incident Lifecycle (`security_incidents` table & `/api/privacy/admin/incidents`)
1. **Detection & Triage:** Monitor `audit_logs` (failed login bursts `429`, unauthorized `403` spikes, consent withdrawals, model activation events) and `/api/privacy/admin/ai-resilience`. Log verified incidents via `POST /api/privacy/admin/incidents` (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`).
2. **Containment:**
   - Credential compromise: rotate affected password via `scripts/manage_accounts.py` (automatically updates `token_valid_after_ts` to invalidate prior JWTs) and revoke active tokens.
   - API key exposure: revoke compromised `GEMINI_API_KEY` in Google AI Studio, update `backend/.env`, and run `./Restart_Janadrishti.command`.
   - Compromised ML artifact: roll back immediately via `/api/ml/models/{id}/rollback` (`MLModelRegistry` SHA-256 verification).
3. **Investigation & Recovery:** Inspect `audit_logs`, preserve isolated SQLite/MySQL snapshots, validate restoration via `PRAGMA integrity_check` / Alembic parity checks, and re-run security regression tests (`pytest`).
4. **Notification Review:** Assess personal-data impact with institutional legal/privacy officers. *Note: Statutory breach-notification timelines under applicable Indian law/rules must be confirmed by institutional legal counsel before public deployment; no unverified statutory timelines are invented here.*
