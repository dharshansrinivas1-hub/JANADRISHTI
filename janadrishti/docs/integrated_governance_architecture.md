# Phase 8: Integrated GenAI Governance Intelligence Architecture

## Overview
Phase 8 connects all three core modules of **Janadrishti (ಜನದೃಷ್ಟಿ)**—Module A (Citizen Grievance Assistant), Module B (Transparency Index, Diagnostic & ML Intelligence), and Module C (File-Movement & Official-Step Analytics)—through a single authorization-aware orchestration layer located in `backend/app/governance/`.

## Architectural Components
| Layer | Module Path | Responsibility |
| :--- | :--- | :--- |
| Canonical Dimension Alignment | `backend/app/governance/dimensions.py` | Normalizes office names, services, departments, reporting periods (`YYYY-QN`), workflow versions, and source classifications (`assert_strict_compatibility`). |
| Cross-Module Authorization Gateway | `backend/app/governance/authorization.py` | Enforces role tiers (`PUBLIC_CITIZEN`, `OVERSIGHT_STANDARD`, `OVERSIGHT_MODULE_C`, `ADMIN_MONITORING`) and tier-scoped cache keys. |
| Evidence Aggregator | `backend/app/governance/aggregator.py` | Produces standardized `EVD-*` evidence objects across Modules A, B, and C, respecting consent withdrawal and small-sample privacy thresholds (`< 5`). |
| Assessment, Correlation & Interventions | `backend/app/governance/assessment.py` | Runs Spearman/Pearson correlations (`n >= 5`), qualitative prioritization, before/after period comparisons, and `PROPOSED`-first intervention tracking (`governance_assessments`, `governance_evidence_snapshots`, `governance_interventions`). |
| Query Planner & Response Validator | `backend/app/governance/assistant_orchestrator.py` | Executes deterministic tool planning, strict multi-turn session scoping, verified RAG separation (`[CITE-N]`), Gemini grounded synthesis, and post-generation numeric/SQL validation. |
| API Router & Report Export | `backend/app/routers/governance.py` | Exposes `/api/governance/*` endpoints including PDF/DOCX executive report generation (`governance_reports`), admin system monitoring, and public citizen transparency summaries. |

## Strict Preservation of Prior Methodologies
- **Module B Composite Index (`transparency_engine.py`)**: Retains the exact 5-indicator weights (30% Breach Rate, 25% Complaint Density, 15% RTI Pattern, 15% Digitization Gap, 15% Processing Variance).
- **Phase 7 Methodology Updates**: `backend/app/workflow/reconstruction.py` now groups FIFO queues by `(service_name, workflow_code, workflow_version, office_name, stage_id, priority_category)` and classifies rework cleanly; `backend/app/workflow/analytics_engine.py` enforces `MIN_IF_SAMPLES = 20` before Isolation Forest inference. Phase 6 and Phase 7 historical evaluation artifacts remain untouched.
