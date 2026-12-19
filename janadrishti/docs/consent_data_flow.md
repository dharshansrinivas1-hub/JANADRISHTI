# DPDP Act Compliance & Citizen Consent Data Flow (Phase 4)

## 1. Record-Level Privacy & Consent Principles

Janadrishti separates citizen private drafting from Module B transparency analytics through explicit opt-in consent (`ConsentRecord`) under the Digital Personal Data Protection (DPDP) framework.

```text
Citizen Saves Draft (ComplaintGenerator / POST /api/grievances)
  ├── is_anonymized_consented == False
  │     ├── Stored privately in `grievances` (consent_id = NULL)
  │     ├── Excluded from Oversight Grievance Monitoring (`403` for Admin)
  │     └── Visible ONLY to owning `user_id`
  │
  └── is_anonymized_consented == True
        ├── Linked to active `ConsentRecord` (`purpose = MODULE_B_ANONYMIZED_ANALYTICS`)
        ├── PII stripped via `anonymize_citizen_text()` before anonymized storage
        └── Visible as anonymized aggregate (`ANON-GRV-xxxx`) in Module B
```

## 2. Consent Withdrawal Semantics

When a citizen revokes consent (`POST /api/citizen/consent` with `granted: false`):
1. `ConsentRecord.granted` updates to `False` with `withdrawn_at` timestamp (`datasets.py`).
2. Linked `Grievance` rows for that citizen have `consent_id` cleared to `None` and `is_anonymized_consented` reset to `False`.
3. Future oversight analytics monitoring queries automatically exclude those withdrawn records.
4. Deleting or archiving private drafts does not leak citizen PII into audit logs (`AuditLog` logs only `user_id` and record ID actions).

## 3. Role & Object-Level Access Control Matrix

| Resource | Citizen Owner | Other Citizen | Oversight Officer | Admin |
|---|---|---|---|---|
| Private Drafts (`grievances`, `rti_requests`) | Read / Update / Delete | HTTP 404 | HTTP 403 (Monitoring reads anonymized consented only) | HTTP 403 |
| Tracked Applications (`service_applications`) | Read / Create / Update | HTTP 404 | HTTP 403 | HTTP 403 |
| In-App Reminders (`citizen_reminders`) | Read / Create / Complete / Dismiss | HTTP 404 | HTTP 403 | HTTP 403 |
| Holiday Calendar Verification (`/api/admin/holidays*`) | Read Verified Only (`/api/citizen/sakala/holidays`) | Read Verified Only | N/A | Import & Verify/Reject |
