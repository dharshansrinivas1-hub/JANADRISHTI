# Citizen Grievance Assistant Architecture (Module A)

**Project:** JANADRISHTI (ಜನದೃಷ್ಟಿ) — GenAI for Governance Transparency in Karnataka  
**Module:** Module A — Citizen Grievance Assistant  

## 1. End-to-End Architecture

Module A operates strictly within the Citizen Portal (`CITIZEN` role) with full separation from Oversight (`OVERSIGHT_OFFICER`) and Platform Administration (`ADMIN`).

```text
Citizen UI (React / Vite)
  ├── CitizenDashboard.jsx       -> GET /api/citizen/dashboard-summary, /api/citizen/reminders
  ├── CitizenAssistant.jsx       -> POST /api/assistant/chat (with routing_recommendation)
  ├── SakalaChecker.jsx          -> POST /api/citizen/sakala/check, GET /api/citizen/sakala/holidays
  ├── ComplaintGenerator.jsx     -> POST /api/citizen/complaints/generate, POST /api/grievances
  ├── RtiGenerator.jsx           -> POST /api/citizen/rti/generate, POST /api/rti
  ├── ApplicationTracker.jsx     -> /api/citizen/applications
  ├── MyGrievances.jsx           -> /api/grievances (lifecycle + follow-up + timeline)
  └── MyRtiApplications.jsx      -> /api/rti (30d statutory tracker + First Appeal trigger)
```

## 2. Backend Service Orchestration

- **`backend/app/ai/assistant_service.py`**: Classifies intent, retrieves verified RAG chunks via `rag_retriever.py`, carries over multi-turn context (`prior_ctx`), invokes `recommend_grievance_route()`, and attaches structured actions and `routing_recommendation` without exposing SQL or system prompts.
- **`backend/app/services/sakala_checker.py`**: Computes deterministic statutory deadlines in `Asia/Kolkata`, distinguishes working days vs calendar days, loads `VERIFIED` entries from `HolidayCalendar`, halts overdue accumulation on `actual_completion_date`, and evaluates compensation eligibility.
- **`backend/app/services/grievance_router.py`**: Performs multilingual/transliterated entity extraction and routes between `SAKALA_APPEAL`, `IPGRS`, `RTI`, `DEPARTMENTAL_APPEAL`, and `LOKAYUKTA` (with threshold restraint).
- **`backend/app/services/multilingual_writer.py`**: Uses live Gemini generation for dynamic Indic & RTL languages (`Urdu`, `Hindi`, `Tamil`, `Telugu`, `Malayalam`, `Marathi`, etc.) without silently falling back to English, and provides grounded offline templates only for English and Kannada.
- **`backend/app/services/reminder_service.py`**: Synchronizes purely in-app deadlines and citizen reminders (`notification_channel = "in_app_only"`).
- **`backend/app/services/document_exporter.py`**: Generates Unicode-compliant PDF (`ReportLab` + `harfbuzz`/`python-bidi` RTL shaping) and DOCX (`python-docx`) exports.
