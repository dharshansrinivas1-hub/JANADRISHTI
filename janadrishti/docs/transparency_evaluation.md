# Phase 5 Quantitative Methodology Evaluation & Sensitivity Analysis

**Evaluation Runner:** [evaluate_phase5_transparency.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/scripts/evaluate_phase5_transparency.py)  
**Fixed Seed:** `20261209` (`SYNTHETIC_DEMONSTRATION` dataset only)  

## 1. Synthetic Benchmark Corpus Statistics
- **Offices:** `12` fictional demonstration offices (`SYN-OFF-01..SYN-OFF-12`) across 6 districts
- **Service Categories:** `5` statutory service types (`Income Certificate`, `Khata Transfer`, `Caste Certificate`, `Building Plan Sanction`, `Driving License`) + `Unverified Local Utility Permit` (edge-case unverified test)
- **Records Generated:** `2,001` service transactions, `202` synthetic grievances, `123` synthetic RTIs across `2026-Q3` and `2026-Q4`
- **Aggregate Computation:** `21` Office × Service groups in `2026-Q3` (`1,100` records evaluated) and `22` groups in `2026-Q4` (`1,226` records evaluated)

## 2. Independent Known-Answer Verification (`Demo Taluk Office Bengaluru North`)
- **Breach Rate:** `30 / 100 = 30.0%` (`1` invalid `-3`-day row excluded) -> Normalized **`60.0`**
- **Complaint Density:** `6 / 100 * 1,000 = 60.0 / 1k txns` -> Normalized **`60.0`**
- **RTI Transparency Share:** `12 / 15 = 80.0%` -> Normalized **`100.0`**
- **Digitization Gap:** `1.5 / 4 = 37.5%` -> Normalized **`37.5`**
- **Processing Variance:** `CV = 53.04%` (`mean = 6.495d`, `std = 3.445d`, `IQR = 8.0d`, `n = 95`) -> Normalized **`53.04`**
- **Weighted Score:** `0.30(60) + 0.25(60) + 0.15(100) + 0.15(37.5) + 0.15(53.04) = 61.58` (**High risk**, `100.0%` coverage)

## 3. Historical Quarter Comparison (`2026-Q3` vs `2026-Q4`) & Empty Period Check
- Aggregate Q4 Score: **`76.16`** (`High risk`, `100.0%` coverage, `n=1,050` valid txns)
- Q3 → Q4 Score Delta: **`+2.82 pts`** (`Breach Rate +7.1`, `Processing Variance +5.38`, `Digitization Gap -0.75`)
- Empty Period Verification (`2025-Q1`): `no_data = true` (`"No data available for the selected reporting period (2025-Q1)."`).

## 4. Weight Sensitivity Analysis (`2026-Q4`)
| Weight Profile | Overall Score | Top-3 Overlap vs Baseline | Top-10 Rank Shifts | Rank #1 Office |
|---|---|---|---|---|
| **Baseline (30/25/15/15/15)** | `76.16` | `3/3` | `0` | Demo ULB Municipal Office Mysuru (`84.32`) |
| **SLA-Heavy (50/20/10/10/10)** | `72.56` | `3/3` | `5` | Demo ULB Municipal Office Mysuru (`88.32`) |
| **Citizen Feedback (20/40/20/10/10)** | `84.11` | `2/3` | `7` | Demo ULB Municipal Office Mysuru (`89.55`) |
| **Equal Weights (20 each)** | `75.92` | `2/3` | `7` | Demo ULB Municipal Office Mysuru (`79.91`) |

**Methodology Limitations:** Metrics validate internal arithmetic, aggregation consistency, and ranking sensitivity on synthetic data; they do **not** validate predictive accuracy on real-world government databases without official multi-department datasets.
