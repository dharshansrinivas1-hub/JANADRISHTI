# Janadrishti (ಜನದೃಷ್ಟಿ) – Software Engineering & Architecture Diagrams

Complete architectural, data-flow, UML, 46-table conceptual/domain ER, component, state, and deployment diagrams synchronized with the v5.0-phase10 3-Portal 25-Language codebase.

---

## 1. System Architecture Diagram

```mermaid
flowchart TB
    subgraph ClientTier["Presentation Layer (React 19 + Vite + Tailwind + i18next)"]
        UI["Multilingual SPA (25 Languages + RTL ur/ks)"]
        GLS["GlobalLanguageSelector + Noto Fonts"]
        Portals["3 Role-Based Portals (Citizen | Oversight | Admin)"]
        Voice["Web Speech STT / TTS + Action Executor"]
        UI --> GLS
        UI --> Portals
        Portals --> Voice
    end

    subgraph APIGateway["Application & Security Layer (FastAPI)"]
        CORS["CORS, Rate Limiter & Input Sanitizer"]
        JWT["JWT Auth & RBAC Guards (CITIZEN | OFFICER | ADMIN)"]
        ModA["Module A Routers (Assistant, Sakala, Grievances, RTI, Applications, Websites)"]
        ModB["Module B & C Routers (Diagnostic, Index, Oversight Analytics, Module C)"]
        AdminR["Admin Routers (Users, Departments, Services, Translations, DataSources, Audit)"]
        CORS --> JWT
        JWT --> ModA
        JWT --> ModB
        JWT --> AdminR
    end

    subgraph IntelligenceLayer["AI, Verified RAG & Deterministic Engines"]
        Gemini["Google GenAI Generation (gemini-2.5-flash)"]
        Embed["Multilingual Embeddings (gemini-embedding-001 / Local Fallback)"]
        RAG["Hybrid RAG (BM25 + Semantic Cosine + RRF + Citation Validator)"]
        KBPipe["KB Pipeline (PDF/DOCX/TXT/HTML/JSON + SSRF Guard)"]
        Calc["Deterministic Sakala SLA & Transparency Index Engine"]
        Exp["Multilingual Exporter (fpdf2 HarfBuzz PDF / python-docx / TXT)"]
        ModA --> Gemini
        Gemini --> RAG
        RAG --> Embed
        AdminR --> KBPipe
        KBPipe --> Embed
        ModA --> Calc
        ModA --> Exp
        ModB --> Calc
        ModB --> Gemini
    end

    subgraph DataTier["Persistence Layer (ORM + Alembic 008)"]
        DB[("46 Normalized Relational Tables (51 FKs, 147 Indexes)")]
        ModA --> DB
        ModB --> DB
        AdminR --> DB
    end

    ClientTier -- "HTTPS / REST + Bearer JWT" --> APIGateway
    Gemini -. "Live Search & LLM Inference" .-> ExtAI["Google Gemini API"]
    Voice -. "Safe External Redirect" .-> GovPortals["Official Karnataka & India Portals"]
```

---

## 2. Data Flow Diagram (DFD) — Level 0 (Context Diagram)

```mermaid
flowchart LR
    Citizen(["Citizen User"])
    Officer(["Oversight Officer"])
    Admin(["System Administrator"])
    System(("0.0\nJanadrishti\nPlatform"))
    GeminiAPI["Google Gemini API"]
    GovSites["Verified Official Portals"]

    Citizen -- "Natural language queries, service dates, complaint/RTI inputs, tracking updates" --> System
    System -- "Multilingual UI (25 langs), AI responses, PDF/DOCX/TXT drafts, portal links" --> Citizen

    Officer -- "Diagnostic filters, index weight configs, Module C NL queries" --> System
    System -- "Transparency Risk Index, bottleneck heatmaps, analytical summaries" --> Officer

    Admin -- "User roles, departments, Sakala services, translation overrides, data sources" --> System
    System -- "Audit logs, governance config status, data-source inventory" --> Admin

    System <-- "Tool calls, grounded completions, web search" --> GeminiAPI
    Citizen -. "External verified portal redirect" .-> GovSites
```

---

## 3. Data Flow Diagram (DFD) — Level 1 (Core Subsystems)

```mermaid
flowchart TD
    C(["Citizen"])
    O(["Oversight Officer"])
    A(["Admin"])

    P1(("1.0 Auth & RBAC\nVerification"))
    P2(("2.0 Multilingual AI\n& Navigation Engine"))
    P3(("3.0 Sakala SLA &\nDocument Exporter"))
    P4(("4.0 Citizen Records\nManager"))
    P5(("5.0 Deterministic\nTransparency Engine"))
    P6(("6.0 Platform Config\n& Localization Admin"))

    D1[("D1: users & audit_logs")]
    D2[("D2: conversations & messages")]
    D3[("D3: services, departments & websites")]
    D4[("D4: applications, grievances & rti_requests")]
    D5[("D5: transparency_indicators, scores & file_analytics")]
    D6[("D6: translation_settings & data_sources")]

    C -- "Credentials / JWT" --> P1
    O -- "Credentials / JWT" --> P1
    A -- "Credentials / JWT" --> P1
    P1 <--> D1

    C -- "Chat Query + AI Lang" --> P2
    P2 <--> D2
    P2 <--> D3

    C -- "Sakala Check / Complaint / RTI" --> P3
    P3 <-- "Sakala rules" --> D3
    P3 -- "PDF / DOCX / TXT" --> C

    C -- "Save / Update Records" --> P4
    P4 <--> D4

    O -- "Weights / Filters / Module C Query" --> P5
    P5 <--> D5
    P5 <-- "Anonymized aggregates" --> D4

    A -- "Manage Catalogs & Translations" --> P6
    P6 <--> D3
    P6 <--> D6
    P6 --> D1
```

---

## 4. Data Flow Diagram (DFD) — Level 2 (Citizen Multilingual AI & Drafting Pipeline)

```mermaid
flowchart TD
    Input["User Prompt + UI Lang + Override AI Lang"] --> Sanitize(("2.1 Input Sanitization\n& Rate Limit Check"))
    Sanitize --> HistoryLoad(("2.2 Load User Conversation\nHistory (User-Isolated)"))
    HistoryLoad --> IntentRouter(("2.3 Intent Classification\n& Gemini Tool Selection"))

    IntentRouter -- "Website Request" --> WebTool(("2.4 Resolve Verified\nWebsite Registry"))
    IntentRouter -- "Sakala / Service Info" --> RAGTool(("2.5 Query Sakala Rules\n& Holiday Calendars"))
    IntentRouter -- "Complaint / Redressal" --> RouteTool(("2.6 5-Channel Grievance\nRouter & Restraint Check"))
    IntentRouter -- "Tracker / Grievance Check" --> RecTool(("2.7 Fetch User-Owned\nApplications / Reminders"))
    IntentRouter -- "General / Current Info" --> GenTool(("2.8 Gemini Dynamic LLM\n+ Grounded Search"))

    WebTool --> Assemble(("2.9 Sanitize Output, Attach\nSafe Actions & Routing"))
    RAGTool --> Assemble
    RouteTool --> Assemble
    RecTool --> Assemble
    GenTool --> Assemble

    Assemble --> Persist(("2.10 Save Assistant Turn\nin conversation_messages"))
    Persist --> Response["Structured JSON (message, language, actions, sources, followups)"]
```

---

## 5. UML Use Case Diagram

```mermaid
flowchart LR
    Citizen(("Citizen"))
    Officer(("Oversight Officer"))
    Admin(("Administrator"))

    subgraph JanadrishtiSystem["Janadrishti Governance Transparency Platform"]
        UC1["Switch UI Across 25 Languages (Default kn, RTL ur/ks)"]
        UC2["Register / Login / Update Profile"]
        UC3["Query General & Governance AI Assistant (Voice / Text)"]
        UC4["Navigate to Verified Government Portals"]
        UC5["Check Sakala Service Deadlines & Compensation"]
        UC6["Generate & Translate Complaints / RTI (PDF, DOCX, TXT)"]
        UC7["Track Applications, Grievances & RTI Requests"]

        UC8["View Transparency Diagnostic & Bottleneck Recommendations"]
        UC9["Configure & Analyze Transparency-Risk Index"]
        UC10["Analyze Department, Office, RTI & Digitization Gaps"]
        UC11["Query Authorized Module C File-Movement Analytics"]
        UC12["Query Governance Analytics Assistant"]

        UC13["Manage Users, Roles & Clearance Flags"]
        UC14["Manage Departments, Services, Websites & Knowledge Base"]
        UC15["Manage 25-Language Translations & Overrides"]
        UC16["Manage Data Sources, AI Config & Audit Logs"]
    end

    Citizen --- UC1
    Citizen --- UC2
    Citizen --- UC3
    Citizen --- UC4
    Citizen --- UC5
    Citizen --- UC6
    Citizen --- UC7

    Officer --- UC1
    Officer --- UC2
    Officer --- UC8
    Officer --- UC9
    Officer --- UC10
    Officer --- UC11
    Officer --- UC12

    Admin --- UC1
    Admin --- UC2
    Admin --- UC13
    Admin --- UC14
    Admin --- UC15
    Admin --- UC16
```

---

## 6. UML Class Diagram (Backend Core Domain & Services)

```mermaid
classDiagram
    class User {
        +int id
        +string name
        +string email
        +string role
        +bool file_analytics_authorized
        +string language_preference
        +datetime created_at
    }
    class Department {
        +int dept_id
        +string code
        +string name
        +string name_kn
        +string official_portal_url
    }
    class Service {
        +int service_id
        +string service_name
        +string department
        +int sakala_deadline_days
        +string description
    }
    class ServiceApplication {
        +int application_id
        +int user_id
        +string application_number
        +string recorded_status
        +string status_verification_source
        +string timeline_json
    }
    class Grievance {
        +int grievance_id
        +int user_id
        +int service_id
        +string subject
        +string document_language
        +string generated_complaint
        +string status
        +bool is_anonymized_consented
    }
    class RtiRequest {
        +int rti_id
        +int user_id
        +string public_authority
        +string document_language
        +string generated_rti
        +string status
        +string response_deadline
    }
    class TransparencyIndicator {
        +int indicator_id
        +string department
        +string district
        +string office_name
        +float breach_rate_score
        +float complaint_density_score
        +float rti_pattern_score
        +float digitization_gap_score
        +float processing_variance_score
    }
    class JanadrishtiGeminiClient {
        +chat_with_tools()
        +generate_text()
        +stream_text()
    }
    class DocumentExporter {
        +export_document_pdf()
        +export_document_docx()
        +is_rtl_language()
    }

    User "1" --> "*" ServiceApplication : tracks
    User "1" --> "*" Grievance : creates
    User "1" --> "*" RtiRequest : files
    Service "1" --> "*" Grievance : classifies
    Department "1" --> "*" Service : governs
    JanadrishtiGeminiClient ..> DocumentExporter : feeds text
```

---

## 7. UML Sequence Diagram (Multilingual Complaint Generation & PDF Export)

```mermaid
sequenceDiagram
    autonumber
    actor Citizen
    participant UI as React Frontend (i18next)
    participant API as FastAPI /api/grievances & /api/ai
    participant AI as Gemini Client (google-genai)
    participant Exp as HarfBuzz PDF Exporter
    participant DB as SQLite / MySQL DB

    Citizen->>UI: Selects UI Lang (e.g., Kannada) & Doc Lang (e.g., Urdu)
    Citizen->>UI: Enters problem description & clicks Generate Complaint
    UI->>API: POST /api/ai/generate-complaint (Bearer JWT)
    API->>DB: Query Sakala SLA rules for service
    DB-->>API: Service deadline & designated authority metadata
    API->>AI: Prompt with grounded Sakala rules + Target Doc Lang (Urdu)
    AI-->>API: Structured formal Urdu complaint letter (no unverified claims)
    API-->>UI: Returns draft JSON (direction: rtl)
    UI-->>Citizen: Renders RTL Urdu preview inside Kannada UI
    Citizen->>UI: Clicks Save Draft
    UI->>API: POST /api/grievances (status="Draft")
    API->>DB: Insert Grievance row + AuditLog
    DB-->>API: Saved grievance_id
    Citizen->>UI: Clicks Download PDF
    UI->>API: POST /api/grievances/export/pdf
    API->>Exp: Shape RTL Urdu + LTR header via HarfBuzz
    Exp-->>API: UTF-8 PDF bytes
    API-->>Citizen: Downloads complaint PDF cleanly
```

---

## 8. UML Activity Diagram (RBAC Login & Role-Specific Portal Routing)

```mermaid
flowchart TD
    Start(["User Submits Login Form"]) --> AuthAPI["POST /api/auth/login"]
    AuthAPI --> ValidCreds{"Valid Email &\nbcrypt Password?"}
    ValidCreds -- "No" --> Return401["Return HTTP 401 & Show Localized Error"]
    ValidCreds -- "Yes" --> IssueJWT["Issue Signed JWT + Sync User Language Preference"]
    IssueJWT --> CheckRole{"Inspect Authenticated\nUser Role"}

    CheckRole -- "CITIZEN" --> CitPortal["Navigate to /citizen/dashboard"]
    CheckRole -- "OFFICER / OVERSIGHT_OFFICER" --> OffPortal["Navigate to /oversight/dashboard"]
    CheckRole -- "ADMIN" --> AdmPortal["Navigate to /admin/dashboard"]

    CitPortal --> RouteGuard["Frontend ProtectedRoute + Backend FastAPI Depends()"]
    OffPortal --> RouteGuard
    AdmPortal --> RouteGuard
    RouteGuard --> CrossAttempt{"Unauthorized Cross-Role\nRoute or API Call?"}
    CrossAttempt -- "Yes" --> Return403["Block Route / Return HTTP 403 Forbidden"]
    CrossAttempt -- "No" --> RenderView["Render Role-Authorized Portal Module"]
```

---

## 9. Entity-Relationship (ER) Diagram (46 Database Tables — Core + Phase 8–9 Privacy/Governance Extension)

```mermaid
erDiagram
    users {
        int id PK
        string name
        string email
        string password
        string role
        bool file_analytics_authorized
        string language_preference
        datetime created_at
    }
    departments {
        int dept_id PK
        string code
        string name
        string name_kn
        string head_designation
        string official_portal_url
    }
    services {
        int service_id PK
        string service_name
        string department
        int sakala_deadline_days
        text description
    }
    service_applications {
        int application_id PK
        int user_id FK
        int service_id FK
        string application_number
        string gsc_number
        string department
        string service_name
        string submission_date
        string recorded_status
        string status_verification_source
    }
    grievances {
        int grievance_id PK
        int user_id FK
        int service_id FK
        string subject
        string complaint_category
        string department
        string document_language
        text grievance_text
        text generated_complaint
        string status
        bool is_anonymized_consented
    }
    rti_requests {
        int rti_id PK
        int user_id FK
        string applicant_name
        string public_authority
        string department
        string document_language
        text generated_rti
        string status
        string response_deadline
    }
    conversations {
        string conversation_id PK
        int user_id FK
        string title
        string language
        datetime updated_at
    }
    conversation_messages {
        int message_id PK
        string conversation_id FK
        string role
        text content
        string intent
        string language
        text actions_json
    }
    government_websites {
        int id PK
        string slug
        string website_name
        string verified_url
        string department
        string verification_status
        bool is_official
    }
    transparency_indicators {
        int indicator_id PK
        string department
        string district
        string office_name
        string service_name
        string period_label
        float breach_rate_score
        float complaint_density_score
        float rti_pattern_score
        float digitization_gap_score
        float processing_variance_score
        int sample_size
    }
    transparency_scores {
        int score_id PK
        string scope_type
        string scope_name
        string period_label
        float overall_score
        string risk_classification
        string confidence_level
    }
    transparency_index {
        int index_id PK
        string office_name
        string service_name
        float breach_rate
        float complaint_density
        float digitization_gap
        float risk_score
    }
    file_analytics_records {
        int record_id PK
        string application_number
        string service_name
        string department
        string office_name
        string current_stage
        int elapsed_days
        int sla_days
        string status
        string anomaly_type
    }
    translation_settings {
        string lang_code PK
        bool enabled
        text custom_overrides_json
        datetime updated_at
    }
    data_sources {
        int source_id PK
        string name
        string source_type
        string verification_status
        bool is_active
        int record_count
    }
    audit_logs {
        int log_id PK
        string action
        int user_id FK
        datetime timestamp
    }
    offices {
        int office_id PK
        string office_code UK
        string office_name
        int department_id FK
        string district
        string source_classification
    }
    dataset_imports {
        int import_id PK
        string import_uuid UK
        string dataset_category
        string source_classification
        string file_sha256
        string import_status
        int uploaded_by FK
    }
    service_transactions {
        int transaction_id PK
        string application_ref_pseudo UK
        int service_id FK
        int office_id FK
        int import_id FK
        int processing_duration_days
        bool sla_breached
        string source_classification
    }
    workflow_definitions {
        int workflow_id PK
        string workflow_code UK
        int service_id FK
        int import_id FK
        string effective_date
    }
    workflow_events {
        int event_id PK
        string file_ref_pseudo
        int workflow_id FK
        int office_id FK
        int import_id FK
        string stage_id
        string entry_timestamp
        string exit_timestamp
    }
    complaint_classifications {
        int classification_id PK
        string grievance_ref_pseudo
        int grievance_id FK
        string predicted_category
        float confidence_score
        string model_version
    }
    complaint_clusters {
        int cluster_id PK
        string cluster_code UK
        int member_count
        string clustering_algorithm
        string model_version
    }
    consent_records {
        int consent_id PK
        int user_id FK
        string purpose
        bool granted
        datetime withdrawn_at
    }
    knowledge_documents {
        int doc_id PK
        string doc_code UK
        string title
        string issuing_authority
        string document_hash
    }
    knowledge_chunks {
        int chunk_id PK
        int doc_id FK
        int chunk_index
        string language
        text chunk_text
    }
    holiday_calendars {
        int holiday_id PK
        string holiday_date
        string holiday_name
        int applicable_year
        string state_or_region
        string verification_status
        int source_doc_id FK
    }
    citizen_reminders {
        int reminder_id PK
        int user_id FK
        string reminder_type
        string related_entity_type
        int related_entity_id
        string due_date
        bool is_completed
        bool is_dismissed
    }
    transparency_scoring_configs {
        int config_id PK
        string config_version UK
        float min_evidence_coverage_pct
        int min_sample_size
        bool is_active
    }
    transparency_calculation_runs {
        int run_id PK
        string run_uuid UK
        string input_signature
        string period_label
        string source_classification
        string status
    }
    transparency_recommendations {
        int rec_id PK
        int run_id FK
        string office_name
        string service_name
        string supporting_indicator
        string priority
    }
    ml_model_registry {
        int model_id PK
        string model_code UK
        string model_purpose
        string algorithm
        string model_version
        string source_classification
        string artifact_sha256
        bool is_active
    }
    ml_execution_runs {
        int ml_run_id PK
        string run_uuid UK
        string input_signature
        string model_purpose
        string source_classification
        string status
        int records_evaluated
    }
    administrative_anomalies {
        int anomaly_id PK
        string run_uuid
        string anomaly_type
        string detection_method
        string office_name
        string service_name
        string period_label
        float anomaly_score
        int sample_size
        string review_status
    }

    users ||--o{ service_applications : "tracks"
    users ||--o{ ml_model_registry : "trains_or_activates"
    users ||--o{ ml_execution_runs : "triggers_ml"
    users ||--o{ administrative_anomalies : "reviews_anomaly"
    workflow_calculation_runs {
        int calc_run_id PK
        string run_uuid UK
        string input_signature
        string source_classification
        int files_reconstructed
        int events_processed
    }
    reconstructed_file_journeys {
        int journey_id PK
        int calc_run_id FK
        string file_ref_pseudo
        string workflow_code
        string conformance_status
        string completion_status
        float total_elapsed_days
        int rework_count
    }
    workflow_stage_baselines {
        int baseline_id PK
        int calc_run_id FK
        string service_name
        string stage_id
        string observation_type
        float median_days
        float p90_days
        int sample_size
    }
    workflow_recommendations {
        int wf_rec_id PK
        int calc_run_id FK
        string service_name
        string stage_id
        string recommendation_type
        string priority
    }
    workflow_calculation_runs ||--o{ reconstructed_file_journeys : "produces"
    workflow_calculation_runs ||--o{ workflow_stage_baselines : "computes"
    workflow_calculation_runs ||--o{ workflow_recommendations : "emits"
    transparency_calculation_runs ||--o{ transparency_recommendations : "generates"
    users ||--o{ citizen_reminders : "manages_in_app"
    knowledge_documents ||--o{ holiday_calendars : "cites"
    consent_records ||--o{ grievances : "governs_consent"
    users ||--o{ grievances : "files"
    users ||--o{ rti_requests : "submits"
    users ||--o{ conversations : "owns"
    users ||--o{ audit_logs : "triggers"
    users ||--o{ consent_records : "grants_or_withdraws"
    users ||--o{ dataset_imports : "stages_and_confirms"
    departments ||--o{ offices : "governs"
    services ||--o{ service_applications : "categorizes"
    services ||--o{ grievances : "links"
    services ||--o{ service_transactions : "measures"
    services ||--o{ workflow_definitions : "defines"
    offices ||--o{ service_transactions : "handles"
    offices ||--o{ workflow_events : "executes"
    dataset_imports ||--o{ service_transactions : "provisions"
    dataset_imports ||--o{ workflow_definitions : "provisions"
    dataset_imports ||--o{ workflow_events : "provisions"
    workflow_definitions ||--o{ workflow_events : "governs"
    grievances ||--o{ complaint_classifications : "prepares_ml"
    knowledge_documents ||--o{ knowledge_chunks : "splits_into"
    conversations ||--o{ conversation_messages : "contains"
```

---

## 10. Component Diagram

```mermaid
flowchart LR
    subgraph FrontendComponents["Frontend React Components"]
        AppRouter["App.jsx (BrowserRouter + ProtectedRoute)"]
        Ctx["ThemeContext + i18next (25 Locale Packs)"]
        GLS["GlobalLanguageSelector"]
        CitPages["Citizen Pages (Assistant, Sakala, Complaint, RTI, Tracker, Grievances, RTI History)"]
        OvrPages["Oversight Pages (Dashboard, Diagnostic, Index, Offices, Services, Patterns, Module C, Assistant)"]
        AdmPages["Admin Pages (Users, Roles, Departments, Services, Websites, Translations, DataSources, Logs)"]

        AppRouter --> Ctx
        AppRouter --> CitPages
        AppRouter --> OvrPages
        AppRouter --> AdmPages
        Ctx --> GLS
    end

    subgraph BackendComponents["Backend FastAPI Components"]
        ApiClient["Axios apiClient"]
        AuthMod["auth/router.py & auth/utils.py"]
        CoreRouters["grievances, rti, applications, services, websites, assistant"]
        AnalyticsMod["analytics, oversight, admin_assistant, admin, ml, workflow, governance"]
        ServicesMod["sakala_calculator, transparency_engine, multilingual_writer, document_exporter"]
        MLPackage["app/ml/ (preprocessing, features, datasets, classifiers, clustering, anomaly)"]
        WorkflowPkg["app/workflow/ (reconstruction, analytics_engine, synthetic_workflow)"]
        GovPkg["app/governance/ (dimensions, authorization, aggregator, assessment, assistant_orchestrator)"]

        ApiClient --> AuthMod
        ApiClient --> CoreRouters
        ApiClient --> AnalyticsMod
        CoreRouters --> ServicesMod
        AnalyticsMod --> ServicesMod
        AnalyticsMod --> MLPackage
        AnalyticsMod --> WorkflowPkg
        AnalyticsMod --> GovPkg
    end

    FrontendComponents --> ApiClient
```

---

## 13. Phase 8 Integrated Cross-Module Governance Intelligence Flow

```mermaid
flowchart LR
    Query["Oversight Query / Synchronized Filters"] --> AuthGW["Cross-Module Authorization Gateway (tier + source check)"]
    AuthGW --> DimNorm["Canonical Dimension Alignment (Office x Service x Period x Source)"]
    DimNorm --> Agg["Cross-Module Evidence Aggregator"]
    Agg --> ModA["Module A Consented Counts & Transactions"]
    Agg --> ModB["Module B 5-Indicator Index & ML Insights"]
    Agg --> ModC["Module C Restricted Workflows (clearance checked)"]
    ModA & ModB & ModC --> Assess["Integrated Assessment, Spearman/Pearson (n>=5) & Interventions"]
    Query --> Planner["Controlled Query Planner + Session Scope"]
    Planner --> Assess
    Planner --> RAG["Verified RAG Citations [CITE-N] (Separated)"]
    Assess & RAG --> Gemini["Gemini Grounded Synthesis (with Offline Fallback)"]
    Gemini --> ValGate["Post-Generation Validator (SQL/Numeric/Citation Guard)"]
    ValGate --> UIOut["Oversight Dashboard, Assistant & PDF/DOCX Reports"]
```

---

## 12. Phase 6 ML Training, Integrity & Intelligence Flow

```mermaid
flowchart LR
    Admin["Admin ML Management"] -->|ML_MODEL_TRAINING Gate| Prep["datasets.py (PII Masking & Dedup)"]
    Prep -->|GroupShuffleSplit| Train["classifiers.py (TF-IDF + CalibratedSVC / LogReg / MNB)"]
    Train -->|joblib + SHA-256| Reg["MLModelRegistry (backend/ml_artifacts/)"]
    Reg -->|Verify SHA-256 on Load| Inf["Oversight Inference & Human Review"]
    Oversight["Oversight Officer"] --> Inf
    Oversight --> Clus["clustering.py (KMeans / DBSCAN / Agglomerative + 2D PCA)"]
    Oversight --> Anom["anomaly.py (Isolation Forest + IQR + MAD + P90)"]
    Inf --> Diag["Transparency Diagnostic (ml_insights) & Assistant"]
    Clus --> Diag
    Anom --> Diag
```

---

## 11. Deployment Diagram

```mermaid
flowchart TB
    subgraph Browser["Client Browser (Desktop / Mobile)"]
        SPA["React Production Bundle (Vite Static Assets + Fonts)"]
    end

    subgraph DockerHost["Docker Compose / Cloud Host"]
        subgraph WebContainer["Frontend Container (Nginx :3000 -> :80)"]
            Nginx["Nginx Static Server & API Reverse Proxy"]
        end

        subgraph AppContainer["Backend Container (Uvicorn FastAPI :8000)"]
            FastAPI["FastAPI + google-genai + fpdf2 + python-docx"]
        end

        subgraph DBContainer["Database Volume / Service"]
            MySQL[("MySQL 8 utf8mb4 / SQLite Volume")]
        end
    end

    SPA -- "HTTPS / HTTP :3000" --> Nginx
    Nginx -- "/api/* Proxy :8000" --> FastAPI
    FastAPI -- "SQLAlchemy Pool" --> MySQL
    FastAPI -. "HTTPS API Call" .-> GeminiCloud["Google Gemini Cloud API"]
```

---

## 14. Additional DFD Level 2 Diagrams — Module B (Transparency Diagnostic) & Module C (File-Movement Analytics)

```mermaid
flowchart LR
    Off(["Oversight Officer"]) --> P21(("2.1 Validate Source & Period"))
    DImp[("D5: dataset_imports & service_transactions")] --> P21
    DCon[("D6: consent_records")] --> P21
    DGov[("D2/D3: grievances & rti_requests")] --> P21
    P21 --> P22(("2.2 Compute 5 Pooled Indicators"))
    P22 --> DInd[("D7: transparency_indicators & scores")]
    DInd --> P23(("2.3 Run Calibrated ML / Clustering / Anomaly"))
    P23 --> DML[("D8: ml_model_registry & clusters")]
    DInd & DML --> Off
```

```mermaid
flowchart LR
    ClearOff(["Cleared Oversight Officer"]) --> P31(("3.1 Authorization Clearance Check"))
    DDef[("D9: workflow_definitions")] --> P32(("3.2 Validate & Filter Raw Events"))
    DEvt[("D10: workflow_events")] --> P32
    P31 --> P32
    P32 --> P33(("3.3 Reconstruct Journeys, Conformance & FIFO"))
    P33 --> DJour[("D11: reconstructed_file_journeys & stage_baselines")]
    DJour --> P34(("3.4 Aggregate Bottlenecks & Privacy Heatmaps"))
    P34 --> ClearOff
```

---

## 15. Phase 8–9 Privacy, Security & Cross-Module ER Sub-Diagram (Remaining 7 Tables Completing 46-Table Schema)

```mermaid
erDiagram
    governance_assessments {
        int assessment_id PK
        string assessment_uuid UK
        string period_label
        string source_classification
        float evidence_coverage_pct
    }
    governance_evidence_snapshots {
        int evidence_id PK
        int assessment_id FK
        string evidence_code
        string source_module
    }
    governance_interventions {
        int intervention_id PK
        int assessment_id FK
        string status
        string target_office
    }
    governance_reports {
        int report_id PK
        int created_by FK
        string format
        string report_title
    }
    privacy_requests {
        int request_id PK
        int user_id FK
        string request_type
        string status
    }
    retention_policies {
        int policy_id PK
        string data_category UK
        int retention_days
    }
    security_incidents {
        int incident_id PK
        int user_id FK
        string severity
        string incident_type
    }
    revoked_tokens {
        string jti PK
        int user_id FK
        datetime revoked_at
    }
    governance_assessments ||--o{ governance_evidence_snapshots : "anchors"
    governance_assessments ||--o{ governance_interventions : "tracks"
    users ||--o{ governance_reports : "exports"
    users ||--o{ privacy_requests : "submits"
    users ||--o{ security_incidents : "audited_in"
    users ||--o{ revoked_tokens : "revokes"
```

---

## 16. State Machine Diagrams (Consent Lifecycle & Gemini Circuit Breaker)

```mermaid
stateDiagram-v2
    [*] --> GRANTED: Citizen opts in (/api/citizen/consents)
    GRANTED --> WITHDRAWN: Citizen withdraws consent (cache invalidated + grievance opt-out synced)
    WITHDRAWN --> GRANTED: Re-granted explicitly by citizen
```

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: >= 3 consecutive API failures (429/503/timeout)
    OPEN --> HALF_OPEN: Cooldown window (30s) elapsed
    HALF_OPEN --> CLOSED: Probe call succeeds
    HALF_OPEN --> OPEN: Probe call fails
```
