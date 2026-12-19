# Project Synopsis

**Project Title:** Janadrishti (ಜನದೃಷ್ಟಿ) – GenAI for Governance Transparency in Karnataka  
**Academic Year:** 2026  
**Level:** MCA Final Year Project (VTU / BIT Guidelines)

---

## 1. Introduction
The Karnataka Sakala Services Act, 2011, guarantees citizens the delivery of services within a specified SLA timeline. However, citizens often face delay bottlenecks, lack of status tracking, and confusion regarding appellate processes. "Janadrishti" is a GenAI-powered governance transparency platform designed to resolve this gap. It acts as a multilingual (Kannada + English) virtual legal guide that classifies citizen issues, tracks service deadlines, generates formal grievance letters or RTI applications, and aggregates transparency risk metrics across different government offices.

---

## 2. Problem Statement
1. **Ineffective Grievance Channels:** Citizens struggle to compose formal complaints or identify appropriate statutory acts (e.g., Sakala Appeals, iPGRS, RTI).
2. **Language Barrier:** Official administrative portals are primarily complex, lacking seamless bilingual assistance.
3. **Data Gaps:** Citizens lack transparent access to delay metrics or digitization gaps across various administrative circles.

---

## 3. Project Objectives
- **Citizen Grievance Assistant:** Multilingual intent analysis with simulated voice inputs.
- **AI-Powered Petition Generation:** Synthesis of formal Sakala appeals, CM Cell grievances, and RTI applications.
- **RAG Architecture:** Grounding responses strictly using a catalog of Sakala rules and timelines to avoid hallucinations and maintain legality.
- **Transparency Risk Index (TRI):** Computes risk scoring for administrative units based on breach rates, complaint density, and manual-to-digital processing ratios.
- **File Movement Natural Language Querying:** Translate plain English questions into file movement audits.
- **Secure Management Panel:** User management, action logging, and administrative analytics reporting.

---

## 4. System Architecture
The platform is built on a clean three-tier architecture:
1. **Presentation Layer:** React.js, styled with Tailwind CSS and Lucide React.
2. **Application Layer:** FastAPI (Python), REST APIs, JWT authentication, and Google Gemini API (with offline catalog fallback).
3. **Data Layer:** MySQL database storing users, Sakala services catalog, grievances history, and transparency logs.

---

## 5. Expected Outcomes
- An intuitive, responsive mobile-ready web dashboard.
- Increased legal literacy among Karnataka citizens through automated legal templates.
- Transparent reporting and analytics to assist administrators in identifying lagging offices requiring digitization.
