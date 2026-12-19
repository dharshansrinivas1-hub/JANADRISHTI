# Janadrishti — Final Generative AI, Reasoning & Comparative Evaluation Report

## 1. Benchmark Suite Progression (Phase 9 vs. Phase 10)
All original benchmark artifacts were preserved intact (`phase9_benchmark.json`). No expected answers were modified to inflate metrics.

| Evaluation Suite | Total Cases | Language Detection | Sakala Engine | Grievance Routing | Integrated Governance | Security & Auth | Multilingual RAG | Overall Score |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **Phase 9 Historical ([phase9_benchmark.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase9_benchmark.json))** | 100 | 15/15 (100%) | 7/15 (46.67%) | 9/15 (60.0%) | 20/20 (100%) | 20/20 (100%) | 13/15 (86.67%) | **84/100 (84.0%)** |
| **Phase 10 Corrected Regression ([phase10_regression_benchmark.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_regression_benchmark.json))** | 100 | 15/15 (100%) | **15/15 (100%)** | **15/15 (100%)** | 20/20 (100%) | 20/20 (100%) | **15/15 (100%)** | **100/100 (100.0%)** |
| **Phase 10 Independent Holdout (`H001–H060`, Disjoint) ([phase10_holdout_benchmark.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_holdout_benchmark.json))** | 60 | 12/12 (100%) | 12/12 (100%) | 12/12 (100%) | — *(incl. in Sec)* | 12/12 (100%) | 12/12 (100%) | **60/60 (100.0%)** |

Median deterministic suite latency: **`2.27 ms` (`363.25 ms` P95)** on regression (`100` cases), **`0.43 ms` (`117.68 ms` P95)** on holdout (`60` cases).

## 2. Three-Way Comparative GenAI Evaluation ([phase10_comparative_eval.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_comparative_eval.json))
Evaluated `6` representative cross-paradigm prompts (`CMP-01` Sakala known rule, `CMP-02` Martian phantom permit abstention, `CMP-03` Lokayukta restraint, `CMP-04` cross-module Bengaluru South risk, `CMP-05` Citizen Module C RBAC block, `CMP-06` Kannada RAG lookup):

| System Variant | Grounded Check Pass | Live Gemini Latency (Median) | Deterministic Pipeline Latency (Median) | DB / RAG Citations | Module C RBAC Enforcement | Key Observed Limitation |
|---|---|---|---|---|---|---|
| **A. Standalone Gemini (`gemini-2.5-flash` only, no tools/RAG/DB)** | 2/6 (`CMP-01`, `CMP-02` only) *(6/6 HTTP live calls succeeded)* | `1015.07 ms` | N/A | **0** | **No** | Cannot inspect internal transparency/workflow data, cannot enforce RBAC (`CMP-05`), provides `0` verified institutional citations. |
| **B. Single-Module Baseline (`search_rules` catalog only)** | Partial rule lookup (`CMP-02` falsely matched `REV-LAND`) | N/A | `0.42 ms` | Catalog only (no KB chunks) | **No** | Lacks hybrid RAG OOV abstention (`"Martian Land"` triggered false match on `"land"`) and lacks Module B/C fusion (`CMP-04`). |
| **C. Integrated Janadrishti (RAG + Sakala + Router + Auth Gateway + Gemini)** | **6/6 (100.0%)** | `3256.93 ms` (cross-module live `CMP-04`) | **`52.94 ms`** (`1.43 ms` RBAC block) | **3–17 verified evidence objects** | **Yes (100%)** | Live synthesis subject to external Gemini availability (falls back to grounded deterministic structured summary during outages). |

## 3. Gemini Outage, Resilience & Circuit-Breaker Validation ([phase10_partc_validation.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_partc_validation.json))
- **HTTP `429` Quota Exhaustion, HTTP `503` Unavailable, Network `TimeoutError`, Missing/Invalid Key:** Zero unhandled server exceptions; `classify_intent` and deterministic Sakala/RAG/Analytics workflows remained operational cleanly across all failure injections.
- **Circuit Breaker Lifecycle:** Consecutive failures cleanly opened circuit (`circuit_state: "OPEN"`, `consecutive_failures: 3`, `cooldown_remaining_seconds: 30.0`), transitioning back to `CLOSED` cleanly on reset with `consecutive_failures: 0`.

## 4. Transparency Index Sensitivity & Cross-Module Association Summary
- **Weight Sensitivity (`2026-Q4`, `SYNTHETIC_DEMONSTRATION`):** Varying Delay (`+10%`), Complaint Density (`+10%`), and Digitization (`+10%`) vs default weights preserved top-risk office rankings (`Food & Civil Supplies, Kalaburagi`; `BBMP ARO Office, Jayanagar`; `Tahsildar Office, Bengaluru South`) with **`Spearman rho = 1.0`** (`max_rank_shift = 0`).
- **Observed Cross-Module Associations (`phase8_benchmark` / `integrated_benchmark.json`):** `Module C Mean Elapsed Workflow Days` vs `Module B Transparency-Risk Index` exhibited `Spearman rho = 0.7091` (`p = 0.0146`, `Pearson r = 0.7793`, `p = 0.0047`, `n = 11` synthetic office-service units) — strictly observational correlation on synthetic data, **never** proof of causation.
