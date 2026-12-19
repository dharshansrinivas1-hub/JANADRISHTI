# Personal-Data Inventory — Janadrishti

| Data Category | Fields Collected | Storage Location | Authorized Roles | External Processing | Retention / Deletion | Processing Basis |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Registration & Login | `name`, `email`, `bcrypt` password hash, `role`, `language_preference` | `users` | Account owner, Admin (no plaintext passwords) | None | Until account deletion request | Account authentication |
| Application Tracking | `application_number`, `gsc_number`, `service_name`, `submission_date`, status | `service_applications` | Owner citizen only | None | Citizen-managed | Requested Sakala tracking |
| Grievance Drafts | `subject`, `grievance_text`, `generated_complaint`, optional consent flag | `grievances` | Owner citizen; anonymized category aggregates only if consented | Optional Gemini drafting (PII-minimized) | 180d draft policy / citizen delete | Citizen request / optional consent |
| RTI Drafts | `applicant_name`, `public_authority`, `generated_rti`, `department` | `rti_requests` | Owner citizen; aggregate counts only | Optional Gemini drafting | Citizen-managed | Citizen request |
| Chat Conversations | `conversation_id`, prompt/response text, `language` | `conversations`, `conversation_messages` | Owner citizen only | Optional Gemini synthesis | 90d policy / immediate citizen delete | Citizen interaction |
| Consent Records | `user_id`, `purpose`, `consent_version`, `granted`, timestamps | `consent_records` | Owner citizen, Admin audit | None | Retained for consent proof | Consent governance |
| Privacy Requests | `request_uuid`, `request_type`, `status`, timestamps | `privacy_requests` | Owner citizen, Admin | None | Retained for request audit | Rights fulfillment |
| Voice Audio / Transcripts | Ephemeral browser mic stream; user-edited text transcript | **Zero server audio storage** | Browser-local until submitted as text | Browser vendor speech engine (disclosed) | 0 days (not stored) | Explicit per-session voice notice |
| Dataset Imports & Workflow Telemetry | Pseudonymous `file_ref_pseudo`, timestamps, stage IDs, office codes | `dataset_imports`, `service_transactions`, `workflow_events` | Admin (import metadata), Cleared Oversight (`Module C`) | **Blocked** for `AUTHORIZED_INTERNAL_GOVERNMENT` | 14d staging / policy-governed | Authorized oversight / synthetic |
| Audit Logs & Reports | `user_id`, action code, timestamps, report metadata (no PII/passwords) | `audit_logs`, `governance_reports`, `security_incidents` | Admin / Oversight | None | 365d archive | Security & accountability |
