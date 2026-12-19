# Janadrishti — Government Knowledge Base Coverage & Source Inventory

## 1. Active Verified Knowledge Base Contents (`13` Documents, `24` Chunks)
Seeded idempotently into `knowledge_documents` and `knowledge_chunks` from verified catalog rules and statutory references without fabricating documents or URLs:

| Doc Code | Document Title | Issuing Authority | Status | Category | Effective Date |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `CATALOG-REV-KHATA` | Khata Transfer (ಖಾತಾ ವರ್ಗಾವಣೆ) | Karnataka Sakala / Seva Sindhu | `VERIFIED` | `sakala_rule` | `2026-01-01` |
| `CATALOG-REV-INCOME` | Issue of Income Certificate (ಆದಾಯ ಪ್ರಮಾಣ ಪತ್ರ) | Seva Sindhu / Nadakacheri | `VERIFIED` | `sakala_rule` | `2026-01-01` |
| `CATALOG-REV-CASTE` | Issue of Caste Certificate (ಜಾತಿ ಪ್ರಮಾಣ ಪತ್ರ) | Seva Sindhu / Nadakacheri | `VERIFIED` | `sakala_rule` | `2026-01-01` |
| `CATALOG-MUNI-BUILD` | Building Plan Sanction (ಕಟ್ಟಡ ನಕ್ಷೆ ಮಂಜೂರಾತಿ) | BBMP / ULB / Sakala | `VERIFIED` | `sakala_rule` | `2026-01-01` |
| `CATALOG-MUNI-WATER` | New Water Supply Connection (ಹೊಸ ನೀರಿನ ಸಂಪರ್ಕ) | BWSSB / ULB / Sakala | `VERIFIED` | `sakala_rule` | `2026-01-01` |
| `CATALOG-TRAN-DL` | Issue of Driving License (ಚಾಲನಾ ಪರವಾನಗಿ) | Karnataka Transport / Sarathi | `VERIFIED` | `sakala_rule` | `2026-01-01` |
| `CATALOG-FCS-RATION` | Issue of New Ration Card (ಹೊಸ ಪಡಿತರ ಚೀಟಿ) | Food & Civil Supplies (Ahara) | `VERIFIED` | `sakala_rule` | `2026-01-01` |
| `CATALOG-REV-LAND` | Land Conversion & RTC / Mutation (ಭೂ ಪರಿವರ್ತನೆ & ಆರ್‌ಟಿಸಿ) | Revenue Dept / Bhoomi | `VERIFIED` | `sakala_rule` | `2026-01-01` |
| `CATALOG-STAMP-EC` | Encumbrance Certificate & Registration (ಋಣಭಾರ ಪ್ರಮಾಣಪತ್ರ) | Kaveri 2.0 / Stamps & Reg | `VERIFIED` | `sakala_rule` | `2026-01-01` |
| `CATALOG-KPTCL-CONN` | New Electricity Connection (ಹೊಸ ವಿದ್ಯುತ್ ಸಂಪರ್ಕ) | BESCOM / ESCOMs / Energy | `VERIFIED` | `sakala_rule` | `2026-01-01` |
| `CATALOG-CENT-PASSPORT` | Indian Passport Application & Renewal | Passport Seva / MEA | `VERIFIED` | `sakala_rule` | `2026-01-01` |
| `STAT-RTI-2005-KA` | Right to Information Act, 2005 & Karnataka RTI Overview | DPAR / Karnataka RTI Online | `VERIFIED` | `rti_guide` | `2026-01-01` |
| `STAT-LOKAYUKTA-KA` | Karnataka Lokayukta & Janaspandana iPGRS Redressal Channels | Karnataka Lokayukta / DPAR | `VERIFIED` | `lokayukta_guide` | `2026-01-01` |

---

## 2. Recorded External Source Gaps (Pending Official Acquisition / Admin Upload)
Per Janadrishti's strict no-fabrication policy, documents that require official gazette/PDF uploads from Karnataka portals are explicitly tracked here and in [PENDING_IMPLEMENTATION.md](file:///Users/darshansrinivas/Desktop/Main/janadrishti/PENDING_IMPLEMENTATION.md) until ingested via **Admin -> Knowledge Base**:
1. Full statutory gazette PDF of Karnataka Sakala Services Act, 2011 & Amendment Notifications.
2. Official Government of Karnataka Annual Public Holiday Calendar gazette PDF — supported in Phase 4 via **Admin -> Knowledge Base -> Import Official Holiday Calendar** (`holiday_calendars` table, staged `PENDING_VERIFICATION` until verified against official gazette notification; starts empty until Admin imports & verifies entries).
3. Departmental eOffice / Centre for e-Governance (CeG) public SOP circulars and fee schedules beyond baseline catalog items.
4. Service-specific compensation calculation circulars across individual municipal/revenue sub-departments.
