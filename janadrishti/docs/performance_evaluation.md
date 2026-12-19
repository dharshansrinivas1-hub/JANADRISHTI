# Controlled Local Performance Evaluation

Measured via `scripts/evaluate_phase9_suite.py` on Apple Silicon macOS (SQLite backend, local Python 3.13.5 `.venv`, deterministic offline execution):

| Operation / Endpoint Path | Sample Runs | Median Latency (ms) | P95 Latency (ms) | Notes |
| :--- | :---: | :---: | :---: | :--- |
| Language & Mixed-Script Detection (`detect_language`) | 15 | **0.01 ms** | **0.01 ms** | Pure regex/token engine |
| Sakala Deterministic Deadline Engine | 15 | **0.11 ms** | **3.17 ms** | `Asia/Kolkata` calendar math |
| Grievance 5-Mechanism Router | 15 | **6.32 ms** | **27.37 ms** | Entity extraction + scoring |
| Hybrid Verified RAG Retrieval (BM25 + Local Semantic RRF) | 15 | **24.78 ms** | **25.35 ms** | Over verified KB chunks |
| Cross-Module Integrated Assessment (Modules A + B + C) | 10 | **125.74 ms** | **203.08 ms** | Full 12-office synthetic cohort |
| Governance Assistant End-to-End (Deterministic Path) | 20 | **190.06 ms** | **456.61 ms** | Query plan + evidence + validator |
| Security / RBAC Rejection Path | 20 | **0.01 ms** | **111.02 ms** | Fast authorization short-circuit |
| Multilingual DOCX Generation (15 scripts) | 15 | **8.98 ms** | — | `python-docx` BiDi XML |
| Multilingual PDF Generation (15 scripts) | 15 | **260.21 ms** | — | `fpdf2` + HarfBuzz OpenType shaping |

## Resource Protections
- FastAPI request body limit enforced at `2 MB` (`413 Payload Too Large` in `main.py`).
- Rate limiting (`enforce_rate_limit`) applied across auth, assistant, governance, and privacy routes.
- Gemini circuit breaker (`OPEN` after 3 consecutive provider failures, 30s cooldown) prevents slow external timeouts from blocking citizen workflows.
