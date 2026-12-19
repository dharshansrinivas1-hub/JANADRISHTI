# Janadrishti — Final Performance & Concurrency Benchmark Report

## 1. Benchmark Environment
- **Hardware / OS:** Apple Silicon MacBook Air (`macOS`, single local workstation).
- **Database Engine:** SQLite (`wal`/local file on isolated `janadrishti_demo_showcase.db`).
- **Server:** Uvicorn single-worker ASGI process (`127.0.0.1:8015`), isolated from external load.
- **Note:** Single-node laptop measurements verify prototype responsiveness and concurrency hygiene — **not** state-wide Karnataka production scalability claims.

## 2. Measured Cold-Start, Warm-Cache & Concurrency Metrics ([phase10_partc_validation.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_partc_validation.json), [phase10_regression_benchmark.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_regression_benchmark.json), [phase10_comparative_eval.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/privacy/evaluation/phase10_comparative_eval.json))

| Operation / Endpoint | Condition | Sample Size | Median Latency | P95 / Cold Latency | Error Rate |
|---|---|---:|---:|---:|---:|
| `GET /api/health` | Cold HTTP call | 1 | — | `1.82 ms` (Cold) | 0.0% |
| `POST /api/citizen/sakala/check` | Cold vs 15 Warm HTTP calls | 1 + 15 | **`2.16 ms`** (Warm) | `5.28 ms` (Cold) / `2.58 ms` (P95) | 0.0% |
| `GET /api/analytics/transparency-index?period=2026-Q4` | Cold vs 15 Warm HTTP calls | 1 + 15 | **`1.03 ms`** (Warm) | `1.17 ms` (Cold) | 0.0% |
| **Concurrent Load (`POST /api/citizen/sakala/check`)** | `10` concurrent worker threads | `20` requests | **`18.35 ms`** | **`20.74 ms`** (P95) | **0.0% (`0/20`)** |
| **Hybrid RAG Retrieval (`27` queries, offline hash)** | Deterministic in-process | `27` | `25.22 ms` | `29.27 ms` | 0.0% |
| **Keyword BM25 Retrieval (`27` queries)** | Deterministic in-process | `27` | `7.23 ms` | `7.88 ms` | 0.0% |
| **Integrated 100-Q Suite (`phase10_regression`)** | Deterministic (`has_api=False`) | `100` | `2.27 ms` | `363.25 ms` | 0.0% |
| **Integrated Holdout (`phase10_holdout`)** | Deterministic (`has_api=False`) | `60` | `0.43 ms` | `117.68 ms` | 0.0% |
| **Cross-Module Assessment Pipeline (`phase9` / `phase8`)** | Full 3-module cache/compute | `10` / `1` | `125.74 ms` / `130.90 ms` | — | 0.0% |
| **Live External Gemini (`gemini-2.5-flash` standalone)** | Live HTTPS network | `6` | `1015.07 ms` | `2764.99 ms` (Max) | 0.0% |
| **ML Complaint Classifier Inference** | Warm CPU (`LinearSVC`) | `281` test | `0.0964 ms / doc` | — | 0.0% |
