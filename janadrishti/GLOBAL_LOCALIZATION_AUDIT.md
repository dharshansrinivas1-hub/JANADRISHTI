# JANADRISHTI — Global Localization Audit (`v1.0.1-academic`)

**Generated:** 2026-12-10  
**Scope:** Component-by-component and language-pack audit of UI, document-language, and script localization across Citizen, Oversight Officer, Admin, and Public portals.

## 1. Architecture & Multi-Layer Preference Isolation

[ThemeContext.jsx](file:///Users/darshansrinivas/Desktop/Main/janadrishti/frontend/src/components/ThemeContext.jsx) and [i18n/index.js](file:///Users/darshansrinivas/Desktop/Main/janadrishti/frontend/src/i18n/index.js) enforce five independent persisted preferences:

1. **`lang` (`localStorage.lang`):** Controls rendered UI across all portals, document `<html lang>` / `dir` (`ltr` vs `rtl` for `ur` & `ks`), and CSS script font stack (`--janadrishti-font`). Default: `'kn'` (Kannada), fallback: `'en'`.
2. **`aiLang`:** Assistant AI conversation language preference.
3. **`docLang` (`effectiveDocLang`):** Legal draft / RTI / Complaint output language, isolated so changing global UI `lang` does NOT silently override an explicit custom document language chosen by the user.
4. **`voiceInLang` / `voiceOutLang`:** Web Speech API / TTS voice recognition and read-aloud locale preferences.

Switching global language via [GlobalLanguageSelector.jsx](file:///Users/darshansrinivas/Desktop/Main/janadrishti/frontend/src/components/GlobalLanguageSelector.jsx) updates profile preference via `PUT /api/auth/profile` using `refreshProfile(null, { silent: true })`, preserving form inputs in-place without unmounting active React routes.

## 2. Frontend Component Localization Inventory

| Area / Component | Primary Localization Mechanism | Audited Result |
|---|---|---|
| Public (`Landing.jsx`, `Login.jsx`, `Register.jsx`) | `ti(...)` keys (`landing.*`, `auth.*`, `common.*`) + `ThemeSwitcher` + `GlobalLanguageSelector` | Passed in Chrome (`/`, `/login`, `/register`, `overflowX: false`). |
| Shared Layouts (`PortalSidebarLayout.jsx`, `CitizenLayout.jsx`, `OversightLayout.jsx`, `AdminLayout.jsx`, `Layout.jsx`) | `ti(item.titleKey)` navigation labels, collapsed tooltips, mobile drawer aria-labels, portal badges | Localized across all 25 packs including RTL `ur` and `ks`. |
| Citizen Generators ([RtiGenerator.jsx](file:///Users/darshansrinivas/Desktop/Main/janadrishti/frontend/src/pages/RtiGenerator.jsx), [ComplaintGenerator.jsx](file:///Users/darshansrinivas/Desktop/Main/janadrishti/frontend/src/pages/ComplaintGenerator.jsx)) | `ti('rti.*')`, `ti('complaint.*')`, `ti('docLang.*')`, optional Name Script Transliteration preview (never auto-replaces legal name) | Chrome E2E verified EN → KN → HI → TA → TE → UR with `form_values_preserved: true` across all 5 languages. |
| Citizen Tracking & Checkers (`SakalaChecker.jsx`, `ApplicationTracker.jsx`, `MyGrievances.jsx`, `MyRtiApplications.jsx`, `CitizenServices.jsx`, `CitizenTransparencyView.jsx`) | `ti(...)` keys + `localizeStatus`, `localizeDepartment`, `localizeServiceName` from [localizeHelpers.js](file:///Users/darshansrinivas/Desktop/Main/janadrishti/frontend/src/i18n/localizeHelpers.js) + backend structured `status_key` in [sakala_checker.py](file:///Users/darshansrinivas/Desktop/Main/janadrishti/backend/app/services/sakala_checker.py) | Rendered cleanly across all 18 citizen routes (`overflowX: false`). |
| Assistants (`CitizenAssistant.jsx`, `GovernanceAnalyticsAssistant.jsx`) | `ti('assistant.*')` + `LEGACY_TEXT_TO_KEY` mapping in `ThemeContext.jsx` for 52 legacy bilingual pairs | Legacy `t(en, kn)` calls now resolve across all 25 languages rather than falling back to English for non-Kannada locales. |
| Oversight Portal (`OversightDashboard.jsx`, `TransparencyDiagnostic.jsx`, `TransparencyDashboard.jsx`, `OversightMLPanels.jsx`, `OversightWorkflowPanels.jsx`) | `ti('oversight.*')` + `LEGACY_TEXT_TO_KEY` (27 pairs) + localized tab/chart captions | All 15 Oversight routes audited under Hindi (`hi`) in Chrome with `ok: true, overflowX: false`. |
| Admin Portal (`AdminDashboard.jsx`, `AdminTranslationsPanel.jsx`, `LanguageSelector.jsx`) | `ti('admin.*')`, localized Translation Matrix headers (`admin.unusedKeys`, `admin.uiCoverage`, etc.), dataset form labels | All 14 Admin routes audited under Kannada (`kn`) in Chrome with `ok: true, overflowX: false`. |

## 3. Remediation of Legacy Script & Fallback Defects

- **Kannada Romanized IAST Removal:** Detected `82` keys in `kn/translation.json` containing Romanized IAST diacritics (`IṢṬAVAADA DĀSTĀJU BHĀṢE`, `bhāṣegaḷannu śōdhisiri...`, `kಂದāya ilāke`, etc.). Re-translated all `82` keys into native Kannada Unicode (`U+0C80–U+0CFF`); post-fix scan confirmed `0` remaining IAST keys.
- **Bodo (`brx`) Fallback Cleanup:** Detected `153` untranslated English strings via `compute_all_language_metrics`; translated all `153` keys into Bodo (`Devanagari`), raising `brx` `ui_translation_coverage_pct` from `73.06%` to `100.0%`.

## 4. Documented Limitations (Honest Scope)

- **Native-Speaker Linguistic Verification:** All 24 non-English locale packs rely on programmatic Gemini/Gemma translation, glossary enforcement (`Sakala`, `RTI`, `Seva Sindhu`, `Janaspandana`, `Lokayukta`, `Nadakacheri`, `Bhoomi`, `Kaveri`, `DigiLocker`), and structural/placeholder parity checks (`0` mismatches). Native-speaker and certified legal terminology sign-off has not been performed.
- **Secondary Sub-Labels / Dynamic Server Text:** A few minor numeric sub-captions (e.g., `CitizenDashboard.jsx` inline counter sub-text `Drafts: X • Active: Y` and `Consent: Granted/Optional`) and dynamically generated ML/analytics database strings remain in English unless translated on demand.
