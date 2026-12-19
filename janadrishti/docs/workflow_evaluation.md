# Phase 7 Workflow Methodology Quantitative Evaluation Report

> **Provenance Warning (`is_synthetic_benchmark: true`):** All conformance, duration MAE, FIFO, and bottleneck metrics below were measured strictly on the Phase 7 synthetic demonstration workflow generator ([synthetic_workflow.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/workflow/synthetic_workflow.py)) via [evaluate_phase7_workflow.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/scripts/evaluate_phase7_workflow.py). Raw artifact: [workflow_benchmark_summary.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/workflow/evaluation/workflow_benchmark_summary.json).

## 1. Synthetic Evaluation Corpus Scale
- **Offices:** `12` fictional offices (`SYN-OFF-01`..`SYN-OFF-12`) across `6` multi-version approved workflow definitions (`v1.0` historical & `v2.0` active).
- **Volume:** `556` files, `2,766` raw workflow events (`2,758` valid + `8` excluded cleanly: `4 DUPLICATE_EVENT_UID`, `4 NEGATIVE_DURATION_EXIT_BEFORE_ENTRY`).

## 2. Known-Answer Scenario Results (`2026-12-09`)
| Evaluation Scenario | Precision | Recall | F1 / Rate | Observed Notes |
|---|---:|---:|---:|---|
| Mandatory Stage Omission (`missing_mandatory_stage`) | **1.0000** | **1.0000** | **1.0000** | `TP=8, FP=0, FN=0` |
| Reordered Mandatory Stages (`reordered_mandatory_stage`) | **1.0000** | **1.0000** | **1.0000** | `TP=8, FP=0, FN=0` |
| Approved Exception Recognition (`approved_alternative_path`) | **1.0000** | **1.0000** | **1.0000** | `TP=8, FP=0, FN=0` |
| Pending Open Stage (`pending_no_exit`) | **1.0000** | **1.0000** | **1.0000** | `TP=12, FP=0, FN=0` |
| Incomplete Event Log (`incomplete_event_log`) | **1.0000** | **1.0000** | **1.0000** | `TP=6, FP=0, FN=0` |
| Rework Identification (`rework_count > 0`) | `0.8462` | **1.0000** | `0.9167` | `TP=22, FP=4, FN=0` (4 files also held duplicate-test event) |
| Valid Parallel Processing Conformant Rate | — | — | **1.0000** | Zero false reordering errors |
| Valid Optional Stage Omission Conformant Rate | — | — | `0.9896` | Clean baseline conformance |
| Historical `v1.0` Version Adherence Rate | — | — | **1.0000** | Zero retroactive `v2.0` mismatches |
| Deterministic Elapsed Duration MAE | — | — | **0.0000 days** | Exact IST arithmetic on `excessive_dwell` |

- **Process Discovery & Bottleneck Summary:** `18` unique workflow variants, `2` stage-level bottlenecks (`Khata Transfer · RI_INSPECTION` P90 `23.33d`, `Income Certificate · VA_VERIFY` P90 `12.80d`), `4` office-level bottlenecks, `181` FIFO queues analyzed (`50` FIFO flags), `76` zero-duration digital steps preserved, `4` structured recommendations persisted.

## 3. Phase 6 Follow-Up Evaluation Audit ([phase6_followup_challenge.json](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/ml/evaluation/phase6_followup_challenge.json))
Audited why Phase 6 achieved Validation Macro F1 `0.7191` vs Held-out Synthetic Test `1.0000`:
1. Zero `template_family` or raw-text hash overlap occurred across splits (`overlap = 0`), and vectorizers/classifiers were fit strictly on Train.
2. However, `_MULTILINGUAL_CONCEPT_HINTS` mapped common trigger words into category-aligned `ml_*` tokens (`test Macro F1=1.0000` with hints vs `0.6953` without hints), and minority Indic test samples landed unevenly across Validation vs Test (`en=266, kn=15` in Test).
3. Evaluated on a separately authored **36-item unseen mixed-language Challenge Set** (`12` classes × `en`/`kn`/`kn-latn`): **Pure TF-IDF ablation Accuracy `0.7222` (Macro F1 `0.7246`)**, **With Concept Hints Accuracy `0.8333` (Macro F1 `0.8310`)**.
