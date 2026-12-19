# Process Mining & Directly-Follows Discovery — Phase 7

## 1. Library Evaluation & Implementation Choice
Rather than pulling heavy external process-mining C/Graphviz stacks into the lightweight macOS environment, [analytics_engine.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/workflow/analytics_engine.py) implements transparent, inspectable directly-follows discovery (`discover_process_graph`) directly in Python + NumPy over chronologically sorted `ReconstructedFileJourney` event sequences.

## 2. Discovered Outputs (`/api/workflow/process-graph`)
- **Stage Nodes:** Observed visit count, mean dwell days, median dwell days, open pending count, rework occurrence count, and discretionary flag.
- **Directly-Follows Edges:** Source -> target transitions observed in actual event logs, transition frequency, mean/median transition dwell days, and `is_rework_loop` indicator.
- **Observed Workflow Variants:** Unique path frequencies (`share_pct`), separating common paths from rare variants (`file_count <= 2`).

Graphs and charts in [OversightWorkflowPanels.jsx](file:///Users/darshansrinivas/Desktop/Main/janadrishti/frontend/src/components/OversightWorkflowPanels.jsx) are generated dynamically from backend telemetry rather than static flowcharts.
