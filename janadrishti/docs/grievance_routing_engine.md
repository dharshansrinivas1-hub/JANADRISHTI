# Intelligent Grievance Routing Engine

**File:** `backend/app/services/grievance_router.py`  
**Endpoint:** `POST /api/citizen/routing/recommend`  

## 1. Entity Extraction (`extract_citizen_issue_entities`)

Extracts structured facts from English, Kannada, and transliterated citizen messages without fabricating unprovided identifiers:
- `service_name`, `service_code`, `department`
- `application_reference` (`GSC...`, `RD...`, `SAK...`, `KA...`, `ACK...`, `RT...`)
- `submission_date` (`YYYY-MM-DD` / `DD-MM-YYYY`)
- `office` (Tahsildar, Nadakacheri, BBMP, RTO, Sub-Registrar, etc.)
- Issue signals (`UNEXPLAINED_REJECTION`, `INFORMATION_REQUEST`, `REPEATED_VISITS`, `DOCUMENT_DISPUTE`, `SERVICE_DELAY`, `STATUS_UNAVAILABLE`, `persistent_maladministration_alleged`)
- Supports multi-turn context carryover via `prior_context` in `CitizenAssistant`.

## 2. Evidence-Based Routing Decision Matrix (`recommend_grievance_route`)

| Condition | Primary Mechanism | Why Appropriate |
|---|---|---|
| Citizen seeks file movement / officer handling / rejection notes (`INFORMATION_REQUEST`) | `RTI` | Section 6(1) RTI requests existing government records/logs; kept strictly separate from service-delivery complaints |
| Verified Sakala service with exceeded statutory SLA (`Deadline exceeded`) | `SAKALA_APPEAL` | Statutory Form-1 Appeal to First Appellate Authority + compensatory relief claim |
| Verified central/non-Sakala utility service overdue | `DEPARTMENTAL_APPEAL` | Escalate via statutory ministry/commission mechanism rather than state Sakala |
| Persistent maladministration alleged **and** prior unresolved grievance escalation (`previous_grievances_count >= 1`) | `LOKAYUKTA` | Formal maladministration review supported by documented escalation history |
| Unknown/unverified service delay, unexplained rejection, or simple delay | `IPGRS` | Administrative redressal via Janaspandana (`ipgrs.karnataka.gov.in`) without assuming unverified SLA rules |

## 3. Restraint Against Premature Corruption Accusations

Routine administrative delays **never** auto-recommend `LOKAYUKTA`. Every routing payload includes `lokayukta_guidance` clarifying that processing delay alone is not proof of corruption, plus `uncertainties` and RAG-backed `supporting_sources`.
