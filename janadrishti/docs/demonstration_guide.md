# Janadrishti — Academic Demonstration & Viva Walkthrough Guide

**Disclaimer:** All office risk rankings, file-movement logs, complaint clusters, and anomaly findings shown in the demonstration dataset use strictly labeled **synthetic demonstration data** (`SYNTHETIC_DEMONSTRATION`, 12 fictional offices) unless explicitly verified Citizen or Admin KB records are inspected.

## 1. Safe Isolated Demo Database Setup (Never Resets Active Live DB)
```bash
cd /Users/darshansrinivas/Desktop/Main/janadrishti
DEMO_RESET_PASSPHRASE="ChooseStrongDemoPass#2026" .venv/bin/python scripts/reset_demo_db.py
```
`scripts/reset_demo_db.py` creates `backups/janadrishti_demo_showcase.db` and refuses to overwrite active `backend/janadrishti.db`. Standard showcase launches via `./Run_Janadrishti.command` (`http://127.0.0.1:5173`).

## 2. Walkthrough A — Citizen Portal (`Module A`)
1. Sign in as a **Citizen** (redirects strictly to `/citizen/dashboard`) and open in **Kannada (`kn`)**.
2. Switch language or keep Kannada -> navigate to **Citizen AI Assistant** (`/citizen/assistant`).
3. Ask: *"Income certificate apply madbeku"* -> note verified `[CITE-1]` RAG retrieval (`CATALOG-REV-INCOME`), `7` working days Sakala rule, and verified **Nadakacheri / Seva Sindhu** portal action.
4. Navigate to **Sakala Deadline Checker** (`/citizen/sakala-checker`): select `Issue of Income Certificate` + date > 10 days ago -> observe deterministic `Deadline exceeded` status, overdue working-day count, `Rs 20/day` statutory ceiling notice (requiring official verification where holiday calendar is incomplete), and click **Generate Complaint**.
5. On **Complaint Generator** (`/citizen/complaint-generator`), choose complaint or switch to **RTI Draft Generator** (`Section 6(1)` / `First Appeal Section 19(1)`), pick an independent document language (e.g., Kannada or Marathi), download **PDF** and **DOCX**.
6. Open **Profile & Privacy Dashboard** (`/citizen/profile`) to show optional analytics consent toggle (separate from mandatory service usage) and JSON export.

## 3. Walkthrough B — Oversight Officer Portal (`Modules B & C`)
1. Sign in as an authorized **Oversight Officer** (redirects to `/oversight/dashboard`).
2. Select reporting period `2026-Q4` and scope `Synthetic Demo Data` -> inspect **100% 3-Module Evidence Coverage**, `2026-Q3 -> 2026-Q4` Delta, and `PROPOSED`-first **Governance Interventions**.
3. Open **Transparency Index** (`/oversight/transparency-index`) to show the 5 weighted indicators (`30%` Delay Breach, `25%` Complaint Density, `15%` RTI Transparency Share, `15%` Digitization Gap, `15%` Processing Variance) and run live weight sensitivity sliders.
4. Open **Complaint Patterns** (`/oversight/complaint-patterns`) and **Anomaly Intelligence** (`/oversight/anomaly-intelligence`) to demonstrate calibrated complaint classification (`LinearSVC`), KMeans clustering (`6` clusters), and statistical IQR/IsolationForest screening (`not` corruption judgment).
5. Open **Bottleneck Detection** (`/oversight/bottlenecks`) (Module C) to show raw-event reconstructed `RI_INSPECTION` bottlenecks in `Khata Transfer` (`median 6.35d`, `P90 23.33d`), noting association vs causation cleanly.
6. Open **Governance Analytics Assistant** (`/oversight/analytics-assistant`), run *"Analyze anonymized complaint patterns"*, and verify privacy-protected narrative output (`0` raw SQL queries, `0` citizen PII).

## 4. Walkthrough C — System Admin Portal (`Governance & Security`)
1. Sign in as **System Admin** (`/admin/dashboard`): note the explicit isolation banner confirming private citizen drafts and Module C desk steps are hidden.
2. Open **Data Source Management**: upload a sample CSV -> view **Staging Preview** (`PREVIEW_READY` + formula-injection/PII redaction check) -> confirm/reject cleanly.
3. Open **Knowledge Base Management**: test hybrid retrieval on a Sakala query (`Income certificate apply madbeku`) vs out-of-domain abstention (`Martian land registration fee` -> `0` hits).
4. Inspect **ML Model Registry** (`SHA-256` signed `joblib` artifacts), **Privacy & Retention Dry-Run**, and **System Audit Logs**.
