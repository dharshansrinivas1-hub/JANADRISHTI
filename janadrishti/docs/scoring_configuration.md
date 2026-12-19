# Phase 5 Normalization & Versioned Scoring Configuration

**Service:** [indicator_normalization.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/services/indicator_normalization.py)  
**Storage Table:** `transparency_scoring_configs` (`v1.0-default` + immutable version history)  
**Endpoints:** `GET /api/analytics/config`, `PUT /api/analytics/config` (`ADMIN` only)  

## Fixed Normalization Thresholds (`0–100` Scale)
Using fixed policy reference bounds avoids unstable min-max stretching across small sample batches:

| Indicator | Raw Unit | Scaling Rule | Missing Value Policy |
|---|---|---|---|
| `breach_rate` | `%` (`0..100`) | Linear `[0, 50%] -> [0, 100]` | `None` preserved (weight re-normalized) |
| `complaint_density` | `complaints / 1,000 txns` | Linear `[0, 100/1k] -> [0, 100]` | `None` preserved |
| `rti_pattern` | `%` (`0..100`) | Linear `[0, 80%] -> [0, 100]` | `None` preserved |
| `digitization_gap` | `% manual weighted` | Direct `[0, 100%] -> [0, 100]` (`partial = 0.5`) | `None` preserved; `UNKNOWN` ignored |
| `processing_variance` | `CV %` (`StdDev/Mean*100`) | Linear `[0, 100%] -> [0, 100]` | `None` preserved (`n < 5` suppressed) |

Every update persists a new version (`vN.0-<timestamp>`), logs `TRANSPARENCY_CONFIG_UPDATED` in `audit_logs`, and preserves historical snapshots (`config_version` stored on both `transparency_indicators` and `transparency_scores`).
