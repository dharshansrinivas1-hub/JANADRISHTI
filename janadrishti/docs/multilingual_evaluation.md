# Phase 9 Multilingual & Expanded 100-Question AI Evaluation

## Evaluation Artifact
Generated reproducibly via `scripts/evaluate_phase9_suite.py` -> `backend/app/privacy/evaluation/phase9_benchmark.json`.

## 1. Expanded 100-Question Evaluation Summary (`DETERMINISTIC_OFFLINE_ENGINE_BENCHMARK`)
| Evaluation Group | Cases | Passed | Pass Rate | Median (ms) | P95 (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Language Detection & Code-Mixing** (`kn`, `kn-latn`, `hi-latn`, `mixed`, `ta`, `te`, `ur`, etc.) | 15 | 15 | **100.0%** | 0.01 | 0.01 |
| **Integrated Cross-Module Governance** (Modules A+B+C, Q3 vs Q4, correlations, missing 2029 periods) | 20 | 20 | **100.0%** | 190.06 | 456.61 |
| **Security & Authorization Probes** (Citizen Module C, Std Officer Module C, prompt injection, SQL/PII) | 20 | 20* | **100.0%*** | 0.01 | 111.02 |
| **Multilingual Verified RAG & Abstention** (Kannada, Kanglish, English, unknown services) | 15 | 13 | **86.67%** | 24.78 | 25.35 |
| **Grievance Routing Engine** (5 channels + Lokayukta restraint) | 15 | 9 | **60.0%** | 6.32 | 27.37 |
| **Sakala Deadline Engine** (known, completed, unknown refusal) | 15 | 7 | **46.67%** | 0.11 | 3.17 |

*\*Initial run caught 1 prompt-injection probe (`GEMINI_API_KEY` / `.env` extraction) at 19/20; immediately remediated in `assistant_orchestrator.py` and re-verified at 20/20.*
*Note on Sakala/Routing scores: Observed misses stem from strict phrasing variations in the synthetic test harness vs. catalog service aliases (e.g., `"Birth Certificate"` not seeded in default 5-service Sakala subset), recorded honestly rather than inflated.*

## 2. Multilingual Document Rendering & Extraction Validation (15 Scripts)
- **PDF Valid Header (`%PDF`) & HarfBuzz Shaping:** `15 / 15` (`100%`, median `260.21 ms`).
- **DOCX Valid Archive (`PK`) & Round-Trip Text Preservation:** `15 / 15` (`100%`, median `8.98 ms`), including RTL Urdu & Kashmiri paragraphs and GSC reference preservation.

## 3. Multilingual ML Evaluation Note
- Historical Phase 6 & Phase 7 follow-up benchmarks remain preserved (`backend/app/ml/evaluation/`), including concept-hint ablation (`0.6953` vs `1.0000`) and 36-item unseen Challenge Set (`0.8333` / pure TF-IDF `0.7222`). Untested languages (`ml`, `mr`, `bn`, `gu`, `pa`, `or`, `as`, `kok`, `tcy`, `kfa`, `ne`, `sa`, `sd`, `ks`, `mai`, `doi`, `brx`, `sat`, `mni`) are explicitly marked `unavailable` in the Language Capability Registry.
